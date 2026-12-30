# Test Plan: REQ-002 Photo Sharing

- Ticket: REQ-002 (there is no external tracker; REQ-002 is the ticket)
- Requirements: REQ-002 (status Approved, round 15, last updated 2026-12-15; priority Must). AC-1 to AC-29; BR-1 to BR-27.
- Test cases: docs/qa/test-cases/REQ-002-photo-sharing.md (71 cases, TC-REQ002-01 to TC-REQ002-71)
- Revision 2026-12-15 (round 15, BR-27 and AC-29): case 71 added for the request body limit of 14,000,000 bytes (upload and replacement; boundary at 14,000,000 and 14,000,001 bytes). Sections 2, 4, 5, 9, 10 and 11 updated. Gap C2-12 closed (covered by case 71). New open item C2-14 (route scope of the body limit).
- Contract (test oracle for paths, shapes and codes): docs/architecture/openapi/photo-service.yaml (version 1.0.4, owner decisions of 2026-12-15)
- Revision 2026-12-15: the owner decisions of 2026-12-15 (contract 1.0.4) are applied to sections 4, 5, 6, 7, 9, 10, 11 and 12. Rows and cases changed: 22 to 24, 39, 40, 51, 54, 57; added: 65 to 70. Case IDs are not renumbered.
- Design: docs/architecture/services/photo-service.md (revision 3, accepted by owner 2026-12-01). Decisions: ADR-0007 (service split), ADR-0008 (storage and upload format), both Accepted.
- Plan date: 2026-12-10
- Plan status: written. No case has been executed. The service is being implemented.

## 1. Scope

In scope, for the capabilities of REQ-002:
- Upload of a photo by an ADMIN, with a selected USER, a name and a JPEG or PNG file in base64 JSON (AC-1, AC-2, AC-22, AC-23).
- Visibility: the uploading ADMIN, the selected USER, and no other account (AC-1, AC-4, AC-5, AC-7). Other ADMIN accounts do not see the photo (BR-4).
- Anonymous and BLOCKED callers (AC-3, AC-11).
- The two viewing modes: the list of visible photos with paging of 10, newest first (AC-5, AC-15), and one photo at a time with next and previous, without wrap-around (AC-6, AC-16).
- Liking: like once, remove a like, the ADMIN's like count and liked-photo names (AC-7 to AC-10, AC-17, AC-18).
- Admin actions after upload: change or remove the selected user, replace the file, delete the photo (AC-13, AC-14, AC-19 to AC-21, AC-27), with deletion of likes and the place in the order (BR-15, BR-23, BR-24).
- Upload limits: format (JPEG or PNG only), size (10,000,000 bytes decoded, boundaries at 10,000,000 and 10,000,001), damaged files (AC-12, AC-25).
- Metadata removal from JPEG and PNG on upload and on replacement (AC-24).
- Photo name: required, taken from the file name, 128-character limit, extension not part of the name, rename on replacement (AC-23, AC-26, AC-28).

## 2. Out of scope

- A user interface. None exists (no frontend in the repository). The `ui` suite is empty.
- Who liked a specific photo (out of scope in REQ-002; only the count and the photo names are shown, BR-20).
- Captions, descriptions, display dates, notifications, sharing with several users (REQ-002 out of scope section).
- Relationship between photos and offer packages (REQ-003). No link is stated.
- Performance, load, and storage capacity. Backup and disk layout (ADR-0008).
- Token lifetime, logout, and token revocation beyond the REQ-001 cases (OQ-036, OQ-038).
- Penetration testing. Only the security-relevant checks in the cases are run.
- Request body size for routes other than upload and replacement. BR-27 and AC-29 cover upload and replacement (case 71). The result for a PATCH or another route with a body above 14,000,000 bytes is not stated. Scope gap C2-14 is resolved by OQ-152 (2026-12-15): BR-27 applies to upload and file replacement only, so no case is expected for other routes.
- Health endpoint correctness beyond the one check in TC-REQ002-61 (it has no AC).

## 3. Environments

