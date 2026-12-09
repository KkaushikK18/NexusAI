# 0001 · Start with a modular monolith

Accepted for Phase 0. A single API lets one developer trace a request without distributed deployment overhead. Modules will separate domain services, persistence and provider adapters as features arrive. An independently deployable worker can reuse those modules when durable background work begins. Splitting a module into a service later requires evidence of independent scaling or ownership needs.
