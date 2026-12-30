# Test Plan: REQ-003 Offer Packages

- Ticket: REQ-003 (there is no external tracker; REQ-003 is the ticket)
- Requirements: REQ-003 (status Ready, round 8, last updated 2026-12-01; priority Must). AC-1 to AC-45 (AC-12 superseded by AC-16); BR-1 to BR-26.
- Test cases: docs/qa/test-cases/REQ-003-offer-packages.md (74 cases, TC-REQ003-01 to TC-REQ003-74)
- Contract (test oracle for paths, shapes and codes): docs/architecture/openapi/catalog-booking-service.yaml (version 1.0.0, accepted 2026-12-01)
- Design: docs/architecture/services/catalog-booking-service.md (revision 2). Decision: ADR-0007 (Accepted); it makes catalog-booking-service the owner of packages, slots and bookings.
- Plan date: 2026-12-10
- Plan status: written. No case has been executed. The service is being implemented.

## 1. Scope

In scope, for the capabilities of REQ-003:
- Package creation by an ADMIN: six entered fields, value rules, limits and required fields (AC-1 to AC-5, AC-13, AC-14, AC-17 to AC-19, AC-32, AC-33).
- Discount: percentage 0 to 100 and fixed amount up to the price (AC-10, AC-15).
- Package visibility: USER, ADMIN, anonymous and BLOCKED callers; draft and published states (AC-6, AC-16, AC-31, AC-34, AC-44, AC-45).
- Editing and deleting a package, and the rule that existing bookings do not change (AC-11, AC-25).
- Slots: the hourly grid from 08:00 to 15:00 in America/Toronto, occupancy, and grid refusals (AC-21, AC-27, AC-36, AC-37, AC-42).
- Booking creation by a USER, by an ADMIN for a user, and by an ADMIN for itself; with or without a package (AC-7 to AC-9, AC-20, AC-24, AC-26, AC-28).
- Number of people: required and stored, not checked against the package range (AC-39 to AC-41).
- Changing a booking's time, and cancelling a booking (AC-22, AC-23, AC-29, AC-30, AC-38, AC-43).

## 2. Out of scope

- A user interface. None exists (no frontend in the repository). The `ui` suite is empty.
- Payment, payment methods, and tax calculation and display (the tax display is open, OQ-087; case 28 and 73 check only that no tax field appears).
- Images or media on a package (not mentioned by the owner).
- Any link between packages and photos of REQ-002 (none stated).
- Which booking fields each party may change, beyond the start time (OQ-070; case 64 checks the start time only).
- Performance, load, and concurrency of two bookings for one slot (not in an AC; only one sequential check is made, in case 42).
- Package list paging, if the owner decides it is not wanted (C3-5; case 71 is Later).
- Penetration testing. Only the security-relevant checks in the cases are run.

## 3. Environments

- catalog-booking-service: `<CATALOG_BASE_URL>`, run locally on the QA machine (contract proposes `http://localhost:8003`). Not yet built; `services/` contains only `user-service`.
- user-service: `<USER_BASE_URL>` (`http://127.0.0.1:8001`). Used to create accounts and tokens. The catalog service validates tokens by calling user-service (ADR-0007).
- Database: temporary SQLite file for catalog-booking-service and a temporary file for user-service, under the scratchpad folder, set through environment variables. Deleted after the run. No shared, staging or production data.
- Time: the grid times are in America/Toronto. Cases use `<DAY>`, a date in January 2027 (EST, UTC-5). Grid times in UTC: 08:00 = 13:00Z, 10:00 = 15:00Z, 15:00 = 20:00Z, 16:00 = 21:00Z. Recompute the UTC values if the test date moves into daylight time (from 2027-03-14).
- Tools: HTTP calls with curl or a short Python script in the scratchpad. The QA analyst does not write Playwright or pytest code.
- Service version under test: not recorded yet (no commit exists for catalog-booking-service).

## 4. Test data

