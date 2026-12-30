# catalog-booking-service design

- Status: Accepted by owner (design, 2026-12-01), revision 3 (owner approval 2026-12-10; section 12). Decisions Q10, Q11 and Q12 of 2026-12-01 are applied. Revision 2 applies the owner's answers of 2026-12-01 to OQ-090 (last slot start 15:00, last slot 15:00 to 16:00), to the slot time zone (`America/Toronto`) and to the config name (`SLOT_LAST_START_TIME`). OQ-090 no longer blocks the availability and booking endpoints. REQ-003 is still Draft in the requirements folder; the open items in section 10 are listed there.
- Date: 2026-12-10 (revision 3; revision 2 dated 2026-12-01)
- Requirement: REQ-003 (Draft, Priority Must). Trace IDs: BR-n and AC-n of REQ-003.
- Decisions: ADR-0007 (service split; this service owns packages and bookings, OQ-060; Accepted), ADR-0001 (REST/JSON), ADR-0002 (SQLite per service, IDs only), ADR-0003 and ADR-0009 (tokens), ADR-0005 (Flask on Waitress), ADR-0011 (stale user IDs after a user is deleted).
- OpenAPI contract: [../openapi/catalog-booking-service.yaml](../openapi/catalog-booking-service.yaml), version 1.0.1 (the contract; code must match it).
- Tags: **[ASSUMPTION]** is a choice the requirement does not state; each one names its open question. **[PROPOSAL]** is an architect choice that the owner has not confirmed.

## 1. Responsibility

`catalog-booking-service` is the single owner of:
- packages: name, description, price, discount, photo-session duration, number of people, and the draft or published state (BR-1 to BR-6, BR-19);
- availability slots and the calendar rule (BR-15, BR-16; section 6.3);
- bookings: created by choosing a package, by an ADMIN for a user, or without a package (BR-10, BR-16, BR-20); changed (BR-17); cancelled (BR-21).

A booking stores the user's ID (`userId`). It never stores the user's name, e-mail, role or status.

Out of scope (REQ-003): payment, tax calculation and display (OQ-087), media for packages, any link to photos (REQ-002).

## 2. Actors and authorization

Anonymous requests are served only where the table says so. A request with a token is validated first (section 7).

| Operation | Anonymous | USER (own booking) | USER (other) | ADMIN |
|-----------|-----------|--------------------|--------------|-------|
| List and view PUBLISHED packages | 200 (BR-8, AC-6, AC-16) | 200 (AC-6) | 200 | 200 |
| View a DRAFT package | 404 `PACKAGE_NOT_FOUND` | 404 | 404 | 200 (owner decision Q11) |
| Create, edit, delete a package; publish or unpublish (PATCH `state`) | 401 | 403 (BR-6, AC-5, AC-25) | 403 | 201, 200 (BR-6, Q11) |
| Choose a PUBLISHED package (create a booking) | 401 (AC-26) | 201 (BR-7, AC-7); BLOCKED: 401 (AC-8) | 201 for self | 201, for self or for a predefined user (BR-7, BR-16, AC-20, AC-24) |
| Read a booking | 401 | 200 own (403 for well-formed IDs of others) | 403 | 200 |
| Change a booking (`PATCH`) | 401 | 200 own (AC-22) | 403 (AC-23) | 200 (AC-22) |
| Cancel a booking | 401 | 200 own (AC-29) | 403 (AC-30) | 200 (AC-29) |
| Availability (calendar) | 401 | 200 | 200 | 200 |

Notes:
- A BLOCKED USER gets 401 for every request with a token, including package browsing (AC-31, BR-8).
- For a USER, a well-formed booking ID that is not theirs gets 403, whether or not the booking exists (BR-24 pattern, user-service section 5.3). A malformed booking ID gets 404 `BOOKING_NOT_FOUND` for every role.
- Package browsing without a token does not call user-service (ADR-0007, decision 6). A request with a token is validated.
- A DRAFT package is hidden from USER and anonymous callers. It is visible to the ADMIN, who can publish it (owner decision Q11).
- Choosing a DRAFT package for a booking: 404 `PACKAGE_NOT_FOUND` for a USER, 409 `PACKAGE_NOT_PUBLISHED` for an ADMIN (AC-35, owner decision 2026-12-10; section 6.2 step 3).

