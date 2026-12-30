# Test Cases: REQ-003 Offer Packages

- Requirement: docs/requirements/REQ-003-offer-packages.md (status Ready, round 8, last updated 2026-12-01)
- Contract (test oracle for shape, paths and codes): docs/architecture/openapi/catalog-booking-service.yaml (version 1.0.0, accepted 2026-12-01)
- Design: docs/architecture/services/catalog-booking-service.md (revision 2); decision ADR-0007
- Test plan: docs/qa/test-plans/REQ-003-offer-packages.md
- Case ID format: TC-REQ003-NN. This follows the existing REQ-001 convention (TC-REQ001-NN); see TC-REQ002 file header for the reason.
- Status of all cases: Not run. `services/` contains only `user-service`; catalog-booking-service is not implemented, so no case has been executed.
- AC-12 is superseded by AC-16 (REQ-003 text). It has no case.

Conventions used in every case:
- `<CATALOG_BASE_URL>` is the catalog-booking-service URL (contract proposes `http://localhost:8003`). `<USER_BASE_URL>` is the user-service URL (`http://127.0.0.1:8001`). Accounts for user-service are created as in REQ-001 and REQ-002.
- Accounts per run: seeded admin (`<SEED_ADMIN_EMAIL>`, `<SEED_ADMIN_PASSWORD>`); ADMIN B `admin.b.<RUN>@example.com`; USER U `user.u.<RUN>@example.com`; USER V `user.v.<RUN>@example.com`; USER W `user.w.<RUN>@example.com` (set to BLOCKED in the cases that need it). Passwords are placeholders. No real personal data.
- `<DAY>` is a future date in January 2027, so the Toronto calendar is on EST (UTC-5). Grid times in UTC: 08:00 Toronto = 13:00Z, 10:00 = 15:00Z, 15:00 = 20:00Z, 16:00 = 21:00Z. If `<DAY>` moves into daylight time (from 2027-03-14), recompute the UTC values (UTC-4).
- Package fixture `pkg-valid`: name `Yoga session`; description `One line of text`; priceCad `100.00`; durationHours `1`; durationMinutes `0`; no discount; no peopleMin or peopleMax. Created as DRAFT (the default, BR-19). Published with PATCH `state` = `PUBLISHED` (ADMIN).
- Money is sent and read as a decimal string (contract `Money`). The JSON type question is C3-8.
- Length is counted in Unicode characters. `é` is used for a non-ASCII boundary value: 128 `é` is 128 characters (256 bytes); 129 `é` is 129 characters.
- Error body: `{"error": {"code", "message", "details", "requestId"}}`. Detail codes are from the contract `ErrorDetail` enum.
- Status codes are the confirmed set (OQ-037). Codes for Proposed ACs are marked with the AC.
- Route notes (contract): packages `/api/v1/packages` and `/api/v1/packages/{packageId}` (PATCH is used for edit and for state change); availability `/api/v1/availability?date=`; bookings `/api/v1/bookings` and `/api/v1/bookings/{bookingId}`; cancellation `POST /api/v1/bookings/{bookingId}/cancellation`.
- "Pending confirmation" names the conflict or open item (C3-n, see the test plan section 11) or the Proposed AC that the case depends on.
- "No AC" means the expected result comes from the contract or the design, and REQ-003 has no acceptance criterion for it. These are coverage gaps.

---

## Area A: Creating a package, values and limits

## TC-REQ003-01: ADMIN creates a package with valid values and it is stored as a draft

- Linked criteria: REQ-003 / AC-1 (also BR-1, BR-2, BR-5, BR-19)
- Type: Functional
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: Service running on a temporary database. ADMIN token.
- Test data: `pkg-valid` with `peopleMin` 2 and `peopleMax` 4 and discount `{type: PERCENT, value: "10"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/packages` with the ADMIN token and `pkg-valid` (JSON). | HTTP 201. Body: `id`, `name` = `Yoga session`, `description`, `priceCad` = `100.00`, `discount` = PERCENT `10`, `durationHours` = 1, `durationMinutes` = 0, `peopleMin` = 2, `peopleMax` = 4, `state` = `DRAFT`, `createdAt` and `updatedAt` in UTC with `Z`. |
| 2 | GET `/api/v1/packages/{id}` with the ADMIN token. | HTTP 200. Same values. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-02: A name of exactly 128 characters is accepted

- Linked criteria: REQ-003 / AC-2 (boundary; also BR-3)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN token.
- Test data: name = 128 `é` characters (256 bytes); other fields as `pkg-valid`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/packages` with that name. | HTTP 201. Stored `name` has 128 characters. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-03: A name of 129 characters is refused with 400

- Linked criteria: REQ-003 / AC-2 (boundary; also BR-3, counted in Unicode characters)
- Type: Boundary
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN token. Record the package count N from GET `/api/v1/packages` (ADMIN token).
- Test data: name = 129 `é` characters (258 bytes), so a byte count would be wrong.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/packages` with that name. | HTTP 400, error code `VALIDATION_FAILED`, detail code `TOO_LONG` on `name`. |
| 2 | GET `/api/v1/packages` with the ADMIN token. | Count is still N. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-04: A description of exactly 500 characters is accepted

- Linked criteria: REQ-003 / AC-3 (boundary; also BR-4)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN token.
- Test data: description = 500 `é` characters; other fields as `pkg-valid`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/packages` with that description. | HTTP 201. Stored description has 500 characters. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-05: A description of 501 characters is refused with 400

- Linked criteria: REQ-003 / AC-3 (boundary; also BR-4)
- Type: Boundary
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN token. Record the package count N.
- Test data: description = 501 `é` characters.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/packages` with that description. | HTTP 400, detail code `TOO_LONG` on `description`. |
| 2 | GET `/api/v1/packages` with the ADMIN token. | Count is still N. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-06: A missing required field is refused with 400, one field at a time

- Linked criteria: REQ-003 / AC-4 (also BR-5)
- Type: Negative
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN token. Record the package count N.
- Test data: `pkg-valid` with one field removed per row: (a) `name`; (b) `description`; (c) `priceCad`; (d) both `durationHours` and `durationMinutes` (duration missing); (e) only `durationMinutes`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | For each row (a) to (e), POST without that field. | HTTP 400, error code `VALIDATION_FAILED`, detail code `REQUIRED` on the missing field. |
| 2 | GET `/api/v1/packages` with the ADMIN token after all rows. | Count is still N. No partial package is stored. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-07: A USER token cannot create a package