- photo-service: `<PHOTO_BASE_URL>`, run locally on the QA machine (contract proposes `http://localhost:8002`). Not yet built; `services/` contains only `user-service`.
- user-service: `<USER_BASE_URL>` (`http://127.0.0.1:8001`). Used to create accounts and tokens. The photo-service validates tokens by calling user-service (ADR-0007).
- catalog-booking-service: not used by this plan.
- Database: temporary SQLite file for photo-service and a temporary file for user-service, both under the scratchpad folder, set through environment variables. Deleted after the run. No shared, staging or production data.
- Photo storage: a temporary directory for the file content (design: `PHOTO_STORAGE_DIR`), emptied after the run.
- Tools: HTTP calls with curl or a short Python script in the scratchpad. Decoding of stored content and the marker checks are done by the qa-automation harness. The QA analyst does not write Playwright or pytest code.
- Service version under test: not recorded yet (no commit exists for photo-service).

## 4. Test data

- Accounts per run: seeded admin (REQ-001 BR-19), ADMIN B `admin.b.<RUN>@example.com`, USER U `user.u.<RUN>@example.com`, USER V `user.v.<RUN>@example.com`, USER W `user.w.<RUN>@example.com` (BLOCKED in the BLOCKED cases). Passwords are placeholders.
- Photo fixtures (generated by the harness, not stored in this repository): `jpeg-min`, `png-min`, `jpeg-exif-gps`, `jpeg-xmp-iptc-com`, `png-text`, `jpeg-10000000`, `png-10000000`, `jpeg-10000001`, `png-10000001`, `jpeg-10000004`, `gif-min`, `text-as-jpg`, `jpeg-truncated`, `png-bad-crc`. The metadata values are synthetic (for example a made-up GPS value), never a real location or a real photo.
- Boundary values: name 128 characters (accept) and 129 (refuse, for the contract `name` field); base name 200 characters (file name, truncated to 128); file size 10,000,000 bytes (accept) and 10,000,001 (refuse); base64 body length 13,333,336 characters for 10,000,000 bytes; encoded length above 13,333,336 characters is refused with FILE_TOO_LARGE on contentBase64 (owner decision 2026-12-15, case 40).
- Name rules for empty values (owner decision 2026-12-15): upload with a blank name gives REQUIRED (case 51); replacement and PATCH with an empty, whitespace-only or null name give INVALID on name (cases 66 to 69); upload with a null name gives INVALID (case 70).
- Page size: 0 visible photos, 10 (one page), 11 (two pages).
- Neighbours: first, last and only photo.
- Request body limit, known exception (owner decision 2026-12-15, round 17; to be recorded by the BA as a new OQ): the Waitress transport ceiling (16 MiB) is an exception to BR-27 and AC-29. Above the ceiling the server returns its own plain-text 413, not the JSON error body with `FILE_TOO_LARGE`. Case 71 covers bodies up to the 14,000,000-byte limit only (the pair 14,000,000 and 14,000,001 bytes). A body above the ceiling is not expected to return 400 FILE_TOO_LARGE and is not tested by case 71. No separate 413 case is added (see case 71).

## 5. Approach

- API tests for almost all cases (Type API, Negative, Permission, Boundary): one HTTP request per behaviour; status code, error code and detail code checked against the contract.
- Permission matrix: ADMIN uploader, another ADMIN, USER selected, USER not selected (and a USER token for a well-formed unknown ID), BLOCKED USER, anonymous. Each protected operation is tried with each role that is refused.
- State transitions: photo states by selection (no selected user; selected to U; selected to U2 after a change; revoked; deleted) and by file (original; replaced). Likes are checked after each event that deletes them (BR-23, BR-24).
- Decision table for the list and detail of one photo: caller role, selection, photo exists. Covered by TC-REQ002-05, 09, 17, 18 and 62.
- Equivalence partitions for the file format: JPEG, PNG, GIF, text with a .jpg name, truncated JPEG, damaged PNG.
- Boundary values for the name (128 and 129 characters; the file-name truncation at 128), the size (10,000,000 and 10,000,001 bytes), the request body (14,000,000 bytes accepted at body level; 14,000,001 bytes refused with FILE_TOO_LARGE on contentBase64, case 71), paging (0, 10, 11) and neighbours (ends).
- Metadata cases decode the stored content and check the markers. They are API cases with fixtures.
- Process and UI: none. Exploratory session: one session on the replacement and revocation sequences (likes, order, visibility) once the P0 and P1 cases pass.
- Automation: `Automation: Yes` cases go to qa-automation (67). `Later` cases (4: 40, 52, 53, 54) wait for the open items that remain (C2-1, C2-3). C2-4 and C2-2 are resolved (section 11); the plan owner decides whether cases 40 and 54 move to Yes. Case 54 also has no file-name field to test (C2-1).

## 6. Risks