## 3. Data model

One SQLite file `catalog-booking-service.sqlite3`. Money is stored as an integer count of ten-thousandths of a CAD dollar (4 decimal places, REQ-003 BR-12). No floating-point money.

```sql
CREATE TABLE packages (
  id               TEXT    PRIMARY KEY,                 -- UUID v4
  name             TEXT    NOT NULL,                    -- trimmed, 1 to 128 characters (BR-3); not unique (BR-14)
  description      TEXT    NOT NULL,                    -- trimmed, 1 to 500 characters, one line (BR-4, BR-13)
  price_units      INTEGER NOT NULL CHECK (price_units >= 0),              -- CAD x 10 000 (BR-12)
  discount_type    TEXT    NULL CHECK (discount_type IN ('PERCENT', 'FIXED')),
  discount_value   INTEGER NULL,                        -- PERCENT: 0 to 100; FIXED: amount deducted, 0 to price_units (section 5.2)
  duration_minutes INTEGER NOT NULL CHECK (duration_minutes BETWEEN 1 AND 60),  -- total of hours and minutes; maximum 60 (owner decision Q12)
  people_min       INTEGER NULL,                       -- optional range, set by ADMIN, both or neither (BR-12; OQ-089 a)
  people_max       INTEGER NULL,
  state            TEXT    NOT NULL CHECK (state IN ('DRAFT', 'PUBLISHED')),       -- BR-19; both directions by PATCH (Q11)
  created_at       TEXT    NOT NULL,                   -- UTC, ISO 8601 with Z
  updated_at       TEXT    NOT NULL
);

CREATE TABLE bookings (
  id                       TEXT    PRIMARY KEY,         -- UUID v4
  user_id                  TEXT    NOT NULL,            -- booking's USER, or ADMIN-created target (BR-16); no foreign key
  package_id               TEXT    NULL,                -- NULL = no package (BR-20); kept after the package is deleted (BR-11, owner decision 2026-12-10). No foreign key, so the row outlives the package
  -- snapshot of the package at booking time: a later edit or delete does not change the booking (BR-11)
  package_name             TEXT    NULL,
  package_description      TEXT    NULL,
  package_price_units      INTEGER NULL,
  package_discount_type    TEXT    NULL,
  package_discount_value   INTEGER NULL,
  package_duration_minutes INTEGER NULL,
  package_people_min       INTEGER NULL,
  package_people_max       INTEGER NULL,
  number_of_people         INTEGER NOT NULL CHECK (number_of_people >= 1),   -- stored in the booking (owner decision Q12) [PROPOSAL: required, OQ-089]
  starts_at                TEXT    NOT NULL,            -- UTC, on the slot grid (section 6.3)
  ends_at                  TEXT    NOT NULL,            -- UTC = starts_at + 60 minutes (one whole slot, owner decision Q10)
  status                   TEXT    NOT NULL CHECK (status IN ('ACTIVE', 'CANCELLED')),  -- cancelled bookings are kept (OQ-086 a, proposal)
  created_at               TEXT    NOT NULL,
  updated_at               TEXT    NOT NULL
);
CREATE INDEX ix_bookings_time ON bookings (status, starts_at);
CREATE INDEX ix_bookings_user ON bookings (user_id, starts_at);
CREATE INDEX ix_packages_state ON packages (state, created_at, id);   -- list of PUBLISHED packages (4.1)
CREATE INDEX ix_packages_created ON packages (created_at, id);        -- list of all packages for an ADMIN (4.1)
```

Rules:
- The booking duration is not stored: every booking occupies one 60-minute slot (owner decision Q10). The package duration is a property of the package and of the snapshot, and does not change the slot.
- The package snapshot keeps the duration, so a booking shows the package as it was.
- When a package is deleted, its ID stays in `bookings.package_id` (BR-11, owner decision 2026-12-10). The ID then matches no package row, and the booking shows its snapshot.

## 4. Endpoints (summary; full schemas in the OpenAPI file)

