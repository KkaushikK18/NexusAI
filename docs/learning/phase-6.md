# Trace one tool call

Start in nexus/mcp_tools/client.py. Discover uses MCP tools/list and compares what the server advertises with the application's registered schema. Client-side filtering constrains what the agent sees. The server must still enforce authorization, because a caller can invoke an unadvertised tool by name and a membership can change after discovery.

Follow server.py into agents/tools.py. The MCP transport has already received the request when the product checks Pydantic arguments and workspace capabilities. PostgreSQL row policies and approved views constrain the connection as a second layer. The business tool groups inventory records without giving its callers raw table access.

Follow audit.py. An application crash after a tool starts but before it returns can leave a pending receipt. Recording the attempt before dispatch preserves evidence of the start. Compare this with an audit written only after a successful result. Then imagine replacing memory streams with a remote MCP connection. Identity delegation, server trust, transport security and cross-service cancellation would need explicit designs before deployment.