- Accounts per run: seeded admin (REQ-001 BR-19), ADMIN B `admin.b.<RUN>@example.com`, USER U `user.u.<RUN>@example.com`, USER V `user.v.<RUN>@example.com`, USER W `user.w.<RUN>@example.com` (BLOCKED in case 52). Passwords are placeholders.
- Package fixture `pkg-valid` (name `Yoga session`, description `One line of text`, priceCad `100.00`, 1 hour 0 minutes). It is DRAFT by default (BR-19) and published with PATCH when a case needs it.
- Money is a decimal string (contract `Money`). Length is counted in Unicode characters: 128 and 129 `é` characters; 500 and 501 characters for the description.
- Discount values: PERCENT 0, 100, 101 and -1; FIXED equal to the price (100.00) and above it (100.01).
- Duration: 1 h 0 min (accept), 0 h 1 min (accept), 1 h 1 min, 24 h 0 min and 0 h 0 min (refuse).
- Price: 10.1234 and 0 (accept); 10.12345 and -0.01 (refuse).
- Slots: 08:00, 09:00, 10:00, 11:00, 12:00, 13:00, 14:00, 15:00 (accept); 07:00, 08:30, 16:00 (refuse, not grid slots).
- Number of people: 2, 4 and 6 against a range of 2 to 4 (the range is an example only, AC-41), 2.5 (refuse), missing (refuse).

## 5. Approach

- API tests for almost all cases: one HTTP request per behaviour; status code, error code and detail code checked against the contract.
- Permission matrix: ADMIN, USER (U or V), BLOCKED USER, anonymous. Each protected operation is tried with each refused role (create package, edit or delete package, publish or unpublish, choose a package, change a booking, cancel a booking).
- State transitions: package DRAFT to PUBLISHED and back, with the effect on lists and on choosing (AC-34, AC-45); booking ACTIVE to CANCELLED, with the freed slot (AC-29, AC-38).
- Decision table for booking creation: caller (USER, ADMIN, anonymous, BLOCKED), package (published, draft, none), slot (free, occupied, not on the grid).
- Equivalence partitions and boundary values for the name, description, discount, duration, price, people, and the slot grid (08:00 and 15:00 accept; 07:00 and 16:00 refuse).
- Process and UI: none. Clock control is needed for the cancellation timing case (49), which is Later.
- Exploratory session: one session on the occupancy rules (overlapping slots, unpublish with bookings, cancel and rebook) after the P0 and P1 cases pass.
- Automation: `Automation: Yes` cases (68) go to qa-automation. `Later` cases (6) wait for a decision (C3-1, C3-2, C3-4, C3-5), a clock control (49), or a JSON-type decision (27).

## 6. Risks

| ID | Risk | Effect | Mitigation |
|----|------|--------|------------|
| R-1 | catalog-booking-service is not implemented yet. | No case can run. | Entry criteria in section 7. Cases are written against the contract now. |
| R-2 | AC-35 (Proposed) gives 404 and 409 for a choice of a draft package. The contract gives 400 NOT_CHOOSABLE (C3-1). | Expected result of cases 34 and 74 is unknown. | Case 74 is Later. Case 34 is marked pending. |
| R-3 | AC-11 says an existing booking is unchanged when its package is deleted. The contract clears the booking's package link (C3-2). | A correct implementation can fail the AC as read. | Case 30 is Later until the owner decides. |
| R-4 | Several ACs are Proposed (AC-27, AC-30, AC-32, AC-33, AC-35, AC-36, the 16:00 case of AC-42, AC-44). Their codes are proposals (C3-7). | A Pass is provisional until the owner approves. | Pending on each case. |
| R-5 | Slot times depend on the time zone and the date (America/Toronto, DST). | A test on the wrong date gives the wrong UTC start. | `<DAY>` in January; UTC values listed in section 3. |
| R-6 | The package range (peopleMin, peopleMax) has no stated use (OQ-095, closed for the booking mapping). | A check against the range could be added wrongly. | Case 62 checks that no range check is made (AC-41). |
| R-7 | Number of people has no stated minimum (C3-4). | The expected result of case 63 is not known yet. | Case 63 is Later. |
| R-8 | No AC covers an unknown booking ID for a USER, a malformed ID, an unknown `userId`, a cancelled booking's change, or the cancel idempotency. | Behaviour is checked from the contract only. | Coverage gaps, recorded in the case headers. The BA may add ACs. |
| R-9 | The list of packages may be paged (C3-5). AC-6 says the list shows every published package. | Paging can cut the list. | Case 71 is Later. |
| R-10 | Cancellation at any time (AC-43, approved) has no case that runs now. | No Pass for AC-43 until case 49 has a clock control. | Case 49 is Later; listed in the report. |

