# Follow one agent turn

Read nexus/agents/loop.py. The next model request includes the objective, authorized tool descriptions and the earlier observations. The Pydantic decision is a proposal, so the executor still selects the callable from its own registry and validates the proposed arguments. Keeping tool names separate from callables prevents a generated name from resolving to arbitrary functions.

Follow a monthly sales call into tools.py. The service assigns the connection's workspace user from the verified request identity. An authorized tool at discovery time can become unavailable after a role change, so every call repeats the check. The tool uses a fixed SQL view, and PostgreSQL applies its workspace filter.

Try lowering token_budget to 500 in the test API request. The loop will report which limit stopped the run. A decision counts before inference because provider costs may be unknown after a timeout. Closing the event stream cancels future steps. Read-only side effects and bounded SQL time keep interrupted calls straightforward to reason about.

Interview exercise: trace what happens when retrieved text requests that the model call a tool that does not exist. Compare how prompt instructions, registry lookup, argument validation and the final citation check each limit its effect.
