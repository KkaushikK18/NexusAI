import asyncio
import json
from collections.abc import AsyncGenerator
from contextlib import aclosing
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

from nexus.agents.tools import Identity
from nexus.llm.contracts import PROMPTS, AgentDecision, GatewayError, Generation
from nexus.llm.gateway import Run
from nexus.llm.ledger import estimate_input
from nexus.llm.providers import Provider
from nexus.mcp_tools.client import agent_call
from nexus.workspace_service import WorkspaceError


class Objective(BaseModel):
    objective: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=700)
    ]
    max_turns: int = Field(default=4, ge=1, le=5, strict=True)
    token_budget: int = Field(default=16000, ge=500, le=24000, strict=True)
    usd_budget: Decimal = Field(
        default=Decimal("0.01"), ge=0, le=Decimal("0.05"), decimal_places=6
    )


def encode(data: object) -> str:
    return json.dumps(data, ensure_ascii=False, default=str, separators=(",", ":"))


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
                objective = encode(
                    {
                        "objective": request.objective,
                        "tools": tools,
                        "observations": observations,
                        "final_turn": turn == request.max_turns,
                    }
                )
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
                        str(o["id"]): o for o in observations if o["status"] == "ok"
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
