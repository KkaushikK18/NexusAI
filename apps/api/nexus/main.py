import json
import logging
from collections.abc import Awaitable, Callable
from time import monotonic
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, FastAPI, Request, Response
from fastapi.responses import JSONResponse

from nexus.actions import router as actions_router
from nexus.agents.routes import router as agents_router
from nexus.analytics import router as analytics_router
from nexus.knowledge.routes import router as knowledge_router
from nexus.llm.contracts import GatewayError
from nexus.llm.routes import router as llm_router
from nexus.mcp_tools.routes import router as mcp_router
from nexus.memory import router as memory_router
from nexus.orchestration.routes import router as workflow_router
from nexus.probes import dependencies
from nexus.research import router as research_router
from nexus.workspace_service import WorkspaceError
from nexus.workspaces import router

app = FastAPI(title="NexusAI", version="0.1.0")
app.include_router(router)
app.include_router(actions_router)
app.include_router(analytics_router)
app.include_router(llm_router)
app.include_router(knowledge_router)
app.include_router(agents_router)
app.include_router(mcp_router)
app.include_router(workflow_router)
app.include_router(research_router)
app.include_router(memory_router)


@app.exception_handler(GatewayError)
async def gateway_error(request: Request, exc: GatewayError) -> JSONResponse:
    return JSONResponse({"detail": exc.code}, status_code=exc.status)


@app.exception_handler(WorkspaceError)
async def workspace_error(request: Request, exc: WorkspaceError) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=exc.status)


log = logging.getLogger("nexus.requests")
log.setLevel(logging.INFO)
log.addHandler(logging.StreamHandler())
log.propagate = False


@app.middleware("http")
async def request_log(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    request_id = str(uuid4())
    start = monotonic()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        response.headers["X-Request-ID"] = request_id
        if request.url.path.startswith("/api/v1/"):
            response.headers["Cache-Control"] = "private, no-store"
        return response
    finally:
        log.info(
            json.dumps(
                {
                    "event": "http_request",
                    "request_id": request_id,
                    "method": request.method,
                    "status": status,
                    "duration_ms": round((monotonic() - start) * 1000, 2),
                }
            )
        )


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "alive"}


@app.get("/ready")
async def ready(
    checks: Annotated[dict[str, bool], Depends(dependencies)],
) -> JSONResponse:
    ok = all(checks.values())
    return JSONResponse(
        {"status": "ready" if ok else "unavailable", "checks": checks},
        status_code=200 if ok else 503,
        headers={"Cache-Control": "no-store"},
    )
