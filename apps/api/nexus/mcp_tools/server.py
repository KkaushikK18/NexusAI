import json
from uuid import UUID

import anyio
from mcp import types
from mcp.server import Server
from pydantic import ValidationError

from nexus.agents.tools import REGISTRY, Identity, available, execute
from nexus.mcp_tools import audit
from nexus.mcp_tools.contracts import Outcome, ServerName, Status
from nexus.workspace_service import WorkspaceError


def server_for(
    group: ServerName, identity: Identity, workspace: UUID, *, agent: bool = False
) -> Server[object]:
    server: Server[object] = Server(f"nexus-{group}")

    @server.list_tools()  # type: ignore[no-untyped-call,untyped-decorator]
    async def list_tools() -> list[types.Tool]:
        try:
            allowed = await anyio.to_thread.run_sync(
                lambda: available(identity, workspace, agent=agent)
            )
        except WorkspaceError:
            return []
        found = []
        for name in allowed:
            spec = REGISTRY[name]
            if spec.server != group:
                continue
            output = Outcome.model_json_schema()
            output["properties"]["rows"]["items"] = spec.output.model_json_schema()
            found.append(
                types.Tool(
                    name=name,
                    description=spec.description,
                    inputSchema=spec.arguments.model_json_schema(),
                    outputSchema=output,
                    annotations=types.ToolAnnotations(
                        readOnlyHint=True,
                        destructiveHint=False,
                        idempotentHint=True,
                        openWorldHint=False,
                    ),
                )
            )
        return found

    @server.call_tool(validate_input=False)  # type: ignore[untyped-decorator]
    async def call_tool(name: str, arguments: dict[str, object]) -> dict[str, object]:
        spec = REGISTRY.get(name)
        accepted = spec is not None and spec.server == group
        call_id = await anyio.to_thread.run_sync(
            audit.begin,
            identity,
            workspace,
            group,
            name if accepted else "unregistered",
        )
        status: Status = "denied"
        rows: list[dict[str, object]] = []
        try:
            if accepted and spec:
                if agent:
                    try:
                        await anyio.to_thread.run_sync(available, identity, workspace)
                    except WorkspaceError:
                        return Outcome(
                            call_id=call_id, status=status, rows=[]
                        ).model_dump(mode="json")
                status, raw = await anyio.to_thread.run_sync(
                    execute, identity, workspace, name, json.dumps(arguments)
                )
                try:
                    rows = [
                        spec.output.model_validate(row).model_dump(mode="json")
                        for row in raw
                    ]
                except ValidationError:
                    status = "invalid_result"
        finally:
            with anyio.CancelScope(shield=True):
                await anyio.to_thread.run_sync(
                    audit.finish, identity, call_id, status, len(rows)
                )
        return Outcome(call_id=call_id, status=status, rows=rows).model_dump(
            mode="json"
        )

    return server
