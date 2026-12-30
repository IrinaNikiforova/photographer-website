# Photographer Website MVP Documentation

Entry point for all project documentation. All documents are written in English.

## Sections

- **Requirements** (`docs/requirements/`): what the business needs and why.
  - Index: `docs/requirements/README.md`
  - Glossary: `docs/requirements/glossary.md`
  - Open questions: `docs/requirements/open-questions.md`
  - REQ-001 User management: `docs/requirements/REQ-001-user-management.md` (Ready)
  - REQ-002 Photo sharing: `docs/requirements/REQ-002-photo-sharing.md` (Draft)
  - REQ-003 Offer packages: `docs/requirements/REQ-003-offer-packages.md` (Draft)
- **Architecture decisions** (`docs/adr/`): accepted and proposed decisions, numbered sequentially.
  - ADR-0001 REST over HTTP with JSON for all APIs: `docs/adr/0001-rest-api-style.md` (Accepted)
- **Architecture** (`docs/architecture/`): system overview, service designs and OpenAPI contracts. Not yet created; to be written by the architect. The OpenAPI contracts will live in `docs/architecture/openapi/`.

## Fixed technical constraints

- Backend: microservices in Python, each service with its own SQLite database (see ADR-0001 and the planned ADR-0002).
- APIs: REST over HTTP with JSON, versioned under `/api/v1` (ADR-0001).