## 7. Entry criteria

- REQ-003 is Ready (true, round 8). The owner approval of the whole requirement is pending. The Proposed ACs remain Proposed.
- The contract catalog-booking-service.yaml 1.0.0 is accepted (true, 2026-12-01).
- A local build of catalog-booking-service runs with the design configuration, and user-service runs. Not true yet (services/ has only user-service).
- Pending decisions on the cases that depend on them: C3-1 (cases 34, 74); C3-2 (case 30); C3-4 (case 63); C3-5 (case 71); C3-8 (case 27); C3-10 and C3-11 (cases 55, 56). Cases with an open decision stay Later or Blocked until decided.
- OQ-087 (tax display) is not needed to run any Pass/Fail case; cases 28 and 73 are checked only for the absence of a tax field.
- Status codes: the confirmed set (OQ-037, closed). The codes for Proposed ACs are noted per case.

## 8. Exit criteria

Template rule: all P0 and P1 cases Pass, and no open Blocker or Critical bugs.

Refinements for this plan:
- A case blocked by an open conflict (section 11) is recorded as Blocked, not Pass.
- A P0 or P1 Pass that depends on a Proposed AC (C3-7) is reported as provisional on that AC.
- Later cases do not count for exit and are listed in the run report with their reason.
- AC-43 (cancellation at any time) counts as covered only when case 49 runs.

## 9. Suites and handoff

Cases: 74 (TC-REQ003-01 to 74). All Not run.
- Priority: P0 19, P1 42, P2 13.
- Automation: Yes 68; Later 6 (TC-REQ003-27, 30, 49, 63, 71, 74).

Automation Yes, by priority, for qa-automation:
- P0 (19, all Yes): 01, 03, 05, 06, 07, 09, 10, 11, 31, 33, 34, 37, 38, 46, 47, 51, 52, 54, 59
- P1 (40 Yes; 2 Later: 30, 74): 02, 04, 08, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 29, 32, 35, 36, 39, 40, 41, 42, 43, 44, 45, 48, 53, 56, 57, 58, 60, 61, 62, 64, 66, 68
- P2 (9 Yes; 4 Later: 27, 49, 63, 71): 28, 50, 55, 65, 67, 69, 70, 72, 73

Markers (for qa-automation): `smoke` = P0 with Automation Yes; `p0`, `p1`, `p2`; `regression` = all 74; `api` = all cases in this file (no UI); `money` = cases 18 to 28 (values and rounding); `slots` = cases 37 to 45 (grid, occupancy and rebooking after cancellation); `state` = cases 33 to 36 and 46 to 47 (state transitions).

## 10. Coverage matrix (AC to cases)

| AC | Cases | AC | Cases |
|----|-------|----|-------|
| AC-1 | 01 | AC-24 | 57 |
| AC-2 | 02, 03 | AC-25 | 31, 32 |
| AC-3 | 04, 05 | AC-26 | 59 |
| AC-4 | 06 | AC-27 | 42, 43, 44, 65 (Proposed) |
| AC-5 | 07, 08 | AC-28 | 58 |
| AC-6 | 09, 10, 13, 71 | AC-29 | 46, 47, 50 |
| AC-7 | 51 | AC-30 | 48 (Proposed) |
| AC-8 | 52 | AC-31 | 12 |
| AC-9 | 53 | AC-32 | 16 (Proposed) |
| AC-10 | 20, 21 | AC-33 | 15 (Proposed) |
| AC-11 | 29, 30 | AC-34 | 33, 34 |
| AC-12 | superseded (no case) | AC-35 | 74 (Later; Proposed) |
| AC-13 | 14 | AC-36 | 39, 40 (Proposed) |
| AC-14 | 17 | AC-37 | 44 (Proposed code) |
| AC-15 | 18, 19 | AC-38 | 45 |
| AC-16 | 11, 13, 71 | AC-39 | 60 |
| AC-17 | 22, 23 | AC-40 | 61, 63 |
| AC-18 | 26 | AC-41 | 62 |
| AC-19 | 24, 25, 27, 28, 73 | AC-42 | 37, 40, 41 |
| AC-20 | 43, 54, 55, 56 | AC-43 | 49 (Later only) |
| AC-21 | 38 | AC-44 | 35 (Proposed) |
| AC-22 | 64, 65 | AC-45 | 36 |
| AC-23 | 66, 68 | | |