| Method and path | Who | Success | Notes |
|-----------------|-----|---------|-------|
| `GET /api/v1/packages` | anonymous, USER, ADMIN | 200 `{items, nextCursor}` | PUBLISHED only for anonymous and USER; ADMIN sees all (Q11). 10 per page, `cursor` only (owner decision 2026-12-10; section 4.1). |
| `POST /api/v1/packages` | ADMIN | 201 Package | Required: name, description, priceCad, durationHours, durationMinutes (BR-5). Optional: discount, peopleMin, peopleMax, state (default DRAFT, BR-19). |
| `GET /api/v1/packages/{packageId}` | per 2 | 200 Package | DRAFT: 404 for non-ADMIN (Q11). |
| `PATCH /api/v1/packages/{packageId}` | ADMIN | 200 Package | Partial. `state` changes between DRAFT and PUBLISHED in both directions (Q11). Existing bookings are unchanged (BR-11). |
| `DELETE /api/v1/packages/{packageId}` | ADMIN | 200 `{id, deleted: true}` | Bookings keep their snapshot and their `package_id` (BR-11, owner decision 2026-12-10). A success without a body is 200 with JSON (owner decision Q7). |
| `GET /api/v1/availability` | USER, ADMIN | 200 `{date, timeZone, slots}` | Query: `date` (YYYY-MM-DD). Slots are available start times only (BR-15, AC-27). The package does not change the slot (Q10). |
| `POST /api/v1/bookings` | USER, ADMIN | 201 Booking | Body: `startsAt`, `numberOfPeople`, optional `packageId`, optional `userId` (ADMIN only). Choosing a package creates a booking (BR-10, BR-18). A DRAFT package: 404 for a USER, 409 for an ADMIN (AC-35). |
| `GET /api/v1/bookings/{bookingId}` | per 2 | 200 Booking | |
| `PATCH /api/v1/bookings/{bookingId}` | owner, ADMIN | 200 Booking | Body: `startsAt` (date and time only) [ASSUMPTION, OQ-070]. Only ACTIVE bookings. |
| `POST /api/v1/bookings/{bookingId}/cancellation` | owner, ADMIN | 200 Booking (`status` = CANCELLED) | Idempotent. Frees the slot [proposal, OQ-086 b]. No time limit [OQ-086 c open]. |
| `GET /api/v1/health` | none | 200 `{"status": "ok"}` | [ASSUMPTION, as in user-service] |

There is no endpoint to list bookings: REQ-003 does not state a need for it. The BA is asked to confirm (section 10).

### 4.1 Package list paging (owner decision 2026-12-10)

- Page size is 10, fixed, as photo-service (REQ-002 BR-16). There is no `limit` parameter; a `limit` query value is ignored.
- Order: `created_at` descending, then `id` descending [PROPOSAL; REQ-003 states no order].
- Cursor: an opaque, URL-safe string that encodes `(created_at, id)` of the last item of the page. The query is `WHERE (created_at, id) < (:t, :id)`, so new packages do not shift earlier pages. `created_at` does not change when a package is edited, so a package does not move in the list when it is edited.
- The visibility filter (PUBLISHED only for anonymous and USER, section 2) is applied in the query, before the page is cut.
- `nextCursor` is `null` on the last page. An invalid cursor is 400 `VALIDATION_FAILED` on field `cursor`.
- Response: `{items, nextCursor}`. `items` holds at most 10 packages.

## 5. Value rules (REQ-003 BR-2 to BR-5, BR-12, BR-13)

### 5.1 Package fields

- `name`: trimmed; 1 to 128 characters (Unicode characters, counted after trimming). A name that is only spaces is refused (AC-33). Not unique.
- `description`: trimmed; 1 to 500 characters; no line break characters (AC-32).
- `priceCad`: a string with up to 4 decimal places, not negative, `0` allowed (AC-19). Example `"10.1234"`. A JSON number is not accepted, to avoid binary floating point. Tax is not added or shown until OQ-087 is answered (BR-12).
- `discount` (optional): `{"type": "PERCENT", "value": 0..100}` or `{"type": "FIXED", "value": amount}` (owner decision Q12). See 5.2.
- Duration: `durationHours` 0 or 1, and `durationMinutes` 0 to 59 (AC-17 as amended by Q12). The total is 1 to 60 minutes. 0 hours and 0 minutes is refused (OQ-074). A total above 60 minutes is refused (Q12, replaces the 24-hour example of AC-17 and the 1440-minute placeholder).
- `peopleMin` and `peopleMax` (optional, both or neither; whole numbers) [ASSUMPTION, OQ-089 a]. A non-integer is 400 (AC-18).