- Linked criteria: REQ-003 / AC-5 (also BR-6)
- Type: Permission
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: U has a valid USER token. Record the package count N.
- Test data: `pkg-valid`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/packages` with U's token. | HTTP 403, error code `ACCESS_DENIED`. |
| 2 | GET `/api/v1/packages` with the ADMIN token. | Count is still N. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-08: An anonymous caller cannot create a package

- Linked criteria: REQ-003 / AC-5 (the anonymous case is DERIVED from BR-6 and REQ-001 BR-40; no AC names it; coverage gap)
- Type: Permission
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: Record the package count N.
- Test data: `pkg-valid`, no token.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/packages` with no token. | HTTP 401, error code `AUTHENTICATION_REQUIRED`. |
| 2 | GET `/api/v1/packages` with the ADMIN token. | Count is still N. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-09: An ACTIVE USER sees only published packages, with the required fields

- Linked criteria: REQ-003 / AC-6 (also BR-8, BR-19)
- Type: Functional
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: Package PUB is PUBLISHED. Package DRF is DRAFT. PUB has discount and people range entered; DRF is any draft.
- Test data: names `Published Pkg` and `Draft Pkg`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | GET `/api/v1/packages` with U's token. | HTTP 200. `items` contains PUB and does not contain DRF. |
| 2 | Check the PUB item. | Shows `name`, `description`, `priceCad`, `durationHours`, `durationMinutes`, and also `discount`, `peopleMin` and `peopleMax` because they were entered. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-10: The ADMIN sees published and draft packages in the list

- Linked criteria: REQ-003 / AC-6 (also BR-8, BR-19)
- Type: Functional
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: As TC-REQ003-09.
- Test data: as TC-REQ003-09.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | GET `/api/v1/packages` with the ADMIN token. | HTTP 200. `items` contains PUB (state `PUBLISHED`) and DRF (state `DRAFT`). |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-11: An anonymous caller sees published packages only

- Linked criteria: REQ-003 / AC-16 (also BR-8, AC-6 for the fields)
- Type: Permission
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: As TC-REQ003-09.
- Test data: no token.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | GET `/api/v1/packages` with no token. | HTTP 200. `items` contains PUB with the fields listed in AC-6. `items` does not contain DRF. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-12: A BLOCKED USER cannot list packages

- Linked criteria: REQ-003 / AC-31 (also BR-8; REQ-001 BR-25, BR-35)
- Type: Permission
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: W is an ACTIVE USER with a valid token. Then W is set to BLOCKED by an ADMIN. W's token is the one from before the block.
- Test data: none.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | GET `/api/v1/packages` with W's token from before the block. | HTTP 401, error code `AUTHENTICATION_FAILED` or `AUTHENTICATION_REQUIRED`. No `items`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-13: A draft package is hidden from a USER and from an anonymous caller by ID

- Linked criteria: REQ-003 / AC-6 and AC-16 (also BR-8; the 404 for a draft is from the contract, no AC names the code; coverage gap for the code)
- Type: Permission
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: Draft package DRF exists.
- Test data: DRF's ID.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | GET `/api/v1/packages/{DRF}` with U's token. | HTTP 404, error code `PACKAGE_NOT_FOUND`. |
| 2 | GET `/api/v1/packages/{DRF}` with no token. | HTTP 404, error code `PACKAGE_NOT_FOUND`. |
| 3 | GET `/api/v1/packages/{DRF}` with the ADMIN token. | HTTP 200. `state` = `DRAFT`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-14: A name with leading and trailing spaces is stored trimmed

- Linked criteria: REQ-003 / AC-13 (also BR-3)
- Type: Functional
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN token.
- Test data: name = ` Yoga session ` (one leading and one trailing space).

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/packages` with that name. | HTTP 201. `name` = `Yoga session`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-15: A name that is only spaces is refused with 400

- Linked criteria: REQ-003 / AC-33 (Proposed; also BR-3 and BR-5)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: C3-7 (AC-33 is Proposed, not yet approved by the owner)
- Preconditions: ADMIN token. Record the package count N.
- Test data: name = `"   "` (three spaces).

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/packages` with that name. | HTTP 400, error code `VALIDATION_FAILED`, detail code `REQUIRED` (or `INVALID`) on `name`. |
| 2 | GET `/api/v1/packages` with the ADMIN token. | Count is still N. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-16: A description with a line break is refused with 400

- Linked criteria: REQ-003 / AC-32 (Proposed; also BR-13)
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: C3-7 (AC-32 is Proposed)
- Preconditions: ADMIN token. Record the package count N.
- Test data: description = `"Line one\nLine two"`; a second value with `\r\n`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST with the `\n` description. | HTTP 400, detail code `INVALID` on `description`. |
| 2 | POST with the `\r\n` description. | HTTP 400, detail code `INVALID` on `description`. |
| 3 | GET `/api/v1/packages` with the ADMIN token. | Count is still N. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-17: A package with no people range and no discount is created

