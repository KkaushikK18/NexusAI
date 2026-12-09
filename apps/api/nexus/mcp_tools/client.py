from datetime import timedelta
from uuid import UUID

from mcp import McpError
from mcp.shared.memory import create_connected_server_and_client_session
from pydantic import ValidationError

from nexus.agents.tools import REGISTRY, Identity
from nexus.mcp_tools.contracts import Outcome, ServerName
from nexus.mcp_tools.server import server_for

GROUPS: tuple[ServerName, ...] = ("database", "knowledge", "business")
TIMEOUT = timedelta(seconds=6)


async def discover(
    identity: Identity, workspace: UUID, *, agent: bool = False
) -> list[dict[str, object]]:
    inventory: list[dict[str, object]] = []
    for group in GROUPS:
        async with create_connected_server_and_client_session(
            server_for(group, identity, workspace, agent=agent),
            read_timeout_seconds=TIMEOUT,
        ) as client:
            listing = await client.list_tools()
        for tool in listing.tools:
            spec = REGISTRY.get(tool.name)
            if (
                spec
                and spec.server == group
                and tool.inputSchema == spec.arguments.model_json_schema()
            ):
                inventory.append(
                    {
                        "server": group,
                        "name": tool.name,
                        "description": spec.description,
                        "input_schema": tool.inputSchema,
                        "output_schema": tool.outputSchema,
                        "capability": spec.permission,
                        "read_only": True,
                        "approval_required": False,
                        "timeout_seconds": TIMEOUT.seconds,
                        "retries": 0,
                    }
                )
    return inventory


async def invoke(
    identity: Identity,
    workspace: UUID,
    group: ServerName,
    name: str,
    arguments: dict[str, object],
    *,
    agent: bool = False,
) -> Outcome | None:
    try:
        async with create_connected_server_and_client_session(
            server_for(group, identity, workspace, agent=agent),
            read_timeout_seconds=TIMEOUT,
        ) as client:
            wire_name = name if name in REGISTRY else "unregistered"
            result = await client.call_tool(wire_name, arguments)
        if result.isError or result.structuredContent is None:
            return None
        outcome = Outcome.model_validate(result.structuredContent)
        spec = REGISTRY.get(name)
        if outcome.rows:
            if spec is None or spec.server != group or outcome.status != "ok":
                return None
            for row in outcome.rows:
                spec.output.model_validate(row)
        return outcome
    except (McpError, ValidationError):
        return None


async def agent_call(
    identity: Identity, workspace: UUID, name: str, arguments: dict[str, object]
) -> Outcome | None:
    spec = REGISTRY.get(name)
    group = spec.server if spec else "database"
    return await invoke(identity, workspace, group, name, arguments, agent=True)