### 5.2 Discount storage and rules (owner decision Q12)

- PERCENT: `discount_value` is a whole number from 0 to 100 inclusive (AC-15).
- FIXED: the amount is deducted from the price. `discount_value` is in price units with `0 <= discount_value <= price_units`. The result is never below zero (Q12, AC-10). A FIXED amount equal to the price is accepted (the result is 0).
- Both are checked in the application before the write. The `CHECK` constraint in section 3 covers only the simple ranges.
- Revision 1 returns no discounted price. A computed price, and the rounding of a percentage result to 4 decimal places, are not needed by the contract. If REQ-003 later asks for a discounted price, it is a new non-breaking field, and the rounding rule is then decided. It has no OQ ID yet; the earlier label OQ-091 was reused by mistake and is the photo size question, so the BA must assign an ID (section 10).

## 6. Flows

### 6.1 Package creation, publication and change (AC-1 to AC-4, AC-11, AC-13 to AC-19, AC-25)

1. ADMIN token required (401 without, 403 for USER, AC-5). Validate all fields (400 with detail codes, nothing stored).
2. Insert with `state` DRAFT unless the request sets PUBLISHED.
3. Publish: PATCH with `state` PUBLISHED. Unpublish: PATCH with `state` DRAFT (Q11). Both are allowed.
4. Editing or deleting a published package changes only the package (AC-11). Bookings keep their snapshot. A delete also keeps the `packageId` of existing bookings (owner decision 2026-12-10).

### 6.2 Booking creation (AC-7, AC-9, AC-20, AC-24, AC-27, AC-28)