- Linked criteria: REQ-003 / AC-14 (also BR-5)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN token.
- Test data: `pkg-valid` without `discount`, `peopleMin` and `peopleMax`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/packages`. | HTTP 201. `discount`, `peopleMin` and `peopleMax` are absent or null. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-18: A percentage discount of 0 and of 100 is accepted

- Linked criteria: REQ-003 / AC-15 (boundary; also BR-12; approved in round 6)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN token.
- Test data: `pkg-valid` with discount `{type: PERCENT, value: "0"}`, then with `"100"`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST with PERCENT 0. | HTTP 201. |
| 2 | POST with PERCENT 100. | HTTP 201. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-19: A percentage discount of 101 or -1 is refused with 400

- Linked criteria: REQ-003 / AC-15 (boundary; also BR-12)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN token. Record the package count N.
- Test data: discount `{type: PERCENT, value: "101"}` and `{type: PERCENT, value: "-1"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST with PERCENT 101. | HTTP 400, detail code `INVALID` on `discount`. |
| 2 | POST with PERCENT -1. | HTTP 400, detail code `INVALID` on `discount`. |
| 3 | GET `/api/v1/packages` with the ADMIN token. | Count is still N. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-20: A fixed discount greater than the price is refused with 400

- Linked criteria: REQ-003 / AC-10 (also BR-12)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN token. Price `100.00`. Record the package count N.
- Test data: discount `{type: FIXED, value: "100.01"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `pkg-valid` with that discount. | HTTP 400, detail code `INVALID` on `discount`. |
| 2 | GET `/api/v1/packages` with the ADMIN token. | Count is still N. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-21: A fixed discount equal to the price is accepted, and the price after it is never below zero

- Linked criteria: REQ-003 / AC-10 (boundary; also BR-12, approved in round 6)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: none (the response has no price-after-discount field; the check is acceptance and the stored discount value)
- Preconditions: ADMIN token. Price `100.00`.
- Test data: discount `{type: FIXED, value: "100.00"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `pkg-valid` with that discount. | HTTP 201. `discount` = FIXED `100.00`. No negative price is stored or shown. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-22: A duration of 1 hour 0 minutes and of 0 hours 1 minute is accepted

- Linked criteria: REQ-003 / AC-17 (boundary; also BR-12, approved in round 6 for the 60-minute maximum)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN token.
- Test data: `pkg-valid` with (durationHours 1, durationMinutes 0); then (0, 1).

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST with 1 hour 0 minutes. | HTTP 201. |
| 2 | POST with 0 hours 1 minute. | HTTP 201. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-23: A duration of 1 hour 1 minute, 24 hours, or 0 hours 0 minutes is refused with 400

- Linked criteria: REQ-003 / AC-17 (boundary; also BR-12)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN token. Record the package count N.
- Test data: (1, 1); (24, 0); (0, 0).

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST with each duration pair. | HTTP 400 for each. Detail code `INVALID` on `durationHours` or `durationMinutes`. |
| 2 | GET `/api/v1/packages` with the ADMIN token. | Count is still N. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-24: A price of 10.1234 and a price of 0 are accepted

- Linked criteria: REQ-003 / AC-19 (boundary; also BR-12)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN token.
- Test data: priceCad `"10.1234"`; then `"0"`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST with priceCad `10.1234`. | HTTP 201. `priceCad` = `10.1234`. |
| 2 | POST with priceCad `0`. | HTTP 201. `priceCad` = `0`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-25: A price with five decimal places, or a negative price, is refused with 400

- Linked criteria: REQ-003 / AC-19 (boundary; also BR-12, negative price refused)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN token. Record the package count N.
- Test data: priceCad `"10.12345"` and `"-0.01"`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST with priceCad `10.12345`. | HTTP 400, detail code `INVALID` on `priceCad`. |
| 2 | POST with priceCad `-0.01`. | HTTP 400, detail code `INVALID` on `priceCad`. |
| 3 | GET `/api/v1/packages` with the ADMIN token. | Count is still N. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-26: A number of people that is not a whole number is refused with 400

- Linked criteria: REQ-003 / AC-18 (also BR-12)
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN token. Record the package count N.
- Test data: `pkg-valid` with peopleMin `2.5` and peopleMax `4`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST with peopleMin `2.5`. | HTTP 400, detail code `INVALID` on `peopleMin`. |
| 2 | GET `/api/v1/packages` with the ADMIN token. | Count is still N. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-27: A price sent as a JSON number instead of a decimal string

- Linked criteria: REQ-003 / AC-19 (the JSON type of money is not stated in REQ-003; the contract uses a decimal string, see C3-8)
- Type: Negative
- Priority: P2
- Automation: Later
- Pending confirmation: C3-8 (JSON representation of money)
- Preconditions: ADMIN token.
- Test data: priceCad as the JSON number `10.5`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST with priceCad as a JSON number. | HTTP 400, detail code `INVALID` on `priceCad` (per the contract). Expected result to be confirmed by the owner or architect before the run. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-28: The package response shows the price without tax, and no tax amount

- Linked criteria: REQ-003 / AC-19 (the price is shown without tax, BR-12; the tax display is open, OQ-087)
- Type: Functional
- Priority: P2
- Automation: Yes
- Pending confirmation: C3-9 (OQ-087: how the tax amount is shown and rounded; the test checks only that no tax field is in the response)
- Preconditions: ADMIN token.
- Test data: `pkg-valid` with priceCad `100.00`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `pkg-valid`, then GET it. | `priceCad` = `100.00`. The response has no tax field and no amount that includes 13% tax. |

Actual result (filled during execution): Not run
Status: Not run

---

## Area B: Editing and deleting packages

## TC-REQ003-29: An ADMIN edits a published package, and the existing booking does not change

- Linked criteria: REQ-003 / AC-11 (also BR-11)
- Type: Functional
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: Package PUB is PUBLISHED. U has an ACTIVE booking B made from PUB (its `package` snapshot holds name `Yoga session` and priceCad `100.00`).
- Test data: PATCH with `name` = `Yoga Renamed` and priceCad `120.00`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH `/api/v1/packages/{PUB}` with the ADMIN token and the new values. | HTTP 200. The package shows the new values. |
| 2 | GET `/api/v1/bookings/{B}` with U's token. | HTTP 200. `status` = `ACTIVE`. The `package` snapshot still shows `Yoga session` and `100.00`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-30: An ADMIN deletes a published package with an existing booking

- Linked criteria: REQ-003 / AC-11 (also BR-11)
- Type: Functional
- Priority: P1
- Automation: Later
- Pending confirmation: C3-2 (AC-11 says the booking is unchanged; the contract says the booking keeps its snapshot and loses the package link, so `packageId` becomes null)
- Preconditions: As TC-REQ003-29, with a fresh package PUB2 and booking B2.
- Test data: none.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | DELETE `/api/v1/packages/{PUB2}` with the ADMIN token. | HTTP 200. `deleted` = true. |
| 2 | GET `/api/v1/bookings/{B2}` with U's token. | HTTP 200. `status` = `ACTIVE`. Expected `packageId` and `package` per C3-2 once decided. The slot stays occupied. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-31: A USER token cannot edit or delete a package, and nothing changes

- Linked criteria: REQ-003 / AC-25 (also BR-6)
- Type: Permission
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: Package PUB is PUBLISHED. U has a valid USER token.
- Test data: PATCH with `name` = `Hijack`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH `/api/v1/packages/{PUB}` with U's token. | HTTP 403, error code `ACCESS_DENIED`. |
| 2 | DELETE `/api/v1/packages/{PUB}` with U's token. | HTTP 403. |
| 3 | GET `/api/v1/packages/{PUB}` with the ADMIN token. | HTTP 200. `name` is unchanged, and the package still exists. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-32: An anonymous caller cannot edit or delete a package

- Linked criteria: REQ-003 / AC-25 (the anonymous case is DERIVED from BR-6 and REQ-001 BR-40; coverage gap)
- Type: Permission
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: Package PUB exists.
- Test data: PATCH `name` = `Anon`; no token.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH `/api/v1/packages/{PUB}` with no token. | HTTP 401, error code `AUTHENTICATION_REQUIRED`. |
| 2 | DELETE `/api/v1/packages/{PUB}` with no token. | HTTP 401. |
| 3 | GET `/api/v1/packages/{PUB}` with the ADMIN token. | `name` is unchanged. The package exists. |

Actual result (filled during execution): Not run
Status: Not run

---

## Area C: Publishing, drafts and unpublishing

## TC-REQ003-33: An ADMIN publishes a draft, and it becomes visible and choosable

- Linked criteria: REQ-003 / AC-34 (also BR-19, BR-8, AC-6, AC-16, AC-7)
- Type: State transition
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: Package DRF is DRAFT. U is an ACTIVE USER.
- Test data: PATCH body `{"state": "PUBLISHED"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH `/api/v1/packages/{DRF}` with the ADMIN token and `{"state": "PUBLISHED"}`. | HTTP 200. `state` = `PUBLISHED`. |
| 2 | GET `/api/v1/packages` with U's token, and with no token. | DRF is in `items` for both callers. |
| 3 | POST `/api/v1/bookings` with U's token, `packageId` = DRF, an available slot and `numberOfPeople` = 2. | HTTP 201. A booking is created with `packageId` = DRF. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-34: An ADMIN unpublishes a package, and it is hidden and cannot be chosen

- Linked criteria: REQ-003 / AC-34 (also BR-19, BR-8, BR-26); AC-35 for the refusal (Proposed)
- Type: State transition
- Priority: P0
- Automation: Yes
- Pending confirmation: C3-1 (the refusal code for a choice of a draft package: AC-35 says 404 for USER and 409 for ADMIN; the contract says 400 NOT_CHOOSABLE)
- Preconditions: Package PUB is PUBLISHED. U is an ACTIVE USER.
- Test data: PATCH body `{"state": "DRAFT"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH `/api/v1/packages/{PUB}` with the ADMIN token and `{"state": "DRAFT"}`. | HTTP 200. `state` = `DRAFT`. |
| 2 | GET `/api/v1/packages` with U's token, and with no token. | PUB is not in `items` for either caller. |
| 3 | POST `/api/v1/bookings` with U's token, `packageId` = PUB and an available slot. | The request is refused. No booking is created. Refusal code per C3-1. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-35: A USER cannot publish or unpublish a package

- Linked criteria: REQ-003 / AC-44 (Proposed; DERIVED from BR-19 and BR-6)
- Type: Permission
- Priority: P1
- Automation: Yes
- Pending confirmation: C3-7 (AC-44 is Proposed; the owner has not stated HTTP 403)
- Preconditions: Package DRF is DRAFT and PUB is PUBLISHED. U has a valid USER token.
- Test data: PATCH `{"state": "PUBLISHED"}` on DRF; PATCH `{"state": "DRAFT"}` on PUB.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH `/api/v1/packages/{DRF}` with U's token and `{"state": "PUBLISHED"}`. | HTTP 403, error code `ACCESS_DENIED`. |
| 2 | PATCH `/api/v1/packages/{PUB}` with U's token and `{"state": "DRAFT"}`. | HTTP 403. |
| 3 | GET `/api/v1/packages/{DRF}` and `/{PUB}` with the ADMIN token. | DRF is still `DRAFT`. PUB is still `PUBLISHED`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-36: Unpublishing a package keeps its existing bookings ACTIVE, and their slots stay occupied

- Linked criteria: REQ-003 / AC-45 (also BR-26, round 6, OQ-093); the 409 for the occupied slot is AC-27 (Proposed)
- Type: State transition
- Priority: P1
- Automation: Yes
- Pending confirmation: C3-7 (the 409 for the occupied slot, AC-27 Proposed)
- Preconditions: PUB is PUBLISHED with an ACTIVE booking B for U at 10:00 Toronto on `<DAY>`.
- Test data: PATCH `{"state": "DRAFT"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH `/api/v1/packages/{PUB}` with the ADMIN token and `{"state": "DRAFT"}`. | HTTP 200. |
| 2 | GET `/api/v1/bookings/{B}` with U's token. | `status` = `ACTIVE`. |
| 3 | GET `/api/v1/availability?date=<DAY>` with U's token. | The 10:00 slot is not listed as available. |
| 4 | POST `/api/v1/bookings` with V's token, a 10:00 slot and no package. | Refused with HTTP 409, `SLOT_UNAVAILABLE`. No booking. |

Actual result (filled during execution): Not run
Status: Not run

---

## Area D: Slots and the availability grid

## TC-REQ003-37: The availability list shows the 8 grid slots from 08:00 to 15:00 Toronto time

- Linked criteria: REQ-003 / AC-42 (also BR-15, BR-22, OQ-090 answered; the time zone is in BR-22)
- Type: Functional
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: U has a valid token. No booking on `<DAY>`.
- Test data: `date=<DAY>`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | GET `/api/v1/availability?date=<DAY>` with U's token. | HTTP 200. `timeZone` = `America/Toronto`. `slots` has 8 items with starts 08:00, 09:00, ..., 15:00 Toronto time (UTC: 13:00Z to 20:00Z in January). Each slot `endsAt` is one hour after `startsAt`. |
| 2 | Check that no slot starts at 16:00 or 07:00. | Neither time is in `slots`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-38: A booking stores the chosen day and slot, and lasts one hour

- Linked criteria: REQ-003 / AC-21 (also AC-7, BR-15, BR-22, BR-23)
- Type: Functional
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: U has a valid token. Package PUB is PUBLISHED. Slot 10:00 Toronto on `<DAY>` is free.
- Test data: `startsAt` = the UTC value of 10:00 Toronto (15:00Z); `numberOfPeople` = 2; `packageId` = PUB.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/bookings` with U's token and the body. | HTTP 201. `userId` = U, `packageId` = PUB, `startsAt` = `<DAY>T15:00:00Z`, `endsAt` = `<DAY>T16:00:00Z`, `numberOfPeople` = 2, `status` = `ACTIVE`. |
| 2 | GET `/api/v1/availability?date=<DAY>` with U's token. | The 10:00 Toronto slot is no longer listed. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-39: A start time that is not on the hourly grid is refused with NOT_A_SLOT

- Linked criteria: REQ-003 / AC-36 (Proposed; also BR-22)
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: C3-7 (AC-36 is Proposed)
- Preconditions: U has a valid token. The catalog contract has no bookings list, so "no booking" is checked through availability: record GET `/api/v1/availability?date=<DAY>` before the request.
- Test data: `startsAt` for 08:30 Toronto (13:30Z) on `<DAY>`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/bookings` with that start. | HTTP 400, error code `VALIDATION_FAILED`, detail code `NOT_A_SLOT` on `startsAt`. |
| 2 | GET `/api/v1/availability?date=<DAY>` with U's token. | The list is the same as before step 1. No booking was created. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-40: The starts at 16:00 and at 07:00 are not slots and are refused with NOT_A_SLOT

- Linked criteria: REQ-003 / AC-42 (the 16:00 case, Proposed with AC-36; the 07:00 case is DERIVED from BR-22)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: C3-7 (the 16:00 case of AC-42 is Proposed)
- Preconditions: U has a valid token.
- Test data: `startsAt` for 16:00 Toronto (21:00Z) and for 07:00 Toronto (12:00Z) on `<DAY>`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST with the 16:00 start. | HTTP 400, detail code `NOT_A_SLOT` on `startsAt`. No booking. |
| 2 | POST with the 07:00 start. | HTTP 400, detail code `NOT_A_SLOT`. No booking. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-41: The last slot, 15:00 to 16:00, is accepted

- Linked criteria: REQ-003 / AC-42 (the 15:00 case; STATED round 5, OQ-090; also BR-22)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: U has a valid token. Slot 15:00 Toronto on `<DAY>` is free.
- Test data: `startsAt` = `<DAY>T20:00:00Z`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/bookings` with that start, `numberOfPeople` = 2 and `packageId` = PUB. | HTTP 201. `startsAt` = `<DAY>T20:00:00Z`, `endsAt` = `<DAY>T21:00:00Z`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-42: A USER cannot book a slot that an ACTIVE booking already occupies

- Linked criteria: REQ-003 / AC-27 (Proposed; also BR-15, BR-23)
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: C3-7 (AC-27 Proposed: HTTP 409 is not approved by the owner)
- Preconditions: Booking B1 is ACTIVE for U at 11:00 Toronto on `<DAY>`. V has a valid token.
- Test data: POST for 11:00 Toronto from V.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/bookings` with V's token and the 11:00 start. | HTTP 409, error code `SLOT_UNAVAILABLE`. No booking is created. |
| 2 | GET `/api/v1/bookings/{B1}` with U's token. | `status` = `ACTIVE`. Unchanged. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-43: An ADMIN cannot book an occupied slot for a user either

- Linked criteria: REQ-003 / AC-27 (Proposed; also AC-20)
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: C3-7 (AC-27 Proposed)
- Preconditions: As TC-REQ003-42 (B1 for U at 11:00 Toronto, ACTIVE).
- Test data: ADMIN creates for V at 11:00 Toronto.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/bookings` with the ADMIN token, `userId` = V and the 11:00 start. | HTTP 409, `SLOT_UNAVAILABLE`. No booking is created. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-44: A booking from a 1-minute package occupies the whole slot, so a 60-minute booking for the same slot is refused

- Linked criteria: REQ-003 / AC-37 (Proposed refusal code, as AC-27; also BR-23, approved in round 4)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: C3-7 (the refusal code is the one proposed in AC-27)
- Preconditions: Package PMIN (durationHours 0, durationMinutes 1) and package P60 (1 hour 0 minutes) are PUBLISHED. U has booking B1 from PMIN at 08:00 on `<DAY>`.
- Test data: V books from P60 at 08:00; then V books from P60 at 09:00.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/bookings` with V's token, `packageId` = P60 and the 08:00 start. | HTTP 409, `SLOT_UNAVAILABLE`. No booking. |
| 2 | POST with V's token, `packageId` = P60 and the 09:00 start. | HTTP 201. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-45: After a cancellation the slot is free, and a new booking can take it

- Linked criteria: REQ-003 / AC-38 (also BR-24, OQ-086 round 4)
- Type: State transition
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: Booking B1 is ACTIVE for U at 08:00 on `<DAY>`.
- Test data: none.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/bookings/{B1}/cancellation` with U's token. | HTTP 200. `status` = `CANCELLED`. |
| 2 | POST `/api/v1/bookings` with V's token and the 08:00 start. | HTTP 201. A new booking is created. |
| 3 | GET `/api/v1/bookings/{B1}` with U's token. | `status` = `CANCELLED`. B1 is kept. |

Actual result (filled during execution): Not run
Status: Not run

---

## Area E: Cancellation

## TC-REQ003-46: The ADMIN cancels a booking, which is kept as CANCELLED and frees its slot

- Linked criteria: REQ-003 / AC-29 (also BR-21, BR-24)
- Type: State transition
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: Booking B of U is ACTIVE at 12:00 on `<DAY>`.
- Test data: none.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/bookings/{B}/cancellation` with the ADMIN token. | HTTP 200. `status` = `CANCELLED`. |
| 2 | GET `/api/v1/bookings/{B}` with U's token. | HTTP 200. `status` = `CANCELLED`. The booking is kept. |
| 3 | GET `/api/v1/availability?date=<DAY>` with U's token. | The 12:00 slot is listed as available. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-47: The booking's user cancels their own booking

- Linked criteria: REQ-003 / AC-29 (also BR-21)
- Type: State transition
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: Booking B of U is ACTIVE.
- Test data: none.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/bookings/{B}/cancellation` with U's token. | HTTP 200. `status` = `CANCELLED`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-48: Another USER cannot cancel a booking, and it stays ACTIVE

- Linked criteria: REQ-003 / AC-30 (Proposed; DERIVED from BR-21)
- Type: Permission
- Priority: P1
- Automation: Yes
- Pending confirmation: C3-7 (AC-30 is Proposed; HTTP 403 not yet approved)
- Preconditions: Booking B of U is ACTIVE. V has a valid USER token.
- Test data: none.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/bookings/{B}/cancellation` with V's token. | HTTP 403, error code `ACCESS_DENIED`. |
| 2 | GET `/api/v1/bookings/{B}` with U's token. | `status` = `ACTIVE`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-49: A cancellation is allowed at any time, including shortly before the slot starts

- Linked criteria: REQ-003 / AC-43 (approved in round 6; also BR-24)
- Type: Boundary
- Priority: P2
- Automation: Later
- Pending confirmation: none
- Preconditions: A booking B of U is ACTIVE for a slot that starts in less than one hour from the test time. This needs a clock control or a slot close to the current time; the harness decides how to set it up.
- Test data: none.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/bookings/{B}/cancellation` with U's token. | HTTP 200. `status` = `CANCELLED`. The slot is free. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-50: A second cancellation of the same booking returns the same result

- Linked criteria: REQ-003 / AC-29 (contract idempotency, no AC; coverage gap)
- Type: Boundary
- Priority: P2
- Automation: Yes
- Pending confirmation: none
- Preconditions: Booking B is already CANCELLED.
- Test data: none.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/bookings/{B}/cancellation` with the same user's token. | HTTP 200. `status` = `CANCELLED`. The booking is unchanged. |

Actual result (filled during execution): Not run
Status: Not run

---

## Area F: Creating bookings

## TC-REQ003-51: A USER chooses a published package and a free slot, and a booking is created

- Linked criteria: REQ-003 / AC-7 (also BR-7, BR-10, BR-18)
- Type: Functional
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: PUB is PUBLISHED. U is ACTIVE. Slot 13:00 Toronto on `<DAY>` is free.
- Test data: `packageId` = PUB, `startsAt` = `<DAY>T18:00:00Z` (13:00 Toronto), `numberOfPeople` = 3.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/bookings` with U's token. | HTTP 201. `userId` = U, `packageId` = PUB, `package` snapshot present, `numberOfPeople` = 3, `status` = `ACTIVE`, `createdAt` in UTC with `Z`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-52: A BLOCKED USER cannot choose a package, and no booking is created

- Linked criteria: REQ-003 / AC-8 (also BR-9; REQ-001 BR-25, BR-35)
- Type: Permission
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: W is BLOCKED (its token was valid before the block). PUB is PUBLISHED. Slot 10:00 Toronto on `<DAY>` is free (checked with GET `/api/v1/availability`).
- Test data: `packageId` = PUB, free slot on `<DAY>`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/bookings` with W's old token. | HTTP 401, error code `AUTHENTICATION_FAILED` or `AUTHENTICATION_REQUIRED`. No booking. |
| 2 | GET `/api/v1/availability?date=<DAY>` with the ADMIN token. | The 10:00 slot is still listed as available. No booking was created. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-53: The same package can be chosen twice, and the bookings are separate

- Linked criteria: REQ-003 / AC-9 (also BR-18)
- Type: Functional
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: U has booking B1 from PUB at 09:00 on `<DAY>`. Slot 14:00 Toronto is free.
- Test data: POST from U for PUB at 14:00.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/bookings` with U's token, `packageId` = PUB and the 14:00 start. | HTTP 201. A new booking B2 is created. B2 differs from B1. |
| 2 | GET `/api/v1/bookings/{B1}` with U's token. | Unchanged (same start, status and package). |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-54: The ADMIN creates a booking for a predefined user from a package and a slot

- Linked criteria: REQ-003 / AC-20 (also BR-16, BR-10)
- Type: Functional
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: U is ACTIVE. PUB is PUBLISHED. Slot 10:00 Toronto on `<DAY>` is free for U.
- Test data: `userId` = U, `packageId` = PUB, `startsAt` = `<DAY>T15:00:00Z`, `numberOfPeople` = 2.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/bookings` with the ADMIN token and the body. | HTTP 201. `userId` = U. `packageId` = PUB. `startsAt` = `<DAY>T15:00:00Z`. `status` = `ACTIVE`. |
| 2 | GET `/api/v1/bookings/{id}` with U's token. | HTTP 200. The booking is visible to its user. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-55: The ADMIN creates a booking for an unknown user ID and is refused

- Linked criteria: REQ-003 / AC-20 (the refusal code is from the contract; the requirement says "existing user" but states no code; C3-10)
- Type: Negative
- Priority: P2
- Automation: Yes
- Pending confirmation: C3-10 (UNKNOWN_USER is a contract code, not stated in REQ-003)
- Preconditions: Slot 10:00 Toronto on `<DAY>` is free (checked with GET `/api/v1/availability`).
- Test data: `userId` = `00000000-0000-4000-8000-0000000000ef` (well-formed, unused).

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/bookings` with the ADMIN token and that `userId`. | HTTP 400, detail code `UNKNOWN_USER` on `userId`. No booking. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-56: A USER who sends another user's ID as userId is refused with 403

- Linked criteria: REQ-003 / AC-20 (only an ADMIN books for a predefined user, BR-16; the 403 is from the contract; C3-11)
- Type: Permission
- Priority: P1
- Automation: Yes
- Pending confirmation: C3-11 (contract only; REQ-003 names the ADMIN as the booker for a predefined user and states no code for the USER case)
- Preconditions: U and V are ACTIVE. Slot 14:00 Toronto on `<DAY>` is free (checked with GET `/api/v1/availability`).
- Test data: POST from U with `userId` = V and a free slot.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/bookings` with U's token and `userId` = V. | HTTP 403, error code `ACCESS_DENIED`. No booking for V. |
| 2 | GET `/api/v1/availability?date=<DAY>` with U's token. | The 14:00 slot is still listed as available. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-57: The ADMIN chooses a package and a slot for itself

- Linked criteria: REQ-003 / AC-24 (also BR-7)
- Type: Functional
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: PUB is PUBLISHED. Slot 11:00 Toronto on `<DAY>` is free.
- Test data: `packageId` = PUB, `startsAt` = `<DAY>T16:00:00Z`, `numberOfPeople` = 1.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/bookings` with the ADMIN token. | HTTP 201. `userId` = the ADMIN's ID. `packageId` = PUB. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-58: A booking can be made without a package

- Linked criteria: REQ-003 / AC-28 (also BR-20)
- Type: Functional
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: U is ACTIVE. Slot 13:00 Toronto on `<DAY>` is free.
- Test data: no `packageId`; `startsAt` = `<DAY>T18:00:00Z`; `numberOfPeople` = 2.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/bookings` with U's token. | HTTP 201. `packageId` is null and `package` is null. `status` = `ACTIVE`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-59: An anonymous caller cannot choose a package

- Linked criteria: REQ-003 / AC-26 (DERIVED from BR-7 and REQ-001 BR-40)
- Type: Permission
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: Slot 09:00 Toronto on `<DAY>` is free (checked with GET `/api/v1/availability`). PUB is PUBLISHED.
- Test data: `packageId` = PUB and a free slot; no token.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/bookings` with no token. | HTTP 401, error code `AUTHENTICATION_REQUIRED`. No booking is created. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-60: A numberOfPeople value is stored in the booking

- Linked criteria: REQ-003 / AC-39 (also BR-25, approved in round 6)
- Type: Functional
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: PUB has peopleMin 2 and peopleMax 4. U is ACTIVE. Slot free.
- Test data: `numberOfPeople` = 4.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/bookings` with `numberOfPeople` = 4 and `packageId` = PUB. | HTTP 201. `numberOfPeople` = 4. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-61: A booking without a number of people is refused with 400

- Linked criteria: REQ-003 / AC-40 (also BR-25, approved in round 6)
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: U and an ADMIN have valid tokens. Slot 10:00 Toronto on `<DAY>` is free (checked with GET `/api/v1/availability`).
- Test data: body without `numberOfPeople`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/bookings` with U's token and no `numberOfPeople`. | HTTP 400, error code `VALIDATION_FAILED`, detail code `REQUIRED` on `numberOfPeople`. |
| 2 | POST `/api/v1/bookings` with the ADMIN token and no `numberOfPeople`. | HTTP 400. Same detail code. |
| 3 | GET `/api/v1/availability?date=<DAY>` with U's token. | The 10:00 slot is still listed as available. No booking was created. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-62: A number of people above the package range is accepted

- Linked criteria: REQ-003 / AC-41 (also BR-25, approved in round 6; the range 2 to 4 is an example only)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: PUB has peopleMin 2 and peopleMax 4. U is ACTIVE. Free slot.
- Test data: `numberOfPeople` = 6.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/bookings` with U's token, `packageId` = PUB and `numberOfPeople` = 6. | HTTP 201. `numberOfPeople` = 6. No range check. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-63: A number of people of zero or below is refused, or accepted, as the owner decides

- Linked criteria: REQ-003 / AC-40 (the requirement is silent on 0 and negative values; the contract's minimum is 1; coverage gap, see C3-4)
- Type: Boundary
- Priority: P2
- Automation: Later
- Pending confirmation: C3-4 (the owner has not stated a minimum for `numberOfPeople`)
- Preconditions: U is ACTIVE. Free slot.
- Test data: `numberOfPeople` = 0 and = -1.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST with `numberOfPeople` = 0. | Expected result to be set by the owner (C3-4). Contract: HTTP 400, detail `INVALID`. |
| 2 | POST with `numberOfPeople` = -1. | Expected result to be set by the owner (C3-4). Contract: HTTP 400, detail `INVALID`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-64: A booking's date and time can be changed by the ADMIN or by its user

- Linked criteria: REQ-003 / AC-22 (also BR-17)
- Type: Functional
- Priority: P1
- Automation: Yes
- Pending confirmation: C3-6 (OQ-070: which fields each party can change; the contract allows `startsAt` only)
- Preconditions: Booking B of U is ACTIVE at 10:00 on `<DAY>`. Slot 14:00 Toronto is free.
- Test data: PATCH `startsAt` = `<DAY>T19:00:00Z` (14:00 Toronto).

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH `/api/v1/bookings/{B}` with U's token and the new `startsAt`. | HTTP 200. `startsAt` = `<DAY>T19:00:00Z`, `endsAt` one hour later. |
| 2 | PATCH `/api/v1/bookings/{B}` with the ADMIN token and `startsAt` = `<DAY>T20:00:00Z` (15:00 Toronto). | HTTP 200. The new start is stored. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-65: A booking cannot be moved onto a slot that an ACTIVE booking occupies

- Linked criteria: REQ-003 / AC-22 with AC-27 (Proposed); the 409 code is from the contract
- Type: Negative
- Priority: P2
- Automation: Yes
- Pending confirmation: C3-7 (AC-27 Proposed)
- Preconditions: Booking B1 of U at 10:00 is ACTIVE. Booking B2 of V at 14:00 is ACTIVE.
- Test data: PATCH B1 `startsAt` = 14:00 Toronto.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH `/api/v1/bookings/{B1}` with U's token and the 14:00 start. | HTTP 409, error code `SLOT_UNAVAILABLE`. |
| 2 | GET `/api/v1/bookings/{B1}` with U's token. | `startsAt` is still 10:00 Toronto. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-66: Another USER cannot change a booking, and it is unchanged

- Linked criteria: REQ-003 / AC-23 (DERIVED from BR-17, which names only the ADMIN and the booking's user; HTTP 403 from the confirmed set)
- Type: Permission
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: Booking B of U is ACTIVE at 10:00. V has a valid USER token.
- Test data: PATCH `startsAt` = 14:00 Toronto.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH `/api/v1/bookings/{B}` with V's token and the 14:00 start. | HTTP 403, error code `ACCESS_DENIED`. |
| 2 | GET `/api/v1/bookings/{B}` with U's token. | `startsAt` is still 10:00 Toronto. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-67: A cancelled booking cannot be changed

- Linked criteria: REQ-003 / no AC (the contract's 409 BOOKING_NOT_CHANGEABLE is not stated in REQ-003; coverage gap, see C3-3)
- Type: Negative
- Priority: P2
- Automation: Yes
- Pending confirmation: C3-3 (contract only)
- Preconditions: Booking B of U is CANCELLED.
- Test data: PATCH `startsAt` = 14:00 Toronto.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH `/api/v1/bookings/{B}` with U's token. | HTTP 409, error code `BOOKING_NOT_CHANGEABLE`. Per the contract. |
| 2 | GET `/api/v1/bookings/{B}` with U's token. | `status` = `CANCELLED`. `startsAt` unchanged. |

Actual result (filled during execution): Not run
Status: Not run

---

## Area G: Identifiers, access to bookings and endpoints

## TC-REQ003-68: A USER cannot read another USER's booking, and an unknown booking ID gives 403

- Linked criteria: REQ-003 / AC-23 (read side; the unknown-ID rule is from the contract; no AC names it, coverage gap)
- Type: Permission
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: Booking B of U exists. V has a valid token.
- Test data: unused well-formed UUID `00000000-0000-4000-8000-0000000000ee`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | GET `/api/v1/bookings/{B}` with V's token. | HTTP 403, `ACCESS_DENIED`. No booking fields. |
| 2 | GET `/api/v1/bookings/00000000-0000-4000-8000-0000000000ee` with V's token. | HTTP 403, `ACCESS_DENIED`. Same response as step 1. |
| 3 | GET `/api/v1/bookings/{B}` with U's token and with the ADMIN token. | HTTP 200 for both. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-69: A malformed package ID or booking ID returns 404 for every role

- Linked criteria: none (the malformed-ID rule is from the contract; REQ-003 has no AC for it; coverage gap)
- Type: Negative
- Priority: P2
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN, U and no-token callers.
- Test data: `not-a-uuid`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | GET `/api/v1/packages/not-a-uuid` with no token, with U's token and with the ADMIN token. | HTTP 404, `PACKAGE_NOT_FOUND`, for each. |
| 2 | GET `/api/v1/bookings/not-a-uuid` with U's token and with the ADMIN token. | HTTP 404, `BOOKING_NOT_FOUND`, for each. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-70: Availability needs a token, and an invalid date is refused

- Linked criteria: REQ-003 / BR-15 (the token rule is from the contract and REQ-001 BR-40; no AC names it; coverage gap)
- Type: Negative
- Priority: P2
- Automation: Yes
- Pending confirmation: none
- Preconditions: U has a valid token.
- Test data: no token; `date=2026-02-30`; no `date` parameter.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | GET `/api/v1/availability?date=<DAY>` with no token. | HTTP 401. |
| 2 | GET `/api/v1/availability?date=2026-02-30` with U's token. | HTTP 400, `VALIDATION_FAILED`. |
| 3 | GET `/api/v1/availability` with U's token and no `date`. | HTTP 400, `VALIDATION_FAILED`, detail `REQUIRED` on `date`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-71: The package list paging parameters are checked

- Linked criteria: REQ-003 / AC-6 and AC-16 (paging is not stated in REQ-003, and AC-6 says the list shows every published package; C3-5)
- Type: Boundary
- Priority: P2
- Automation: Later
- Pending confirmation: C3-5 (paging is a contract ASSUMPTION; the owner has not decided whether the list is paged)
- Preconditions: ADMIN token. More than 20 published packages exist.
- Test data: `limit` = 0, 101.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | GET `/api/v1/packages?limit=0` with the ADMIN token. | Contract: HTTP 400, `VALIDATION_FAILED`. To be confirmed with C3-5. |
| 2 | GET `/api/v1/packages?limit=101` with the ADMIN token. | Contract: HTTP 400. To be confirmed with C3-5. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-72: The health endpoint responds without a token

- Linked criteria: none (the health check is an ASSUMPTION copied from user-service; no AC; coverage gap)
- Type: Functional
- Priority: P2
- Automation: Yes
- Pending confirmation: none
- Preconditions: Service running.
- Test data: none.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | GET `/api/v1/health` with no token. | HTTP 200. Body `status` = `ok`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ003-73: A discount is stored as entered, and the stored price is not changed by it

- Linked criteria: REQ-003 / AC-19 (the price is stored as entered, BR-12); the tax display is open (OQ-087)
- Type: Regression
- Priority: P2
- Automation: Yes
- Pending confirmation: C3-9 (OQ-087)
- Preconditions: Package with PERCENT discount `25` and priceCad `80.00`.
- Test data: as stated.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST the package, then GET it. | `priceCad` = `80.00` and `discount` = PERCENT `25`, both as entered. No stored price is changed. |

Actual result (filled during execution): Not run
Status: Not run

---

## Area H: Choosing a draft package

## TC-REQ003-74: A USER and an ADMIN cannot choose a draft package for a booking

- Linked criteria: REQ-003 / AC-35 (Proposed; also BR-26, BR-8)
- Type: Negative
- Priority: P1
- Automation: Later
- Pending confirmation: C3-1 (AC-35 gives 404 for a USER and 409 for an ADMIN; the contract gives 400 `NOT_CHOOSABLE` for both; the owner has not approved either set of codes)
- Preconditions: Package DRF is DRAFT. U is an ACTIVE USER with a valid token. ADMIN has a valid token. Slot 10:00 Toronto on `<DAY>` is free (checked with GET `/api/v1/availability`).
- Test data: `packageId` = DRF; `startsAt` = `<DAY>T15:00:00Z`; `numberOfPeople` = 2.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/bookings` with U's token and the body. | Refused; no booking. Code per C3-1: 404 under AC-35 for a USER, or 400 `NOT_CHOOSABLE` under the contract. |
| 2 | POST `/api/v1/bookings` with the ADMIN token and the body. | Refused; no booking. Code per C3-1: 409 under AC-35 for an ADMIN, or 400 `NOT_CHOOSABLE` under the contract. |
| 3 | GET `/api/v1/availability?date=<DAY>` with U's token. | The 10:00 slot is still listed as available. |

Actual result (filled during execution): Not run
Status: Not run
</content>
