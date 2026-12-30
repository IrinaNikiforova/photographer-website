# ADR-0007: Service split for photo sharing and offer packages

- Status: Accepted (owner, 2026-12-01). Requirements REQ-002 and REQ-003 are still Draft in the requirements folder.
- Date: 2026-12-01
- Related requirements: REQ-002 (BR-1 to BR-24, AC-1 to AC-23; open OQ-048, OQ-081 to OQ-083); REQ-003 (BR-1 to BR-21, AC-1 to AC-33; open OQ-060, OQ-084 to OQ-089); REQ-001 (BR-25, BR-35, BR-40, BR-53 to BR-55).
- Keeps in force: ADR-0001 (REST over HTTP/JSON), ADR-0002 (one SQLite file per service, IDs only across services), ADR-0003 (opaque tokens, validated by user-service), ADR-0005 (Flask on Waitress), ADR-0006 (test automation). Does not change any Accepted ADR.

## Owner decision (2026-12-01)

- Q1: accepted. Two services are added: `photo-service` and `catalog-booking-service`. Decisions 1 to 7 stand as written.
- The owner decisions on photo and package rules (Q9 to Q13) are recorded in the service designs and the draft contracts, not in this ADR.

## Context

REQ-002 (photos) and REQ-003 (packages and bookings) need data that is not account data. The owner asked the architect to decide:

- which service owns photos (OQ-048), and how a photo refers to its selected user without reading another service's database;
- which service owns packages and the bookings created by choosing a package (OQ-060).

The user-service owns accounts, roles, account status and tokens (ADR-0002, user-service design section 1). Its SQLite file is on the path of every protected call in the system (ADR-0003), so its write load and its availability must stay small and predictable.

## Decision

1. **Two new services.**
   - `photo-service`: photos (metadata and file content), the selected user of each photo, and likes.
   - `catalog-booking-service`: packages (draft and published), availability slots, and bookings. A booking may exist without a package (REQ-003 BR-20).
   - The user-service keeps its current responsibility. Its changes are the amendments in ADR-0009, ADR-0010 and ADR-0011, and the amendment proposal in `docs/architecture/services/user-service-amendments.md`.
2. **Data owners (answers to OQ-048 and OQ-060, proposed).**
   - OQ-048: `photo-service` owns photos. Photo files are stored on the local disk of the photo-service host, not in the SQLite file. Metadata and likes are in the photo-service SQLite file. Decision detail is in ADR-0008.
   - OQ-060: `catalog-booking-service` owns packages and bookings, including the booking created by choosing a package (REQ-003 BR-10).
   - `user-service` owns accounts, roles, statuses and tokens. It is the only authority on who a caller is.
3. **Cross-service references are IDs only.** `photo-service` stores `selectedUserId` and `uploadedByUserId`. `catalog-booking-service` stores `userId` on bookings. Neither service stores a user's name, e-mail, role or status as a copy. No service opens another service's file. No foreign keys cross services.
4. **Call graph (synchronous REST only, ADR-0001).**
   - `photo-service` calls `user-service`: `GET /api/v1/users/me` (every protected request) and `GET /api/v1/users/{userId}` (when an ADMIN sets a selected user, to check that the account exists and has role USER).
   - `catalog-booking-service` calls `user-service`: `GET /api/v1/users/me` (every request that carries a token) and `GET /api/v1/users/{userId}` (when an ADMIN creates a booking for another user, to check that the account exists).
   - No service calls `photo-service` or `catalog-booking-service`. No events or queues are introduced.
5. **Token validation for protected calls.** Each new service validates the token of every request that needs authentication by calling `GET /api/v1/users/me` on `user-service` with the same `Authorization` header (ADR-0003, decision 8). The result rules and timeouts are in `docs/architecture/overview-proposal-rev3.md`, section 3.
   - The caller must check the BLOCKED rule through this call. `user-service` returns 401 for a BLOCKED account. The new services also refuse any 200 whose `accountStatus` is not `ACTIVE`. They never read the user-service database and never cache a validation result.
6. **Anonymous package browsing does not depend on user-service.** REQ-003 BR-8 allows package browsing without authentication. A request with no `Authorization` header is served without any call to `user-service`. A request that carries a token is validated (so a BLOCKED user gets 401, REQ-003 AC-31).
7. **Each service** has its own SQLite file (ADR-0002), its own OpenAPI contract, Flask on Waitress (ADR-0005), and the error body of overview section 3.5.

## Alternatives considered

- **(a) Two services: `catalog-booking-service` and `photo-service` (chosen).**
  - Pros: packages and bookings share one consistency domain. A booking is created with a package snapshot and a slot check in one SQLite transaction. Photos have a different profile: large files, disk I/O and a different write pattern. Their failure domains are separate.
  - Cons: two more processes and SQLite files. Two more services depend on user-service.
- **(b) One `content` service for photos, packages and bookings.**
  - Pros: one process and one file.
  - Cons: file uploads of up to 10 MB and booking writes would compete for the same single SQLite writer. Unrelated failure domains would share a process. Photos and packages have no shared data (REQ-002 and REQ-003 both state that no link exists).
- **(c) Extend user-service with photos, packages and bookings.**
  - Rejected. ADR-0002 (decision 6) says user-service contains no request or offer logic. It would also put large photo writes and booking writes on the SQLite file that every protected call reads. An upload would then slow down token validation for all services.
- **(d) Three services: photos, packages, bookings.**
  - Rejected for the MVP. Booking creation needs the package data, a slot check and the new booking in one atomic step. Splitting packages from bookings would need either a cross-service transaction (ADR-0002 forbids the design) or a copy of package data that drifts. No requirement needs the split.

## Consequences

Positive:
- Every piece of data has one owner. No service needs a distributed transaction in the MVP.
- Account rules stay in user-service, so BLOCKED and role changes apply to all services at the next request.
- Uploads and booking writes do not share a SQLite writer with the token database.

Negative:
- Three services and three SQLite files to run, back up and migrate. Deployment is a process-per-service sketch (overview proposal, section 5); a container or process manager is a later ADR.
- user-service is on the path of every protected call in all services. Its availability caps the availability of every authenticated feature (overview proposal, section 4).
- `photo-service` keeps two stores (SQLite rows and files on disk). ADR-0008 defines the write order that keeps them consistent.
- Deleting a user leaves stale IDs in photos and bookings (ADR-0011).

Follow-up work:
- Owner approval of the split: given (2026-12-01, Q1).
- Architect: service designs and OpenAPI files are accepted (2026-12-01). The two services are recorded in `docs/architecture/overview.md`, revision 3 (2026-12-01).
- BA: REQ-002 and REQ-003 are Draft. Their open items block the two services (see `docs/architecture/implementation-plan.md`, section 5). They do not block the user-service changes.

## Architect note (2026-12-01): OQ-048 and OQ-060 are answered by this ADR

This note records the answers. It does not change decisions 1 to 7.
- OQ-048 (photo storage and owning service) is answered by decision 2 of this ADR (`photo-service` owns photos) and by ADR-0008, decision 1 (photo files on the local disk of the photo-service host, metadata and likes in its SQLite file).
- OQ-060 (owning service of packages and bookings) is answered by decisions 1 and 2 of this ADR (`catalog-booking-service` owns packages, availability slots and bookings, including the booking created by choosing a package, REQ-003 BR-10).
- Closing the OQ entries in `docs/requirements/open-questions.md` is the BA's task.
