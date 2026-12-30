---
name: requirements-format
description: Use when writing or editing requirement documents in docs/requirements/, including REQ files, business rules (BR), acceptance criteria (AC), open questions (OQ), the glossary, and status changes. Defines IDs, statuses, the [STATED], [DERIVED], [ASSUMPTION], [CONTESTED] markers and the history rules.
---

# Requirements format

Requirements live in `docs/requirements/`. The BA agent owns them. Other agents may read them and propose changes through the BA.

## Files

| File | Purpose |
|------|---------|
| `REQ-NNN-short-title.md` | One feature area. Sequential IDs, never reused. |
| `README.md` | Index: each REQ with status, blocking open questions, and non-blocking open questions. |
| `open-questions.md` | All OQ entries, with status and answer. |
| `glossary.md` | Domain terms and their definitions. |

## REQ file structure

```markdown
# REQ-NNN: <Title>

- Status: Draft | Ready | Approved | Implemented | Deprecated
- Priority: Must | Should | Could
- Owner: <user or team>
- Last updated: YYYY-MM-DD

## Description
What the business needs and why.

## Business rules
- BR-1 [STATED]: ...
- BR-2 [DERIVED]: ... (follows from BR-1 and BR-7)

## Acceptance criteria
- AC-1 [STATED]: Given ..., when ..., then ...

## Out of scope
...

## Dependencies and open questions
- OQ-NNN ...

## History
- YYYY-MM-DD (round N): what changed and why.
```

## IDs

- `REQ-NNN`: requirement. Three digits.
- `BR-n`: business rule, numbered within the document and never reused. Deprecated rules keep their number with a `Superseded` note.
- `AC-n`: acceptance criterion, numbered within the document. Each AC must be testable with a clear expected result.
- `OQ-NNN`: open question, numbered across the whole folder. Never reuse an ID.
- Test cases in `docs/qa/` reference `AC-n`, not the other way round.

## Markers

Every rule and criterion carries one marker:

| Marker | Meaning |
|--------|---------|
| `[STATED]` | The owner said it. Cite the round in the History entry when it was added. |
| `[DERIVED]` | Follows from stated rules. Name the rules it derives from. |
| `[ASSUMPTION]` | Not confirmed. Must have an OQ entry. Must not be implemented as fact without the design noting it. |
| `[CONTESTED]` | Conflicts with another statement. Keeps the text unchanged until the owner decides. Must have a Conflict entry in open questions. |

When an owner answer changes a rule, do not silently edit the old text. Either update the text and mark it `[STATED]` with the round, or mark the old rule `Superseded` and add a new one. The History section records which.

## Status meanings

- **Draft**: content is being written; open questions may block it.
- **Ready**: no blocking open question remains. Design can start. Assumptions may still be open.
- **Approved**: the owner has confirmed all assumptions and non-blocking questions that affect the scope.
- **Implemented**: code and tests exist and are traced to the ACs.
- **Deprecated**: no longer applies. Keep the file.

A requirement with an open `[CONFLICT]` cannot be Ready.

## Open questions

Each entry has: ID, question, owner (`user`, `ba`, `architect`), status (`Open`, `Partially answered`, `Answered`, `Superseded`, `Conflict`), a blocking flag, and the answer with its round.

Questions that block Ready must be answered by the owner before the status changes. Questions that do not block can wait for Approved.

## Glossary

- One row per term: term, definition, and the REQ IDs that use it.
- Use the same term everywhere. Do not add synonyms (for example, use "BLOCKED", not "locked").
- Role names are `USER` and `ADMIN`. There is no separate super-admin role (owner decision).

## Writing rules

- English only, plain sentences, one rule per bullet.
- State behavior, not implementation. Endpoints, schemas and storage belong to the architect's design.
- Use concrete values: numbers, lengths, status codes where the user-visible result depends on them.
- Avoid "should", "may", "etc." in rules. Say exactly what happens.
- Do not invent business rules. Anything not stated by the owner is an assumption or an open question.

## Checklist before handing to the architect

1. Every BR and AC has a marker.
2. Every `[ASSUMPTION]` has an OQ entry.
3. No `[CONTESTED]` item without a Conflict entry.
4. The README index lists the REQ with the correct status and blocking questions.
5. The History has an entry for this round.
6. Passwords, tokens and personal data never appear as real values. Use placeholders except where the owner gave a value for a seed account.