| ID | Risk | Effect | Mitigation |
|----|------|--------|------------|
| R-1 | photo-service is not implemented yet. | No case can run. | Entry criteria in section 7. Cases are written against the contract now. |
| R-2 | The photo name comes from the file name (BR-22, AC-26, AC-28), but the contract has no file-name field (C2-1, C2-2). | AC-26, AC-28 and the name part of AC-23 cannot be tested as written. | Cases 52, 53 and 54 are Later. Case 50 runs against the `name` field the contract requires. |
| R-3 | The size limit is measured on the decoded file, but the schema limited the base64 text (C2-4, resolved 2026-12-15: no schema maxLength; the application checks the encoded length). A 10,000,001-byte file has the same base64 length as a 10,000,000-byte file. | A schema-only check would accept an oversized file, or refuse a valid one with a different code. | Cases 38, 39 and 57 check the decoded size. Case 40 (Later) checks the encoded-length path (FILE_TOO_LARGE on contentBase64; contract 1.0.4 has no schema maxLength). |
| R-4 | Metadata removal (AC-24) is a privacy rule. Its literal wording would remove the image data segments (C2-9). | Wrong reading gives either a leaked GPS location or an unreadable photo. | Cases 45 to 48 check that metadata is gone and the image still decodes. The owner confirms this reading (C2-9). |
| R-5 | Fixture generation for exact sizes and metadata is complex. | False failures from a bad fixture. | The harness checks each fixture (size, markers, decoding) before the case runs. |
| R-6 | AC-18 (USER gets 403 for admin-only reads and actions) is DERIVED, not stated (C2-8). | The owner may reject the case. | Cases 32 and 33 are marked; a Pass is provisional until the owner confirms. |
| R-7 | No AC covers an anonymous upload, an unknown photo ID for a USER, a malformed ID, or an invalid cursor. | Behaviour is checked from the contract only. | Recorded as coverage gaps in the case headers. The BA may add ACs. |
| R-8 | Resolved 2026-12-15 (C2-5, OQ-120, OQ-082 b): a missing, ADMIN or BLOCKED account is refused with 400 NOT_SELECTABLE on selectedUserId. | Cases 22 to 24 check that code. | None. |
| R-9 | The neighbours direction (`previous` newer, `next` older) is set by the contract, not the requirement (C2-6). | A wrong direction would look like a failure. | Case 10 is marked pending confirmation. |
| R-10 | Likes are deleted by several events (BR-23, BR-24). | A missed event leaves stale likes. | Cases 19, 21, 55, 59 and 64 check the count after each event. |
| R-11 | BR-22 (j) in the requirement says a blank `name` gives REQUIRED, with no route limit. The owner decision of 2026-12-15 and contract 1.0.4 give INVALID on replacement and PATCH (REQUIRED on upload). | Cases 66 and 68 may be disputed until the BA records the decision. | Cases follow the owner decision; conflict C2-11 (section 11). |

## 7. Entry criteria

- REQ-002 is Ready (true, round 12, 2026-12-15). The owner approval of the whole requirement is pending; this does not block testing.
- The contract photo-service.yaml 1.0.4 is accepted (owner decisions of 2026-12-15; 1.0.0 was accepted 2026-12-01).
- A local build of photo-service runs with the design configuration, and user-service runs with the REQ-001 cases' setup. Not true yet (services/ has only user-service).
- Pending decisions on the cases that depend on them: C2-1 (name source; no file-name field in the replacement request) for cases 52 to 54; C2-9 for cases 45 to 48; C2-11 (BR-22 (j) wording, BA to record) for cases 66 and 68. C2-2, C2-4, C2-5 and C2-7 are resolved on 2026-12-14 or 2026-12-15 (section 11). Cases with an open decision stay Later or Blocked until decided.
- The harness fixtures in section 4 are available (qa-automation).
- Status codes: the confirmed set (OQ-037, closed). No code is pending for the Pass/Fail of a case, except the codes noted per case.

## 8. Exit criteria

Template rule: all P0 and P1 cases Pass, and no open Blocker or Critical bugs.

Refinements for this plan:
- A case blocked by an open conflict (section 11) is recorded as Blocked, not Pass.
- A P0 or P1 Pass that depends on a pending item (C2-6, C2-8, C2-9) is reported as provisional on that item.
- Later cases do not count for exit and are listed in the run report with their reason.

## 9. Suites and handoff

Cases: 71 (TC-REQ002-01 to 71). All Not run.
- Priority: P0 20, P1 34, P2 17.
- Automation: Yes 67; Later 4 (TC-REQ002-40, 52, 53, 54).

