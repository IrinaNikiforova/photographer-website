# ADR-0002: Microservices with one SQLite database per service

- Status: Accepted (owner, 2026-11-11)
- Date: 2026-11-11
- Related requirements: REQ-001 (BR-7, BR-9, BR-19, BR-20, BR-46; AC-20, AC-21). Project-level decision; no single REQ owns it.

## Context

The Photographer Website MVP backend is split into services. The project owner has stated the following decisions directly. They were not yet recorded as a formal ADR, so this ADR records them and remains Proposed until the owner accepts it:

- The backend is built as microservices in Python 3.12+.
- Each service owns its data and uses its own SQLite database file.
- No service reads or writes another service's database.
- All APIs are REST over HTTP with JSON (ADR-0001).

REQ-001 is the first requirement that needs a service boundary. Its account data (identity fields, role, account status, failed login counter, creation date, password hashes and tokens) is a single consistency domain: the lockout counter must update atomically with the login check, and the token lookup must see the current account status and role. Those rules keep all of that data inside one service.

The MVP favours simplicity and a small team, so the number of services must stay small and the infrastructure minimal.

## Decision

1. The backend is a set of independent Python 3.12+ services. Each service exposes a REST API (ADR-0001) and owns its data.
2. Each service has exactly one SQLite database file, private to that service. Other services never open that file. Cross-service references use IDs only (for example, a future request record stores a `userId`, not a foreign key into another database).
3. The `user-service` is the first service. It owns the user accounts, credentials, login sessions (tokens) and the failed-login counter. It is the only authority for account status and role.
4. A service makes outbound calls only through its published REST API, with explicit timeouts (see `docs/architecture/overview.md`).
5. Each service runs as a single process with a single writer against its SQLite file. A service's database file must be on local disk, not on a network file system.
6. Services are split by business capability, not by technical layer. The user-service does not contain request or offer logic.

## Alternatives considered

- **A. Single modular monolith with one database.** Simplest to build and deploy, with transactions across all data. Rejected by the owner's stated decision. It also does not give each capability its own data boundary.
- **B. Microservices sharing one SQLite file.** Avoids cross-database IDs. Rejected: SQLite allows only one writer at a time for the whole file, so services would block each other, and shared tables would couple schemas. It also breaks the owner's rule.
- **C. Microservices with a server database per service (for example PostgreSQL).** Better concurrency and horizontal scaling per service. Rejected for the MVP: it adds infrastructure (a database server per service) that the MVP scope does not justify. Revisit if write load or horizontal scaling is measured as a problem; that change needs a new ADR.
- **D. Microservices with a shared event bus.** Not chosen. ADR-0001 excludes events unless a new ADR introduces them. No REQ-001 rule needs asynchronous propagation.

## Consequences

Positive:
- Each service's data and schema are private, so a service can change its schema without breaking others.
- Account rules (lockout, role, status) live in one place, so the REQ-001 rules can be enforced atomically.
- No database server to run for the MVP.

Negative:
- SQLite allows one writer per file. Each service must keep write transactions short (see `docs/architecture/services/user-service.md`, section "Concurrency").
- A service cannot be scaled to several replicas that write to the same SQLite file. Horizontal scaling of a service means a migration to a server database (a future ADR).
- No cross-service transactions. Any multi-service operation needs an explicit compensation or a single owner. The MVP avoids such operations.
- Cross-service validation of tokens depends on the user-service being available (see ADR-0003).

Follow-up work:
- Owner to accept or amend this ADR.
- Architect: ADR for the framework, migrations, configuration and testing libraries (not part of this change).
- Developer: create `services/user-service/` once the design is accepted.
- Architect: record each new service boundary in `docs/architecture/overview.md` as it is defined.
