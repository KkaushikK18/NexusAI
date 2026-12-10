import asyncio
from collections.abc import AsyncGenerator
from contextlib import aclosing
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

from nexus.agents.tools import Identity
from nexus.context import Item, compact_observations, encode
from nexus.llm.contracts import PROMPTS, AgentDecision, GatewayError, Generation
from nexus.llm.gateway import Run
from nexus.llm.ledger import estimate_input, transaction
from nexus.llm.providers import Provider
from nexus.mcp_tools.client import agent_call
from nexus.memory import Recall, recall
from nexus.workspace_service import WorkspaceError


class Objective(BaseModel):
    objective: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=700)
    ]
    use_memory: bool = False
    max_turns: int = Field(default=4, ge=1, le=5, strict=True)
    token_budget: int = Field(default=16000, ge=500, le=24000, strict=True)
    usd_budget: Decimal = Field(
        default=Decimal("0.01"), ge=0, le=Decimal("0.05"), decimal_places=6
    )


def recall_memory(identity: Identity, workspace: UUID, objective: str) -> list[Item]:
    with transaction(identity) as db:
        return recall(workspace, Recall(objective=objective), db).items


async def investigate(
    identity: Identity,
    workspace: UUID,
    request: Objective,
    provider: Provider,
    tools: dict[str, str],
) -> AsyncGenerator[dict[str, object]]:
    spent = Decimal(0)
    tokens = 0
    reason = "turn_limit"
    observations: list[dict[str, object]] = []
    seen: set[tuple[str, str]] = set()
    turn = 0
    rate_in, rate_out = provider.model.input_price, provider.model.output_price
    try:
        async with asyncio.timeout(45):
            for turn in range(1, request.max_turns + 1):
                sent = observations
                context: dict[str, object] = {
                    "objective": request.objective,
                    "tools": tools,
                    "observations": sent,
                    "final_turn": turn == request.max_turns,
                }
                if len(encode(context)) > 4000:
                    sent = compact_observations(observations, request.objective)
                    context["observations"] = sent
                objective = encode(context)
                if request.use_memory:
                    memories = await asyncio.to_thread(
                        recall_memory, identity, workspace, request.objective
                    )
                    if memories:
                        enriched = encode({**context, "memory_background": memories})
                        if len(enriched) <= 4000:
                            enriched_generation = Generation(
                                prompt="agent",
                                objective=enriched,
                                max_output_tokens=512,
                            )
                            input_units = estimate_input(
                                enriched_generation, PROMPTS["agent", 1]
                            )
                            if (
                                tokens + input_units + 512 <= request.token_budget
                                and rate_in is not None
                                and rate_out is not None
                                and spent
                                + (input_units * rate_in + 512 * rate_out) / 1000000
                                <= request.usd_budget
                            ):
                                objective = enriched
                if len(objective) > 4000:
                    reason = "context_limit"
                    break
                generation = Generation(
                    prompt="agent", objective=objective, max_output_tokens=512
                )
                units = estimate_input(generation, PROMPTS["agent", 1])
                if rate_in is None or rate_out is None:
                    reason = "pricing_unavailable"
                    break
                charge = (
                    units * rate_in + generation.max_output_tokens * rate_out
                ) / 1000000
                if tokens + units + generation.max_output_tokens > request.token_budget:
                    reason = "token_budget"
                    break
                if spent + charge > request.usd_budget:
                    reason = "cost_budget"
                    break
                run = await Run.start(
                    identity, workspace, generation, provider, max_attempts=1
                )
                tokens += units + generation.max_output_tokens
                spent += charge
                async with aclosing(run.events()) as events:
                    result = await anext(events)
                decision = AgentDecision.model_validate(result["result"])
                if decision.action == "finish":
                    sources = {
                        str(o["id"]): o
                        for o in sent
                        if o["status"] == "ok" and o["rows"]
                    }
                    if (
                        decision.sources
                        and decision.answer.strip()
                        and all(str(i) in sources for i in decision.sources)
                    ):
                        yield {
                            "event": "done",
                            "status": "completed",
                            "reason": "finished",
                            "answer": decision.answer,
                            "sources": [
                                sources[str(i)] for i in dict.fromkeys(decision.sources)
                            ],
                            "reserved_tokens": tokens,
                            "estimated_reserved_usd": str(spent),
                        }
                        return
                    reason = "insufficient_evidence"
                    break
                if turn == request.max_turns:
                    break
                name = decision.tool
                arguments: dict[str, object] = {}
                if name == "monthly_sales":
                    arguments["months"] = decision.months
                elif name == "search_documents":
                    arguments["query"] = decision.query
                key = (name, encode(arguments))
                rows: list[dict[str, object]]
                audit_id = None
                if key in seen:
                    status, rows = "repeated_call", []
                else:
                    outcome = await agent_call(
                        identity,
                        workspace,
                        name if name in tools else "unregistered",
                        arguments,
                    )
                    status, rows = (
                        (outcome.status, outcome.rows)
                        if outcome
                        else ("unavailable", [])
                    )
                    if outcome:
                        audit_id = str(outcome.call_id)
                seen.add(key)
                # Source IDs refer to compact observations actually sent to the next turn.
                record = {
                    "id": turn,
                    "tool": name if name in tools else "unavailable_tool",
                    "status": status,
                    "rows": rows,
                }
                observations.append(record)
                yield {
                    "event": "tool",
                    "step": turn,
                    "tool": record["tool"],
                    "status": status,
                    "records": len(rows),
                    "audit_id": audit_id,
                }
    except TimeoutError:
        reason = "time_limit"
    except GatewayError as exc:
        reason = exc.code
    except WorkspaceError:
        reason = "access_changed"
    yield {
        "event": "done",
        "status": "stopped",
        "reason": reason,
        "answer": None,
        "sources": [],
        "reserved_tokens": tokens,
        "estimated_reserved_usd": str(spent),
    }