Automation Yes, by priority, for qa-automation:
- P0 (20, all Yes): 01, 03, 05, 08, 09, 13, 17, 19, 21, 25, 29, 33, 34, 36, 38, 45, 55, 56, 59, 64
- P1 (30 Yes; 4 Later: 40 is P1 and Later, 52, 53, 54 are P1 and Later): 02, 06, 07, 10, 11, 14, 18, 20, 22, 23, 24, 26, 27, 30, 32, 35, 37, 39, 43, 44, 46, 47, 48, 50, 57, 62, 65, 66, 68, 71
- P2 (17, all Yes): 04, 12, 15, 16, 28, 31, 41, 42, 49, 51, 58, 60, 61, 63, 67, 69, 70

Markers (for qa-automation): `smoke` = P0 with Automation Yes; `p0`, `p1`, `p2`; `regression` = all 64; `api` = all cases in this file (no UI); `metadata` = cases 45 to 49 (fixtures); `size` = cases 36 to 40, 57, 71.

## 10. Coverage matrix (AC to cases)

| AC | Cases | AC | Cases |
|----|-------|----|-------|
| AC-1 | 01, 02 | AC-15 | 13, 14, 16 |
| AC-2 | 03, 04 | AC-16 | 11, 12 |
| AC-3 | 05, 06 | AC-17 | 30, 31 |
| AC-4 | 07, 08 | AC-18 | 32, 33 |
| AC-5 | 09, 15 | AC-19 | 59, 60, 62 |
| AC-6 | 10 | AC-20 | 55, 56, 57, 58, 66, 67 |
| AC-7 | 17, 18, 60, 62 | AC-21 | 21, 64 |
| AC-8 | 25, 63 | AC-22 | 20 |
| AC-9 | 26 | AC-23 | 50, 51, 70 |
| AC-10 | 27, 28 | AC-24 | 45, 46, 47, 48, 49 |
| AC-11 | 29 | AC-25 | 43, 44 |
| AC-12 | 34 to 42, 49 | AC-26 | 52, 53 (both Later), 68, 69 |
| AC-13 | 22, 23, 24 | AC-27 | 64 |
| AC-14 | 19 | AC-28 | 54 (Later), 65, 66 |
|  |  | AC-29 | 71 |

Every AC has at least one case. Since 2026-12-15 no AC has only Later cases: AC-26 has Yes cases 68 and 69, and AC-28 has Yes cases 65 and 66. AC-12 is also covered by Later case 40. AC-29 is covered by case 71 (Yes).

## 11. Conflicts and open items found during test design

These are not filed in `docs/requirements/open-questions.md`. The QA role does not edit requirements. The BA logs them and the owner or architect decides.

