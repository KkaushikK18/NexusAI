import re
from dataclasses import dataclass
from operator import or_
from typing import Annotated, TypedDict
from uuid import UUID

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import Send
from pydantic import ValidationError

from nexus.agents.tools import Identity
from nexus.knowledge.index import STOP
from nexus.mcp_tools.client import agent_call
from nexus.mcp_tools.contracts import SalesRow
from nexus.orchestration.plan import Observation, State, Step, replan


@dataclass(frozen=True)
class Context:
    identity: Identity
    workspace: UUID


class GraphState(TypedDict):
    snapshot: State
    observations: Annotated[dict[str, Observation], or_]


class WorkItem(TypedDict):
    objective: str
    step: Step


def supervisor(state: GraphState) -> list[Send]:
    snapshot = state["snapshot"]
    ready = [
        s
        for s in snapshot.plan
        if s.id not in snapshot.results and set(s.depends_on) <= snapshot.results.keys()
    ]
    return [
        Send(
            "report" if s.worker == "report" else "worker",
            {"objective": snapshot.objective, "step": s, "snapshot": snapshot},
        )
        for s in ready
    ]


def arguments(item: WorkItem) -> dict[str, object]:
    step = item["step"]
    objective = item["objective"]
    if step.worker == "monthly_sales":
        return {"months": 2}
    if step.worker == "search_documents":
        if step.id == "knowledge_retry":
            objective = " ".join(
                dict.fromkeys(
                    w
                    for w in re.findall(r"[^\W_]+", objective.lower())
                    if w not in STOP and len(w) > 3
                )
            )
        return {
            "query": (objective if len(objective) >= 3 else item["objective"])[:300],
            "corrective": step.id == "knowledge_retry",
        }
    return {}


async def worker(state: WorkItem, *, runtime: Runtime[Context]) -> dict[str, object]:
    step = state["step"]
    receipt = await agent_call(
        runtime.context.identity,
        runtime.context.workspace,
        step.worker,
        arguments(state),
    )
    observation = (
        Observation(status="unavailable")
        if receipt is None
        else Observation(
            status=receipt.status, rows=receipt.rows, audit_id=str(receipt.call_id)
        )
    )
    return {"observations": {step.id: observation}}


def report(state: GraphState) -> dict[str, object]:
    snapshot = state["snapshot"]
    observations = snapshot.results
    recovered = observations.get("knowledge_retry")
    successful = {
        step.id
        for step in snapshot.plan
        if (result := observations.get(step.id))
        and result.status == "ok"
        and result.rows
    }
    missing = [
        step.id
        for step in snapshot.plan
        if step.worker != "report"
        and step.id not in successful
        and not (
            step.id == "search_documents" and recovered and recovered.status == "ok"
        )
    ]
    metrics: dict[str, object] = {}
    if "monthly_sales" in successful:
        try:
            months = [
                SalesRow.model_validate(row)
                for row in observations["monthly_sales"].rows
            ]
            if any(row.gross_cents < 0 or row.orders < 0 for row in months) or [
                row.month for row in months
            ] != sorted({row.month for row in months}):
                raise ValueError("Invalid monthly series")
            if len(months) >= 2:
                earlier, later = months[-2:]
                metrics = {
                    "previous_month": earlier.month.isoformat(),
                    "latest_month": later.month.isoformat(),
                    "previous_gross_cents": earlier.gross_cents,
                    "latest_gross_cents": later.gross_cents,
                    "change_cents": later.gross_cents - earlier.gross_cents,
                }
        except (ValidationError, ValueError):
            successful.remove("monthly_sales")
            missing.append("monthly_sales")
    result = Observation(
        status="partial"
        if missing and successful
        else "ok"
        if successful
        else "no_evidence",
        rows=[
            {
                "source_steps": sorted(successful),
                "missing_steps": missing,
                "sales_comparison": metrics,
            }
        ],
    )
    return {"observations": {"report": result}}


def reconcile(state: GraphState) -> dict[str, object]:
    old = state["snapshot"]
    updated = State(
        objective=old.objective,
        mode=old.mode,
        plan=old.plan,
        results=old.results | state["observations"],
        replanned=old.replanned,
    )
    return {"snapshot": replan(updated)}


builder = StateGraph(GraphState, context_schema=Context)
builder.add_node("worker", worker, input_schema=WorkItem)
builder.add_node("report", report, input_schema=GraphState)
builder.add_node("reconcile", reconcile)
builder.add_conditional_edges(START, supervisor, ["worker", "report"])
builder.add_edge("worker", "reconcile")
builder.add_edge("report", "reconcile")
builder.add_edge("reconcile", END)
graph = builder.compile()


async def advance(snapshot: State, identity: Identity, workspace: UUID) -> State:
    result = await graph.ainvoke(
        {"snapshot": snapshot, "observations": {}}, context=Context(identity, workspace)
    )
    return State.model_validate(result["snapshot"])