1. Authenticate (section 7). A BLOCKED user gets 401 (AC-8).
2. Resolve the target user: the caller, or `userId` for an ADMIN. A USER sending another `userId` gets 403. For an ADMIN, `userId` is checked with `GET /api/v1/users/{userId}` on user-service (ADMIN's token); an unknown account gives 400 `UNKNOWN_USER` on `userId`.
3. If `packageId` is present, the package must be PUBLISHED (owner decision Q11). A malformed `packageId` is 400 `VALIDATION_FAILED` on `packageId`. Otherwise:
   - unknown package: 404 `PACKAGE_NOT_FOUND`, for every caller [PROPOSAL; AC-35 does not cover an unknown ID];
   - DRAFT package, caller is a USER: 404 `PACKAGE_NOT_FOUND` (AC-35; the package is hidden from the USER);
   - DRAFT package, caller is an ADMIN: 409 `PACKAGE_NOT_PUBLISHED` (AC-35, owner decision 2026-12-10).
   A booking exists only for a published package. Bookings made before an unpublish are not changed (BR-11).
   `NOT_CHOOSABLE` is not returned any more (revision 3).
4. `numberOfPeople` is required, a whole number of at least 1, and stored in the booking (owner decision Q12; the required rule is a [PROPOSAL] under OQ-089). The range check against the package (OQ-089 c) is not applied until the BA answers. Failure: 400 `VALIDATION_FAILED` on `numberOfPeople`.
5. `startsAt` must be a UTC timestamp on the slot grid of section 6.3. Otherwise 400 `NOT_A_SLOT` on `startsAt`.
6. In one `BEGIN IMMEDIATE` transaction: check that no ACTIVE booking overlaps `[startsAt, startsAt + 60 minutes)`; if one does, roll back and return 409 `SLOT_UNAVAILABLE` (AC-27). Otherwise insert the booking with the package snapshot, then commit. Two concurrent requests for the same slot are serialised by the write lock: one gets 201, the other 409.
7. Choosing a package again creates a separate booking (BR-18, AC-9).
8. A booking without a package (`packageId` absent) is stored with `package_*` NULL and the same 60-minute slot (AC-28, Q10).

### 6.3 Slot grid (owner decision Q10; owner answers to OQ-090 and the time zone, 2026-12-01)

- Slot length and grid step: 60 minutes, fixed. A booking occupies one whole slot, whatever the package duration (Q10).
- Slot starts: 08:00, 09:00, ..., 15:00, eight starts per day. The first start is `SLOT_OPENING_TIME` (08:00) and the last start is `SLOT_LAST_START_TIME` (15:00). The last slot runs from 15:00 to 16:00 (owner answer to OQ-090, 2026-12-01; REQ-003 BR-22, AC-36, AC-42). A start at 16:00 or later, or a time that is not on the hourly grid, is not a slot start and is refused with `NOT_A_SLOT` (6.2 step 5).
- Time zone: slot times are local times in `America/Toronto` (owner answer, 2026-12-01; REQ-003 BR-22). The API carries UTC timestamps with `Z`. The UTC instant of a slot is the local start converted with the time zone's rules for that date, so the UTC hour of the same local start changes at the daylight-saving switch. The conversion uses the IANA time zone database, not a fixed offset.
- A slot is available when no ACTIVE booking has the same start (the grid is aligned, so an overlapping booking has the same start). The overlap check of 6.2 step 6 still runs in the write transaction, so a slot taken between the calendar call and the booking is refused.
- Slots are not stored. They are computed from configuration (section 8).

### 6.4 Change of a booking (AC-22, AC-23)

- Owner or ADMIN. A CANCELLED booking gets 409 `BOOKING_NOT_CHANGEABLE`.
- The new `startsAt` is checked as in 6.2 steps 5 and 6, ignoring the booking itself. It must be on the grid of 6.3 (a start from 08:00 to 15:00 in `America/Toronto`, otherwise `NOT_A_SLOT`).
- The package snapshot and `numberOfPeople` do not change in revision 1 [ASSUMPTION, OQ-070].

### 6.5 Cancellation (AC-29, AC-30)

- Owner or ADMIN. Sets `status` to CANCELLED in one short write. Calling it again returns 200 with the same booking.
- The booking is kept, with its state (proposal, OQ-086 a), and its slot is free after cancellation (proposal, OQ-086 b).

## 7. Token validation and dependencies

- A request with `Authorization` calls `GET /api/v1/users/me` on user-service with the same header. Rules, timeouts and retry: overview, section 4.
- The admin-created booking (6.2 step 2) calls `GET /api/v1/users/{userId}` with the ADMIN's token, under the same timeouts.
- Anonymous package browsing calls nothing else.
- `catalog-booking-service` calls no other service.
- A user deleted in user-service (ADR-0011) leaves bookings with a stale `user_id`. They stay as history, and an ADMIN can cancel them.

## 8. Configuration

| Variable | Purpose | Default |
|----------|---------|---------|
| `CATALOG_BOOKING_DB_PATH` | SQLite file | `./data/catalog-booking-service.sqlite3` |
| `USER_SERVICE_BASE_URL` | user-service base URL | `http://127.0.0.1:8001` |
| `USER_SERVICE_CONNECT_TIMEOUT_S`, `USER_SERVICE_TIMEOUT_S` | Timeouts | `1`, `3` |
| `SLOT_TIME_ZONE` | Calendar time zone (owner decision, 2026-12-01) | `America/Toronto` |
| `SLOT_OPENING_TIME` | First slot start (owner decision Q10) | `08:00` |
| `SLOT_LAST_START_TIME` | Last slot start (owner decision, 2026-12-01); the last slot runs to one hour later (16:00). Replaces `SLOT_CLOSING_TIME` in revision 1, whose name read as the end of the grid | `15:00` |
| `HOST`, `PORT`, `LOG_LEVEL`, `SQLITE_BUSY_TIMEOUT_MS` | As user-service | `127.0.0.1`, `8003`, `INFO`, `5000` |

The slot length and the grid step are fixed at 60 minutes in code. They are not configurable (Q10).

## 9. Error codes

Common codes (overview section 3.5): `VALIDATION_FAILED`, `AUTHENTICATION_REQUIRED`, `AUTHENTICATION_FAILED`, `ACCESS_DENIED`, `NOT_FOUND`, `METHOD_NOT_ALLOWED`, `UNSUPPORTED_MEDIA_TYPE`, `SERVICE_UNAVAILABLE`, `INTERNAL_ERROR`.

New codes (in the OpenAPI `Error.code` enum): `PACKAGE_NOT_FOUND` (404), `BOOKING_NOT_FOUND` (404), `SLOT_UNAVAILABLE` (409), `BOOKING_NOT_CHANGEABLE` (409), `PACKAGE_NOT_PUBLISHED` (409, added in revision 3). `PACKAGE_NOT_PUBLISHED` is needed because no existing code describes an ADMIN's choice of a DRAFT package (AC-35); `SLOT_UNAVAILABLE` and `BOOKING_NOT_CHANGEABLE` would name the wrong cause.

Detail codes: `REQUIRED`, `INVALID`, `TOO_LONG`, `TOO_SHORT`, `NOT_A_SLOT`, `NOT_CHOOSABLE`, `UNKNOWN_USER`, `NO_UPDATABLE_FIELD`. `NOT_CHOOSABLE` is no longer returned (revision 3). It stays in the enum until the owner decides to remove it.

Status codes used: 200, 201, 400, 401, 403, 404, 409, 415, 503 (overview section 3.4).

## 10. Traceability and open items

| REQ-003 item | Design element |
|--------------|----------------|
| BR-1, BR-2, BR-5, BR-6 package fields and ADMIN-only edits | 3, 4, 5.1, 6.1 |
| BR-3, BR-4, BR-13, BR-14 text rules | 5.1 |
| BR-7, BR-10, BR-18 choose a package creates a booking, repeated choices | 6.2 |
| BR-8, BR-9 visibility, BLOCKED | 2, 7 |
| BR-11 existing bookings unchanged; `packageId` kept on delete (owner decision 2026-12-10) | 3 (snapshot, `package_id` without foreign key), 6.1 |
| AC-35 choice of a draft or unknown package: 404 for a USER, 409 for an ADMIN | 6.2 step 3, 9 |
| Package list: 10 per page, cursor, `{items, nextCursor}` (owner decision 2026-12-10) | 3 (indexes), 4, 4.1 |
| BR-12 value rules, discount, people | 5, 5.2, 6.2 step 4 |
| BR-15, BR-16 slots, ADMIN books for a user | 6.2, 6.3 |
| BR-17 change | 6.4 |
| BR-19 draft and published; transitions (Q11) | 3, 4, 6.1 |
| BR-20 booking without package | 6.2 step 8 |
| BR-21 cancellation by ADMIN and owner | 6.5 |
| Q10 slot grid 08:00 to 15:00, 60 minutes, whole slot per booking | 6.2, 6.3, 8 |
| Q11 drafts hidden from USER and anonymous; PATCH state; bookings only from published packages | 2, 4, 6.1, 6.2 step 3 |
| Q12 maximum 60 minutes; number of people stored in the booking; discount deducted, percentage allowed, result not below zero | 3, 5.1, 5.2, 6.2 step 4 |

| ID | Open item | Design choice | Owner or BA |
|----|-----------|---------------|-------------|
| OQ-090 | Slot end: is 15:00 a bookable start, or the end of the grid (last start 14:00)? | Answered by the owner, 2026-12-01: 15:00 is the last start; the last slot is 15:00 to 16:00 (6.3) | Closed |
| Time zone of the slot grid (no OQ ID) | Which time zone are slot times in? | Answered by the owner, 2026-12-01: `America/Toronto` (6.3, section 8). The label OQ-091 used in revision 1 is the photo size question and is not used here | Closed |
| OQ-089 b and c | Number of people: is it required (b), and must a booking fall in the package range (c)? | Required, stored in the booking [PROPOSAL]; range check not applied | Owner. **Blocks** the booking request schema |
| OQ-086 | Cancellation: kept as CANCELLED (a), slot freed (b), no time limit (c) | Kept, freed, no limit [PROPOSAL] | Owner. Not answered |
| OQ-087 | Tax display and rounding | Not shown, not stored | Owner. Not answered |
| OQ-070 | Booking fields each party may change | `startsAt` only, owner and ADMIN [ASSUMPTION] | Owner. Partly answered (Q12 gives the stored number of people; changeability not answered) |
| OQ-085 | Slot definition | Answered for the grid (Q10), 60 minutes and whole-slot occupancy. The grid end (OQ-090) and the time zone were answered on 2026-12-01 (6.3) | Closed |
| OQ-084 | Draft visibility and publication | Answered by Q11 | Closed |
| OQ-056 | Meaning of a fixed discount | Answered by Q12: amount deducted, result not below zero | Closed (REQ-003 BR-2 and BR-12 to be updated by BA; the round-2 wording "a fixed final amount after the discount" conflicts with Q12) |
| OQ-088 | Combined duration limit | Answered by Q12: maximum 60 minutes, minimum 1 minute | Closed (REQ-003 BR-12 and AC-17 to be updated by BA; AC-17 gives 24 hours as accepted) |
| OQ-060 | Owner of packages and bookings | This service (ADR-0007, accepted) | Closed |
| OQ-126 (REQ-003 QA review C3-1) | AC-35 codes: 404 for a USER, 409 for an ADMIN | Owner decision 2026-12-10 (6.2 step 3, section 9) | Closed by owner (BA to close in REQ-003) |
| OQ-127 (REQ-003 QA review C3-2) | Does a booking keep its `packageId` after the package is deleted? | Owner decision 2026-12-10: yes (3, 6.1) | Closed by owner (BA to close in REQ-003) |
| Package list order (no OQ ID) | Order of the package list | `created_at` descending, then `id` [PROPOSAL, 4.1] | Owner or BA. Not answered |
| Unknown `packageId` in a booking (no OQ ID) | 404 `PACKAGE_NOT_FOUND` for every caller [PROPOSAL, 6.2 step 3] | Owner or BA. Not answered; AC-35 does not cover it |

Other items for the BA (not owner decisions):
- Does REQ-003 need a booking list endpoint? The design has none.
- Must the booked user of an ADMIN-created booking have role USER? The requirement is silent; the design checks existence only.
- Pagination of `GET /packages` (10 per page, cursor; owner decision 2026-12-10) has no REQ-003 business rule. The BA should add one, with the list order (4.1).
- AC-17 and BR-12 still give 24 hours as the maximum (Q12 replaces it with 60 minutes). AC-18 and BR-2 need no change.

## 11. Handoff notes

- Developer, after OQ-089 b and c are answered (section 10): implement the draft OpenAPI file exactly. Money is integer units; never use a float. OQ-090 and the time zone are answered (6.3); they no longer gate the slot code.
- Test cases come from REQ-003 AC IDs (as updated by the BA). The overlap check and the concurrent-booking case (one 201, one 409) need a test each. The slot grid tests follow 6.3: first start 08:00, last start 15:00 (last slot 15:00 to 16:00), 16:00 refused as a start with `NOT_A_SLOT`, times in `America/Toronto`.
- Never log booking contents beyond IDs and status, or any token.

## 12. Document history

| Revision | Date | Change | Basis | Status |
|----------|------|--------|-------|--------|
| 0 | 2026-12-01 | First proposal (status Proposed). | Architect | Proposed |
| 1 | 2026-12-01 | Accepted by owner. Slot grid 08:00 to 15:00 with 60-minute slots (replaces the 09:00 to 18:00 placeholder); maximum duration 60 minutes; number of people stored in the booking; drafts and publication by PATCH; discount deducted; OpenAPI 1.0.0. OQ-090 open | Owner decisions Q10, Q11, Q12 (2026-12-01); ADR-0007 accepted | Accepted |
| 2 | 2026-12-01 | Owner answers of 2026-12-01: OQ-090 (15:00 is the last slot start; the last slot runs 15:00 to 16:00; 16:00 is refused as a start); time zone `America/Toronto`; config name `SLOT_CLOSING_TIME` renamed `SLOT_LAST_START_TIME`. Sections 6.3 (grid, time zone, DST note), 6.4, 8, 10, 11 and this history. Section 6.2 unchanged. OpenAPI 1.0.0: description text only, no schema changed | Owner answers of 2026-12-01 (OQ-090, time zone, config name) | Accepted by owner (2026-12-01) |
| 3 | 2026-12-10 | Owner approval of 2026-12-10: AC-35 codes (6.2 step 3: 404 `PACKAGE_NOT_FOUND` for a USER, 409 `PACKAGE_NOT_PUBLISHED` for an ADMIN; new code in section 9; `NOT_CHOOSABLE` no longer returned). Deleting a package keeps `package_id` on bookings (sections 3, 4, 6.1). Package list paged 10 per page with cursor, order `created_at` descending [PROPOSAL] (sections 3, 4, 4.1, 10). OpenAPI 1.0.1 | Owner approval 2026-12-10 (OQ-126, OQ-127 closed) | Accepted by owner (2026-12-10) |