| Ref | Type | Item | Source | Affected cases | Owner |
|-----|------|------|--------|----------------|-------|
| C2-1 | Contract gap | The photo name comes from the file name (BR-22, AC-26, AC-28). The upload and replacement requests have no file-name field, and the design has no file-name source. | BR-22, AC-26, AC-28 versus photo-service.yaml and the design | 50, 52, 53, 54 | architect, BA |
| C2-2 | Conflict (resolved) | AC-28: a replacement renames the photo to the new file name. Resolved 2026-12-14 (OQ-117; BR-22 (g) and (h)): a replacement without `name` keeps the stored name; a valid `name` renames. Case 54 is rewritten to the no-name case and case 65 is added for the `name` case. | AC-28 versus photo-service.yaml `PhotoFileReplaceRequest` | 54, 65 | architect, owner (closed) |
| C2-3 | Conflict | BR-22 truncates a name longer than 128 characters. The contract refuses a `name` of 129 characters with 400 TOO_LONG. | BR-22 versus photo-service.yaml `PhotoCreateRequest` | 52 | architect, BA |
| C2-4 | Contract (resolved) | Resolved 2026-12-15 (owner decision; OQ-119; contract 1.0.4): no maxLength on contentBase64. An encoded length above 13,333,336 characters, or a decoded file above 10,000,000 bytes, gives 400 VALIDATION_FAILED, detail FILE_TOO_LARGE on contentBase64. Case 40 is updated. The BA register still lists OQ-119 as Open; the BA to close it. | photo-service.yaml; AC-12 | 40 | architect, BA (close OQ-119) |
| C2-5 | Owner code (resolved) | Resolved 2026-12-15 (OQ-120, OQ-082 b; contract 1.0.4): a missing, ADMIN or BLOCKED account is refused with 400 NOT_SELECTABLE on selectedUserId, on upload and on PATCH. Cases 22 to 24 are updated. | AC-13 versus photo-service.yaml | 22, 23, 24 | owner (closed) |
| C2-6 | Wording | The contract names the older photo `next` and the newer photo `previous`. AC-6 says "next in the order (newest first)". | AC-6, BR-7 versus photo-service.yaml | 10 | owner |
| C2-7 | Gap (resolved) | Resolved by BR-22 (m) (OQ-122, 2026-12-15): leading and trailing spaces are removed before the blank checks. Upload with a blank name gives REQUIRED; PATCH and replacement give INVALID (owner decision 2026-12-15; contract 1.0.4 has no minLength on request names). Case 51 is updated. | BR-22; photo-service.yaml | 51, 66, 68 | owner (closed) |
| C2-11 | Conflict | BR-22 (j) says a `name` blank after trimming gives REQUIRED on `name`, with no limit to the route. The owner decision of 2026-12-15 and contract 1.0.4 give INVALID on replacement and PATCH, and REQUIRED on upload. The BA has not recorded the decision. | BR-22 (j) versus owner decision 2026-12-15 and photo-service.yaml 1.0.4 | 66, 68 (51 is consistent) | BA (record), owner (confirm wording) |
| C2-12 | Gap (resolved) | Resolved 2026-12-15 (round 15, BR-27 and AC-29): a request body larger than 14,000,000 bytes is refused with 400 FILE_TOO_LARGE on contentBase64, nothing stored or changed. Contract 1.0.4 and design 5.9 agree on the limit and on "larger than" (exactly 14,000,000 bytes is not refused). Covered by case 71. | BR-27; AC-29; photo-service.yaml 1.0.4; design 5.9 | 71 | BA (done), owner |
| C2-14 | Scope gap (resolved) | Resolved by OQ-152 (2026-12-15, round 16): BR-27 applies to upload and file replacement only. The body limit does not apply to other routes such as PATCH, and their body size limit is not defined in REQ-002. Case 71 covers upload and replacement. | BR-27; AC-29; OQ-152; photo-service.yaml 1.0.4 (PATCH, body text); design 5.9 | 71 (upload and replacement only) | BA (done), owner |
| C2-13 | Gap | The owner decision of 2026-12-15 on a PATCH name that is empty after trimming is labelled "OQ-081 g" in contract 1.0.4 ("OQ-081 g is confirmed"). The BA register OQ-081 has parts (a) to (e) only. | docs/requirements/open-questions.md OQ-081; photo-service.yaml 1.0.4 header | 68 | BA |
| C2-8 | Owner approval | AC-18 is DERIVED. The owner has not stated that a USER gets 403 for admin-only reads and actions. | AC-18 | 32, 33 | owner |
| C2-9 | Wording | AC-24 says the stored JPEG keeps "only" the ICC profile and the JFIF header, and the PNG keeps "only" the listed chunks. Read literally, the image data segments and the critical PNG chunks would also be removed. | AC-24, BR-25 | 45 to 48 | owner (BA to restate) |
| C2-10 | Contract | `sizeBytes` is the stored size after metadata removal. BR-11 measures the uploaded file. The size basis after removal is not stated in REQ-002. | photo-service.yaml `sizeBytes`; BR-11 | 49 | owner, architect |

Other notes (no open item):
- AC-25 detail code: the design (section 5.7) sets UNSUPPORTED_FILE_FORMAT for a damaged file. Cases 43 and 44 use it.
- OQ-083 appears in open-questions.md without a status. REQ-002 says it was closed in round 4. The BA should reconcile the register.
- No AC covers an anonymous upload (BR-2). Case 06 derives it; the BA may add an AC.

## 12. Next step

- The BA logs C2-11 to C2-13 in open-questions.md (through the BA's conventions), records the 2026-12-15 owner decisions in REQ-002 (BR-22 (j), (k), (m); OQ-119 and OQ-120 answers), and decides the remaining items (C2-1, C2-3, C2-8, C2-9, C2-10) with owner or architect. C2-3 may already be resolved by contract 1.0.2 (no TOO_LONG for name); to be confirmed.
- The developer delivers photo-service (out of scope for QA).
- qa-analyst then runs the P0 and P1 cases against a local build and files bugs. Automation Yes cases go to qa-automation.
