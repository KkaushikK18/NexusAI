# Read a saved workflow

Open nexus/orchestration/plan.py and trace an objective into a bounded set of workers. The dependency validator repeatedly removes steps whose prerequisites are known. If none can be removed while steps remain, a dependency is missing or the graph contains a cycle.

Read the supervisor and reducer in graph.py. Send creates one task per ready step in the same LangGraph batch. Independent workers add results keyed by their step IDs. This merge does not depend on workers completing in the same order they were scheduled. The report can only run after the last evidence dependency is present in durable state.

Follow a call through store.py. The claimant receives a random lease token and has limited time to finish. Saving additionally checks that the token is still current. This is a fencing check. It prevents a previously stalled worker from overwriting a newer checkpoint after another request reclaims the run. The expected revision guards client retries after a response is lost.

Interview exercise: a read succeeds immediately before the worker crashes. Explain why a subsequent worker cannot always know whether it already ran. Identify which operations can repeat and why a future write tool would require a separate idempotency and reconciliation design.
