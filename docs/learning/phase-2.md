# Reading a generation trace

Start with Run.start in nexus/llm/gateway.py. Trace one classification request through the versioned prompt contract, reservation, provider and output validator. The gateway keeps the system prompt separate from the user's objective. A strict output schema gives the application a finite set of labels. It validates the shape of a prediction. Accuracy still needs examples with known labels, as illustrated in tests/test_providers.py.

Both provider adapters emit text fragments and a usage record. Free text can reach the browser as soon as a fragment arrives. The classification branch waits for the full document and validates it before exposing it. This costs some perceived latency but prevents the client from acting on invalid partial JSON.

Read the transaction in ledger.reserve. Two simultaneous reads of a remaining balance could both succeed before either writer commits. The workspace-scoped database lock serializes those admission decisions across workers. The lock is released before contacting the model. Slow inference therefore consumes a reservation without holding a database connection.

A timeout has an ambiguous cost. A provider can generate tokens even if the application never receives the final usage frame. Charging the reservation in that case bounds repeated attempts at the cost of occasional overestimation. Compare budget_tokens, provider_tokens and unconfirmed_attempts after an interrupted request.

Interview exercise: a stream emits its first paragraph and the connection fails. Trace why the gateway returns a terminal error and why retrying automatically at this point could duplicate text and incur another charge. Then compare this with a malformed classification that emitted no public result.
