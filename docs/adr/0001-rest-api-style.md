# ADR-0001: Use REST over HTTP with JSON for all APIs

**Status:** Accepted
**Date:** 2026-11-11
**Deciders:** Project owner (MVP product and engineering lead)

## Context

The Photographer Website MVP backend is built as a set of Python microservices, each with its own SQLite database. Services must expose APIs to client applications and call each other synchronously for the MVP scope. The team is small, the MVP must ship quickly, and the API surface is expected to be modest and resource-oriented (users, requests, offers and similar entities).

We need one consistent API style across all services so that contracts, tooling, error handling and testing are predictable. The choice affects every service contract, the developer and reviewer workflow, and how we document interfaces.

Forces at play:
- Simplicity and fast delivery for an MVP.
- Broad client compatibility (web, mobile, scripts) without client-side code generation requirements.
- Need for a machine-readable contract that agents and reviewers can check.
- Small team; minimal infrastructure.

## Decision

All APIs in the system, both client-facing and inter-service, are **REST APIs over HTTP with JSON payloads**.

Concretely:
- Resources are plural nouns in URIs (for example `/api/v1/users/{id}`); no verbs in paths.
- Standard HTTP methods and status codes are used with their usual semantics.
- JSON is the only request and response body format.
- A single error response format is defined by the architect and used by every service.
- Each service publishes an OpenAPI 3 specification in `docs/architecture/openapi/<service-name>.yaml`. The specification is the contract; code must match it.
- Every URI carries an explicit API version prefix (`/api/v1`).
- Outbound inter-service calls use explicit timeouts. Automatic retries are applied only to idempotent requests.

Events, messaging, gRPC, GraphQL or other interface styles are out of scope unless a future ADR supersedes this decision.

## Options Considered

### Option A: REST over HTTP/JSON (chosen)

| Dimension | Assessment |
|-----------|------------|
| Complexity | Low |
| Cost | Low: no extra infrastructure, runs on standard HTTP servers |
| Scalability | Adequate for MVP load; stateless services scale horizontally |
| Team familiarity | High |

**Pros:** Widely understood; easy to test with standard tools; OpenAPI tooling for documentation and validation; works with any client; simple error model with status codes.

**Cons:** Over-fetching and multiple round trips for composite views; no built-in streaming or push; contracts must be kept in sync manually unless generated or checked in CI.

### Option B: gRPC (Protocol Buffers)

| Dimension | Assessment |
|-----------|------------|
| Complexity | Medium: schema compilation, code generation, HTTP/2 tooling |
| Cost | Low to medium |
| Scalability | High for internal service-to-service traffic |
| Team familiarity | Lower for this team |

**Pros:** Strong typing, efficient binary payloads, good for internal calls.

**Cons:** Harder to call from browsers and simple clients without a gateway; more tooling for the MVP; less convenient for manual testing.

### Option C: GraphQL

| Dimension | Assessment |
|-----------|------------|
| Complexity | Medium to high: schema design, resolvers, N+1 query handling |
| Cost | Medium |
| Scalability | Requires careful query-cost control |
| Team familiarity | Lower for this team |

**Pros:** Flexible queries; clients fetch exactly the fields they need.

**Cons:** Adds a query layer over several services; caching and authorization are harder; overkill for a small, resource-oriented MVP API.

## Trade-off Analysis

The MVP prioritizes delivery speed, low operational overhead and clear contracts over the optimizations that gRPC or GraphQL provide. REST gives the lowest total complexity, and the main weaknesses (composite reads, manual contract sync) are addressed by the OpenAPI-per-service rule and reviewer checks. If internal call volume or latency later becomes a measured problem, a new ADR can introduce gRPC for specific internal paths.

## Consequences

- **Easier:** onboarding, manual testing with HTTP tools, contract review through OpenAPI files, and reviewer checks against a known style.
- **Harder:** composite views that span services require multiple calls or an aggregation endpoint; that aggregation logic must be designed explicitly.
- **Must revisit:** if measured latency or payload size between services becomes a bottleneck, or if a real-time client requirement appears (for example, push updates), evaluate gRPC for internal calls or events for push via a new ADR.
- Every service must maintain its OpenAPI spec; the code-reviewer agent checks conformance.

## Action Items

1. [ ] Create `docs/architecture/openapi/` and add an OpenAPI 3 skeleton for each service once services are defined.
2. [ ] Define the shared error response format and record it in `docs/architecture/overview.md`.
3. [ ] Define API versioning and pagination conventions in `docs/architecture/overview.md`.
4. [ ] Add a CI or local check that validates OpenAPI files (for example with an OpenAPI linter) once tooling is chosen (see a future ADR).
5. [ ] Write ADR-0002 on the microservices and per-service SQLite data ownership decision.