Every AC except AC-12 (superseded) has at least one case. ACs whose only case is Later: AC-35 (74) and AC-43 (49). AC-27, AC-30, AC-32, AC-33, AC-35, AC-36, AC-42 (16:00) and AC-44 are Proposed: a Pass on them is provisional.

## 11. Conflicts and open items found during test design

These are not filed in `docs/requirements/open-questions.md`. The QA role does not edit requirements. The BA logs them and the owner or architect decides.

| Ref | Type | Item | Source | Affected cases | Owner |
|-----|------|------|--------|----------------|-------|
| C3-1 | Conflict | AC-35 (Proposed): a choice of a draft package gives 404 for a USER and 409 for an ADMIN. The contract gives 400 NOT_CHOOSABLE for every caller. | AC-35 versus catalog-booking-service.yaml | 34, 74 | owner, architect |
| C3-2 | Conflict | BR-11 and AC-11: existing bookings do not change when a package is edited or deleted. The contract's DELETE keeps the booking's snapshot and clears the package link (`packageId` null). | BR-11, AC-11 versus catalog-booking-service.yaml (DELETE package) | 30 | owner, architect |
| C3-3 | Contract only | A PATCH of a CANCELLED booking gets 409 BOOKING_NOT_CHANGEABLE. REQ-003 states no rule for this. | catalog-booking-service.yaml (PATCH booking) | 67 | BA, owner |
| C3-4 | Gap | Minimum number of people on a booking: the contract says 1; REQ-003 states no minimum for 0 or negative values. | catalog-booking-service.yaml `numberOfPeople`; BR-25 | 63 | owner |
| C3-5 | Gap | Package list paging (limit default 20, max 100, cursor) is not in REQ-003. AC-6 says the list shows every published package. | catalog-booking-service.yaml (GET packages); AC-6 | 71 | owner, architect |
| C3-6 | Open (OQ-070) | Which fields of a booking each party may change. The contract allows only `startsAt`. | BR-17, OQ-070; catalog-booking-service.yaml | 64 | owner |
| C3-7 | Owner approval | Proposed ACs: AC-27, AC-30, AC-32, AC-33, AC-35, AC-36, the 16:00 case of AC-42 and AC-44. Their codes (409, 403, 400) are proposals. | REQ-003 Status lines | 15, 16, 35, 36, 39, 40, 42, 43, 44, 48, 65 | owner |
| C3-8 | Gap | The JSON type of money: the contract uses a decimal string. REQ-003 gives the amount and currency, not the type. | BR-12; catalog-booking-service.yaml `Money` | 27 | owner, architect |
| C3-9 | Open (OQ-087) | How the tax amount is shown and rounded. | BR-12, OQ-087 | 28, 73 | owner |
| C3-10 | Contract only | An unknown `userId` on an ADMIN booking gets 400 UNKNOWN_USER. AC-20 says "an existing user" and gives no code. | AC-20; catalog-booking-service.yaml | 55 | BA, owner |
| C3-11 | Contract only | A USER who sends another `userId` gets 403. BR-16 gives the ADMIN the right to book for a predefined user and states no code for the USER case. | BR-16; catalog-booking-service.yaml | 56 | BA |

Other notes (no open item):
- AC-12 is superseded by AC-16 in REQ-003. It has no case.
- The contract's availability endpoint needs a token. REQ-003 states no rule for anonymous availability (case 70 checks the contract).
- OQ-093 (unpublish keeps bookings ACTIVE) is closed in round 6 and is covered by case 36.

## 12. Next step

- The BA logs C3-1 to C3-11 in open-questions.md and the owner decides C3-1, C3-2, C3-4, C3-5, C3-7 and C3-8 before Approved (the Proposed ACs block Approved, not Ready).
- The developer delivers catalog-booking-service (out of scope for QA).
- qa-analyst then runs the P0 and P1 cases against a local build and files bugs. Automation Yes cases go to qa-automation.
