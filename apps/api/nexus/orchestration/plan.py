import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Mode = Literal["knowledge", "single", "parallel"]
Worker = Literal["monthly_sales", "search_documents", "inventory_summary", "report"]
Outcome = Literal[
    "ok",
    "no_evidence",
    "denied",
    "invalid_arguments",
    "tool_failed",
    "invalid_result",
    "timeout",
    "unavailable",
    "partial",
]
FACTS: dict[Worker, str] = {
    "monthly_sales": "Read approved monthly gross sales and order counts.",
    "search_documents": "Look for relevant passages in workspace documents.",
    "inventory_summary": "Read approved warehouse inventory and stockout counts.",
    "report": "Verify available observations and assemble the report.",
}


class Objective(BaseModel):
    model_config = ConfigDict(extra="forbid")
    objective: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=400)
    ]
    mode: Literal["auto", "knowledge", "single", "parallel"] = "auto"


class Step(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,31}$")]
    worker: Worker
    objective: Annotated[str, StringConstraints(min_length=1, max_length=180)]
    depends_on: list[str] = Field(default_factory=list, max_length=5)


class Observation(BaseModel):
    status: Outcome
    rows: list[dict[str, object]] = Field(default_factory=list, max_length=12)
    audit_id: str | None = None


class State(BaseModel):
    objective: str
    mode: Mode
    plan: list[Step] = Field(min_length=2, max_length=5)
    results: dict[str, Observation] = Field(default_factory=dict, max_length=5)
    replanned: bool = False
    checkpoint_version: Literal[1] = 1

    @model_validator(mode="after")
    def validate_dag(self) -> "State":
        steps = {step.id: step for step in self.plan}
        if len(steps) != len(self.plan) or not set(self.results).issubset(steps):
            raise ValueError("Invalid plan step identifiers")
        known: set[str] = set()
        while len(known) < len(steps):
            ready = {
                step.id
                for step in self.plan
                if step.id not in known and set(step.depends_on) <= known
            }
            if not ready:
                raise ValueError("Plan has a cycle or missing dependency")
            known.update(ready)
        report = steps.get("report")
        if (
            report is None
            or report.worker != "report"
            or set(report.depends_on) != set(steps) - {"report"}
        ):
            raise ValueError("Report must depend on all evidence steps")
        if any(step.worker == "report" and step.id != "report" for step in self.plan):
            raise ValueError("Report worker appears more than once")
        return self


def plan(request: Objective) -> State:
    words = set(re.findall(r"\w+", request.objective.lower()))
    workers: list[Worker] = []
    if words & {"sales", "revenue", "gross", "orders", "turnover"}:
        workers.append("monthly_sales")
    if words & {"stock", "stockout", "stockouts", "inventory", "stockroom", "units"}:
        workers.append("inventory_summary")
    if not workers or words & {
        "report",
        "reports",
        "policy",
        "policies",
        "document",
        "documents",
        "why",
        "replenishment",
        "evidence",
        "cause",
    }:
        workers.append("search_documents")
    mode: Mode
    if request.mode == "knowledge":
        mode = "knowledge"
        workers = ["search_documents"]
    elif request.mode == "single":
        mode = "single"
        workers = workers[:1]
    elif request.mode == "parallel":
        mode = "parallel"
        if len(workers) == 1:
            workers.append(
                "monthly_sales"
                if workers[0] == "search_documents"
                else "search_documents"
            )
    else:
        mode = (
            "parallel"
            if len(workers) > 1
            else ("knowledge" if workers[0] == "search_documents" else "single")
        )
    steps = [
        Step(id=worker, worker=worker, objective=FACTS[worker]) for worker in workers
    ]
    steps.append(
        Step(
            id="report",
            worker="report",
            objective=FACTS["report"],
            depends_on=list(workers),
        )
    )
    return State(objective=request.objective, mode=mode, plan=steps)


def replan(state: State) -> State:
    document = state.results.get("search_documents")
    if (
        state.replanned
        or not document
        or document.status
        not in {"no_evidence", "timeout", "unavailable", "tool_failed"}
    ):
        return state
    plan = [step for step in state.plan if step.id != "report"]
    plan.append(
        Step(
            id="knowledge_retry",
            worker="search_documents",
            objective="Retry document retrieval with a focused query.",
            depends_on=["search_documents"],
        )
    )
    plan.append(
        Step(
            id="report",
            worker="report",
            objective=FACTS["report"],
            depends_on=[step.id for step in plan],
        )
    )
    return State(
        objective=state.objective,
        mode=state.mode,
        plan=plan,
        results=state.results,
        replanned=True,
    )
