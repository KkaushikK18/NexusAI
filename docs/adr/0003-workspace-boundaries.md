# 0003 · Workspace identity and business data

Phase 1 uses two schemas in one PostgreSQL database to fit the local memory budget. Alembic owns schema changes. A separate login with a small connection pool serves HTTP requests. The loader uses migration credentials offline. Business tables have composite foreign keys so related records must belong to the same workspace.

Authentication establishes the issuer and subject. The request transaction resolves that pair to an internal user ID. A transaction-local setting carries the ID into row policies and expires on commit or rollback. The membership table supplies the current role on every request, so revocation applies to the next request even when a token remains valid.

Workspace services check capabilities. PostgreSQL independently filters workspace and membership rows. The runtime login can select an approved aggregate view whose definition checks membership. It has no direct grants on raw sales tables. The application supplies SQL and trusted identity context. The runtime login must never be handed to an agent or exposed through an arbitrary SQL endpoint. A future SQL tool needs a separately constrained execution identity.

The local token issuer is an offline development command. Production authentication accepts RS256 API access tokens with an explicit issuer, audience and HTTPS JWKS endpoint. Only the small local profile uses symmetric keys. Linking accounts across issuers and ownership transfer require explicit future workflows.
