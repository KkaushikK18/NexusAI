# Following one sales request

Open nexus/auth.py and trace a token from its signature to its issuer and subject. A valid signature identifies a caller. The workspace membership in PostgreSQL decides what that caller may do. Two providers can both issue the same subject string, which explains the composite identity key.

Follow the transaction in nexus/workspaces.py. A pooled connection will eventually serve another user. set_config with its third argument set to true scopes the actor to the current transaction. In nexus/workspace_service.py, require checks membership before checking a narrower capability. An outsider receives 404, while a member with insufficient privileges receives 403. In migrations/versions/identity.sql the row policies enforce membership independently of the route. The owner and privileged migration login sit outside this boundary.

Follow an order from generator/seed.py through order_items, payments and shipments. Integer cents avoid floating-point rounding. The seed controls NumPy and Faker, and dependency versions are locked. Composite foreign keys keep child rows attached to a parent in the same workspace. COPY batches records in one transaction. A workspace lock serializes concurrent imports. A retry checks the content fingerprint before regenerating evidence artifacts. Files are produced after commit, so retry the same seed to recover from an interrupted export.

Compare evidence.py with the sales view. One sums the generated Python records, one joins the persisted PostgreSQL rows. Agreement catches loading and join regressions. The checksum also detects changes to generator output. Gross receipts and refunds are reported separately. A warehouse association supports investigation, while missing carrier logs limit causal attribution.

The generator currently holds rows in memory. Tiny and small keep routine development lightweight. At higher volumes, stream batches and measure query plans around joins on workspace and order. Pool size also limits the number of simultaneous database requests.

Interview exercise: explain what a revoked analyst sees when replaying a previously valid token. Then run the integration test and locate the application check, the row policy and the view restriction that govern each step.
