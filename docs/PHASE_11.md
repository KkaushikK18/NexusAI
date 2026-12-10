# Phase 11 controlled execution

Open **Workspaces → Controlled actions** as a workspace operator or administrator. Submit a ticket proposal with a title, department, description and priority. An administrator can inspect the exact proposal and approve or reject it. An operator or administrator can then execute the approved action separately. The panel displays its event history and durable ticket receipt.

The supported write creates a business ticket in the local PostgreSQL-backed destination. The destination commits independently from the execution receipt and is outside the agent's read-only tool catalog. There is no external vendor connector in this phase. Operators can submit and execute, and administrators alone can approve or reject. The API permits administrators to approve their own proposals. The only allowed tool is the typed ticket writer. The API optionally binds authorized research evidence IDs to a proposal.

A proposal is immutable and expires after 24 hours. Approval records bind the action, workspace, exact tool, canonical argument hash, approver, capability and expiry. Changed arguments require a new proposal. Pending approval consumes no worker. Rejected and expired proposals cannot start a new destination write. An expired pending proposal is displayed as expired and records the transition when execution is requested.

Execution records intent before calling the destination. Each retry looks up the original workspace and action ID before writing. An action-row lock serializes destination access, and the destination enforces unique operation IDs. A matching committed ticket can be reconciled even after approval expires. Receipt insertion and the success event commit together. The database checks approval, digest and argument binding before allowing a ticket insert, and the receipt references the exact destination ticket. This single-ticket guarantee applies to this PostgreSQL destination.

Append-only status events stream over authenticated Server-Sent Events. Streams reconnect using the last seen sequence number and check workspace access on each poll. Events carry status, sequence and timestamp. Actions and receipts remain available after a browser disconnect or service restart. Recovery is request-driven through **Resume and reconcile** or a repeated execute API request. Migrations 011 and 012 install the workflow and destination constraints.

## Verification

The integration test interrupts execution after committing the business ticket and before finalizing the receipt. It retries concurrently and verifies one ticket, one receipt and one success event. It also checks proposal digest binding, role enforcement, tenant isolation, rejection, expiration and event replay. All destination writes during automated verification ran in an isolated test database.

All 27 backend tests passed. Ruff lint and formatting, strict mypy, the web check and the production Next.js build passed. Migration 012 is applied locally. The Meridian action list and workspace page both returned HTTP 200 through the local web app. Manual browser interaction was not checked.
