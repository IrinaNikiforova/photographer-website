# photo-service design

- Status: Accepted by owner (design, 2026-12-01), revision 12 (owner decision 2026-12-15, OQ-153, REQ-002 BR-27 and AC-29: the transport ceiling is 16 MiB (16,777,216 bytes) and a body at or above 16,777,216 bytes gets the plain-text 413, a known exception; section 10 row "Waitress limit value"; OpenAPI 1.0.9, text only, approved by the user 2026-12-15). Revision 11 (owner decision 2026-12-15, OQ-122, REQ-002 BR-22 (m): spaces (U+0020) only are removed at the start and end of a name; a blank name is one that is empty after removing U+0020 spaces only; sections 5.1, 5.2, 5.9, 10, 12; OpenAPI 1.0.8, text only, approved by the user 2026-12-15). Revision 10 (owner decision 2026-12-15, OQ-151, REQ-002 BR-11: `sizeBytes` is the size of the uploaded file, before metadata removal, on upload and on replacement; the stored size is not used. Sections 3, 5.1, 5.2, 5.7, 10, 12; OpenAPI 1.0.7 text change, approved by the user 2026-12-15). Revision 9 (owner decision 2026-12-15: the Waitress transport ceiling is a known exception to BR-27 and AC-29. A body at or above the ceiling, 16 MiB (16,777,216 bytes), gets the server's own plain-text 413 before the application runs, not 400 `FILE_TOO_LARGE`. The ceiling value is the implemented 16 MiB; the 20,000,000-byte PROPOSAL is withdrawn. Sections 5.9, 10, 12; OpenAPI 1.0.6). Revision 8 (architect text for REQ-002 BR-27 and AC-29, owner decision 2026-12-15: a request body above 14,000,000 bytes is refused with 400 `FILE_TOO_LARGE` on `contentBase64` before the JSON is parsed, even when the decoded file is within 10,000,000 bytes; sections 5.1, 5.2, 5.9, 12). Revision 7 (owner decisions of 2026-12-15, section 12): the replacement's empty name is `INVALID` on `name` (OQ-081 f, closed), a BLOCKED user cannot be selected and is refused with `NOT_SELECTABLE` (OQ-082 b, closed), and `contentBase64` has no `maxLength` in the contract, so the size answer is the application's `FILE_TOO_LARGE` (OQ-119 contract, closed). Revision 6 (owner decisions of 2026-12-15, section 12): the empty-name rules, the selection refusal, the paging direction, trimming and the admin-only 403 (OQ-120 to OQ-123) and the OQ-119 and OQ-125 status. Revision 5 (owner decision 2026-12-14, the photo name rules, section 5.9 and section 12) is the base. Revision 5 includes the owner's answers of 2026-12-14 on OQ-081: a, b, c, d and e closed (section 10). Part e: the three points as written (answer 1), a replacement with a valid `name` takes that name (answer 2), and `name` is truncated to 128 on `PATCH` and on the replacement (answer 3). OQ-116 and OQ-117 are closed the same day (section 10). The stored name is kept on a replacement without `name`; an empty `fileName` with no `name` gives `REQUIRED` on `name`; `name: null` is refused with no fallback. Revision 4 (owner approval 2026-12-10) is the base. Decisions Q1, Q2, Q3, Q9 and Q13 of 2026-12-01 are applied; the owner's 2026-12-01 decision (all metadata removed from PNG as from JPEG, damaged file refused with 400) is applied in revision 2; the owner's final JPEG and PNG methods, and the 400 for a damaged JPEG or PNG, are applied in revision 3 (section 5.7). REQ-002 is still Draft in the requirements folder; the open items in section 10 must be closed by the BA before the service is implemented.
- Date: 2026-12-15 (revision 12, revision 11, revision 10 and revision 9; revision 8, and revisions 6 and 7, also 2026-12-15; revision 5 dated 2026-12-14; revision 4 dated 2026-12-10; revision 3 dated 2026-12-01)
- Requirement: REQ-002 (Draft, Priority Must). Trace IDs: BR-n and AC-n of REQ-002.
- Decisions: ADR-0007 (service split, data owner; Accepted), ADR-0008 (disk storage, JSON base64 upload, 400 for a refused upload, EXIF removal; Accepted), ADR-0001 (REST/JSON), ADR-0002 (SQLite per service), ADR-0003 and ADR-0009 (tokens and revocation), ADR-0005 (Flask on Waitress), ADR-0011 (stale IDs after a user is deleted).
- OpenAPI contract: [../openapi/photo-service.yaml](../openapi/photo-service.yaml), version 1.0.7 (the contract; code must match it). Version 1.0.7 is a text change to the meaning of `sizeBytes`, approved by the user 2026-12-15.
- Tags: **[ASSUMPTION]** is a choice the requirement does not state; each one names its open question. **[PROPOSAL]** is an architect choice that the owner has not confirmed.

## 1. Responsibility

`photo-service` is the single owner of:
- photos: metadata and file content (ADR-0008);
- the selected user of each photo, which is an ID only (BR-5, BR-13, BR-14);
- likes of a photo by its selected user (BR-18, BR-19);
- the uploader's ID, used to decide which ADMIN sees a photo (BR-4).

It does not own accounts, roles, statuses or tokens. It asks `user-service` (ADR-0007, decision 5).

Out of scope (REQ-002): captions and descriptions, notifications, who liked a specific photo, more than one selected user, linking photos to packages.

## 2. Actors and authorization

Every request first validates its token (section 6). Then the role decides.

| Operation | Anonymous | USER (selected user of the photo) | USER (not selected) | ADMIN (uploader) | ADMIN (other) |
|-----------|-----------|-----------------------------------|---------------------|------------------|---------------|
| Upload (`POST /photos`) | 401 | 403 (BR-2, AC-2) | 403 | 201 (BR-1) | 201 (any ADMIN uploads) |
| List (`GET /photos`) | 401 (AC-3) | 200, photos selected to the caller (BR-6, AC-5) | 200 (own list) | 200, photos uploaded by the caller (AC-4) | 200 (own) |
| View one (`GET /photos/{id}`) | 401 | 200 (BR-7) | 403 (AC-7) | 200 | 403 (BR-4) |
| View content (`GET /photos/{id}/content`) | 401 | 200 | 403 | 200 | 403 |
| Neighbours (`GET /photos/{id}/neighbours`) | 401 | 200 (BR-7, AC-6) | 403 | 200 | 403 |
| Replace, delete, change selection (`PATCH`, `PUT .../file`, `DELETE`) | 401 | 403 (AC-18) | 403 | 200 for own photo | 403 |
| Like (`PUT`, `DELETE .../likes/me`) | 401 | 200 (BR-9); BLOCKED: 401 (AC-11) | 403 (AC-7) | 403 (ADMIN is not selected) | 403 |
| Like count (`GET .../likes`) | 401 | 403 (AC-18) | 403 | 200 (BR-20, AC-17) | 403 |
| Liked photos of a user (`GET /photo-likes`) | 401 | 403 | 403 | 200, for photos the caller uploaded (AC-17) | 200 (own uploads only) |

Notes:
- A USER who calls an admin-only action (upload, `PATCH`, replacement, delete, like count, liked photos of a user) gets 403 `ACCESS_DENIED` and nothing is changed (OQ-123, owner decision 2026-12-15).
- For a USER, a well-formed photo ID that is not visible to the caller gets 403, whether or not the photo exists. This matches the user-service rule (BR-24) and does not reveal which IDs exist. For an ADMIN, a well-formed unknown ID gets 404 `PHOTO_NOT_FOUND`, and a photo the ADMIN may not see gets 403 (other ADMIN).
- A malformed photo ID (not a UUID) is 404 `PHOTO_NOT_FOUND` for every role, after authentication. This is the same pattern as user-service section 5.8.
- A BLOCKED selected user gets 401 for every photo call (BR-10, AC-11), because `user-service` answers 401 for BLOCKED accounts.

## 3. Data model

One SQLite file `photo-service.sqlite3` and one directory `PHOTO_STORAGE_DIR` (ADR-0008).

```sql
CREATE TABLE photos (
  id                  TEXT    PRIMARY KEY,          -- UUID v4
  uploaded_by_user_id TEXT    NOT NULL,             -- ADMIN user ID, no foreign key (ADR-0002)
  selected_user_id    TEXT    NULL,                 -- USER user ID, NULL = no selected user (BR-13)
  name                TEXT    NOT NULL,             -- required (BR-22); 1 to 128 characters after truncation (BR-22, AC-26; 5.9)
  storage_key         TEXT    NOT NULL UNIQUE,      -- random file name in PHOTO_STORAGE_DIR
  content_type        TEXT    NOT NULL CHECK (content_type IN ('image/jpeg', 'image/png')),
  size_bytes          INTEGER NOT NULL CHECK (size_bytes BETWEEN 1 AND 10000000),  -- size of the uploaded file, before metadata removal (OQ-151; not the stored size)
  uploaded_at         TEXT    NOT NULL,             -- UTC, ISO 8601 with Z; order key (BR-15)
  updated_at          TEXT    NOT NULL
);
CREATE INDEX ix_photos_selected ON photos (selected_user_id, uploaded_at, id);
CREATE INDEX ix_photos_uploader ON photos (uploaded_by_user_id, uploaded_at, id);

CREATE TABLE photo_likes (
  photo_id   TEXT NOT NULL REFERENCES photos (id) ON DELETE CASCADE,
  user_id    TEXT NOT NULL,                         -- the selected user who liked; no foreign key
  created_at TEXT NOT NULL,
  PRIMARY KEY (photo_id, user_id)                   -- one like per user per photo (BR-18)
);
CREATE INDEX ix_photo_likes_user ON photo_likes (user_id, photo_id);
```

Rules:
- The photo-service stores no name, e-mail, role or status of any user (ADR-0007, decision 3).
- `uploaded_at` is set on upload and kept on replacement (section 5.2).
- The photo ID never changes. Replacement changes `storage_key`, `content_type`, `size_bytes` and `updated_at`.
- Like counts are `COUNT(*)` on `photo_likes`. No cached counter in the MVP.
- A photo's likes exist only while the selected user is the same and the file is the same (owner decision Q9, section 5.2 and 5.3).

Migrations are versioned with `PRAGMA user_version`, as in user-service. SQLite settings follow user-service design section 4 (WAL, foreign keys on, busy timeout 5000 ms, `BEGIN IMMEDIATE` for writes, no slow work in a transaction).

## 4. Endpoints (summary; full schemas in the OpenAPI file)

| Method and path | Who | Success | Notes |
|-----------------|-----|---------|-------|
| `POST /api/v1/photos` | ADMIN | 201 Photo (admin view) | Body: `contentBase64`, `name` or `fileName` (when `name` is absent, the name is the base name of `fileName` without its extension, BR-22, section 5.9), optional `selectedUserId` (BR-1, BR-11, BR-13, BR-22; AC-1, AC-22, AC-23, AC-26). Metadata removed from JPEG and PNG (5.7). A missing, ADMIN or BLOCKED `selectedUserId`: 400 `NOT_SELECTABLE` on `selectedUserId` (OQ-120, OQ-082 b) |
| `GET /api/v1/photos` | USER, ADMIN | 200 `{items, nextCursor}` | Newest first, page size 10 fixed (BR-15, BR-16, AC-15). Optional `cursor` only. |
| `GET /api/v1/photos/{photoId}` | visible to caller | 200 Photo | View by role (section 4.1) |
| `GET /api/v1/photos/{photoId}/content` | visible to caller | 200 `{contentBase64, contentType}` | The only call that returns file content |
| `GET /api/v1/photos/{photoId}/neighbours` | visible to caller | 200 `{previous, next}` | Each is a Photo or `null` (BR-7, AC-6, AC-16) |
| `PATCH /api/v1/photos/{photoId}` | ADMIN uploader | 200 Photo | `name`, `selectedUserId` (string or `null`) (BR-12, BR-13, AC-14, AC-21). Changing or revoking the selected user deletes the likes (Q9). Empty body: 400 `NO_UPDATABLE_FIELD`. Empty or blank `name` (empty string, or blank as defined in 5.9): 400 `VALIDATION_FAILED` on `name`, detail `INVALID` (OQ-081 g). Missing or ADMIN `selectedUserId`: 400 `NOT_SELECTABLE` (OQ-120) |
| `PUT /api/v1/photos/{photoId}/file` | ADMIN uploader | 200 Photo | Body: `contentBase64`, optional `name`. Deletes the likes (Q9). Keeps the selected user, the place in the order and, when `name` is absent, the stored name (OQ-081 c; BR-24 as changed by Q9, AC-20). A `name` sent replaces the stored name (OQ-081 e, answer 2). An empty or `null` `name`: 400 `VALIDATION_FAILED` on `name`, detail `INVALID`, nothing changed (OQ-081 f) |
| `DELETE /api/v1/photos/{photoId}` | ADMIN uploader | 200 `{id, deleted: true}` | Deletes the row, its likes (BR-23) and the file (AC-19). A success without a body is 200 with JSON (owner decision Q7) |
| `PUT /api/v1/photos/{photoId}/likes/me` | selected USER | 201 first time, 200 if already liked; `{photoId, liked: true}` | Idempotent (BR-18, AC-8, AC-9) |
| `DELETE /api/v1/photos/{photoId}/likes/me` | selected USER | 200 `{photoId, liked: false}` | Removing an absent like is also 200 (BR-19, AC-10) |
| `GET /api/v1/photos/{photoId}/likes` | ADMIN uploader | 200 `{photoId, likeCount}` | BR-20 (count only) |
| `GET /api/v1/photo-likes?userId={uuid}` | ADMIN | 200 `{items, nextCursor}` | Items: `{photoId, name}` of photos the ADMIN uploaded that the user liked (AC-17) |
| `GET /api/v1/health` | none | 200 `{"status": "ok"}` | [ASSUMPTION, as in user-service] |

### 4.1 Photo representation

- USER view (the selected user): `id`, `name`, `contentType`, `sizeBytes`, `uploadedAt`, `selectedUserId`, `likedByMe`.
- ADMIN view (the uploader): the USER view fields, plus `uploadedByUserId` and `likeCount`. `likedByMe` is omitted.
- The list returns the same views. The content is not in lists.

### 4.2 Order and paging

- Order: `uploaded_at` descending, then `id` descending as the tie-breaker (BR-15).
- Page size: 10 (BR-16). No `limit` parameter in the MVP. [ASSUMPTION: the overview's convention of a `limit` query parameter (overview section 3.6) is not used, because REQ-002 fixes the page size.]
- Cursor: an opaque, URL-safe string that encodes `(uploaded_at, id)` of the last item of the page. The query is `WHERE (uploaded_at, id) < (:t, :id)`, so new uploads do not shift earlier pages. `nextCursor` is `null` on the last page. An invalid cursor is 400 `VALIDATION_FAILED` on field `cursor`.
- Neighbours: `previous` is the photo before the given one in the caller's order (newer), `next` is the photo after it (older). Both are computed in the caller's visible set only, and never wrap (BR-17, AC-16).
- Direction (OQ-121, owner decision 2026-12-15): the order is newest first, so "next" moves to OLDER photos, in the one-photo view and in the list. The list's `nextCursor` leads to the older photos on the next page.

## 5. Flows

### 5.1 Upload (AC-1, AC-12, AC-13, AC-22, AC-23)

1. Authenticate (section 6). No token: 401. USER role: 403, before the body is read.
2. Check the body size, then parse the JSON object. A request body above 14,000,000 bytes is refused first, with 400 `VALIDATION_FAILED` and detail `FILE_TOO_LARGE` on `contentBase64`, before the JSON is parsed and before any field is checked. This applies even when the decoded file is within 10,000,000 bytes (BR-27, AC-29; 5.9). Name (BR-22; owner decisions 2026-12-10 and 2026-12-14; full rules in 5.9):
   - Check the text of `name` and `fileName` for refused characters (lone surrogate, control character): 400 `VALIDATION_FAILED` on that field, detail `INVALID`.
   - `name` is a string: it is the name. When `fileName` is also sent and is not a string, is blank, or has a refused character, the request is 400 `VALIDATION_FAILED` on `fileName`, even though `name` is valid.
   - `name` is null: 400 `VALIDATION_FAILED` on `name`, detail `INVALID`. `fileName` is not used as a fallback (owner decision 2026-12-14, OQ-081 e, answer 1; the same on `PATCH` and on the replacement).
   - `name` is absent: the name is the base name of `fileName` (the part after the last `/` or `\`), without its extension (from the last dot of the base name). A `fileName` that is not a string is 400 `VALIDATION_FAILED` on `fileName` (owner decision 2026-12-14, OQ-081 e, answer 1).
   - Spaces (U+0020) at the start and end are removed from `name`, and from the name taken from `fileName` (OQ-122, owner decision 2026-12-15; other whitespace characters are kept), then truncated to 128 characters. Neither field present, or an empty result: 400 `VALIDATION_FAILED` on `name`, detail `REQUIRED` (AC-23). A blank `name` gives this same answer even when `fileName` is valid, with no fallback to `fileName` (owner decision 2026-12-14, OQ-081 e, answer 1). A result longer than 128 characters is truncated (AC-26); it is never refused for its length.
   - Check `contentBase64` (present, a string). An encoded length above 13,333,336 characters is 400 `FILE_TOO_LARGE` on `contentBase64`. The contract sets no `maxLength` on `contentBase64` (contract 1.0.4, OQ-119, owner decision 2026-12-15), so the schema does not refuse a long encoded text and this application check gives the answer. Other failures: 400 `VALIDATION_FAILED` (section 5.9 for the body limits).
   - The name rule above is the upload rule. The replacement (`PUT .../file`) has its own rule for an empty `name` (5.2 step 2): `INVALID`, not `REQUIRED` (OQ-081 f, owner decision 2026-12-15).
3. Decode the base64. Check the magic bytes (JPEG or PNG) and the size (at most 10,000,000 bytes, on the uploaded bytes). Failures: 400 `UNSUPPORTED_FILE_FORMAT` or `FILE_TOO_LARGE` on `contentBase64` (ADR-0008, decision 4).
4. If the file is a JPEG, remove its metadata (section 5.7). If the JPEG cannot be parsed to the end, refuse with 400 `UNSUPPORTED_FILE_FORMAT` on `contentBase64` (owner decision 2026-12-01, section 5.7). If the file is a PNG, remove its metadata chunks and refuse a damaged PNG with 400 `UNSUPPORTED_FILE_FORMAT` on `contentBase64` (owner decision 2026-12-01, section 5.7).
5. If `selectedUserId` is present: call `GET /api/v1/users/{selectedUserId}` with the ADMIN's token. A missing account (404), an account whose `role` is ADMIN, or an account whose `accountStatus` is BLOCKED cannot be selected: 400 `NOT_SELECTABLE` on `selectedUserId` (AC-13, OQ-120, owner decision 2026-12-15; BLOCKED: OQ-082 b, owner decision 2026-12-15, the same refusal as AC-13 of REQ-002). A user-service failure gives 503 (section 6).
6. Write the file (ADR-0008, decision 2). `size_bytes` is the uploaded size from step 3, before the metadata removal of step 4 (OQ-151); the length of the stored file is not recorded as `size_bytes`. Insert the row in `BEGIN IMMEDIATE`. Commit. Return 201 with the ADMIN view.
7. Nothing is written if steps 1 to 5 fail (AC-12, AC-13, AC-29; the body-size refusal of step 2 is BR-27).

### 5.2 Replacement (AC-20; owner decision Q9)

1. Authenticate; the caller must be the uploader (403 otherwise).
2. Validate the new content (400 and nothing changed, AC-20). The body size is checked first, as in 5.1 step 2: a request body above 14,000,000 bytes gets 400 `FILE_TOO_LARGE` on `contentBase64`, even when the decoded file is within 10,000,000 bytes (BR-27, AC-29; 5.9). Then `contentBase64` as in 5.1 step 2 (no `maxLength` in the contract; the encoded-length check is the application's `FILE_TOO_LARGE`, OQ-119), and 5.1 steps 3 and 4. The `name` is optional. When `name` is absent, the stored name is kept; the name of the new file is never used (OQ-081 c, owner decision 2026-12-14). When `name` is sent, it is checked, has the spaces (U+0020) at its start and end removed, and is truncated to 128 as in 5.9 (OQ-122, OQ-081 e, answer 3), and a valid `name` replaces the stored name (OQ-081 e, answer 2). An empty `name` is refused with 400 `VALIDATION_FAILED` on `name`, detail `INVALID`, the same as on `PATCH`; this includes a blank `name` (empty after the spaces (U+0020) are removed) and `name: null` (owner decision 2026-12-15, OQ-081 f, closed; not `REQUIRED` as on upload). A refused request changes nothing. EXIF is removed from a new JPEG.
3. Write the new file under a new random name, with `fsync`. In one short transaction: update the row's `storage_key`, `content_type`, `size_bytes` (the uploaded size of the new file, before metadata removal; OQ-151), `updated_at`, `name` (only when `name` is sent), and **delete all rows of `photo_likes` for the photo**. Commit, then delete the old file (ADR-0008, decision 2).
4. The selected user, `uploaded_at`, the stored name when `name` is absent, and the place in the order are kept. The likes are not kept, because the owner decided that a replaced photo starts without likes (Q9). This changes REQ-002 BR-24 as written in round 3 ("replacing keeps likes"); the BA must update BR-24 (section 10).
5. A refused file leaves the photo and its likes unchanged.

### 5.3 Change and revocation of the selected user (AC-14, AC-21; owner decision Q9)

1. `PATCH` with `selectedUserId` set to another USER account, or to `null`. The new selected user is checked as in 5.1 step 5, so a missing or ADMIN account gives 400 `NOT_SELECTABLE` on `selectedUserId` (OQ-120). `null` means no selected user (BR-13, AC-22). [ASSUMPTION, OQ-082 a: revocation is the same as removing the selected user. The owner's Q9 names "changed" and "revoked" as two events; the BA must confirm that they are the same action.]
2. When the selected user is changed, or access is revoked, **all likes on the photo are deleted** in the same transaction (owner decision Q9). Only the selected user can like a photo, so this deletes the previous selected user's likes.
3. The previous selected user cannot view or like the photo from the next request (AC-14, AC-21, through the 403 rule). The uploader still sees it (BR-21).
4. `uploaded_at` is not changed, so the place in the order does not move [PROPOSAL, OQ-069 order, not answered by the owner].
5. Setting the same selected user again changes nothing and deletes no likes [PROPOSAL: a change means a different value].

### 5.4 Deletion (AC-19)

One transaction deletes the row and its likes (BR-23). After the commit, the file is deleted. The photo is no longer in any list or neighbour set (AC-19).

### 5.5 Listing and one-at-a-time view (AC-4, AC-5, AC-6, AC-15, AC-16)

- The list and the neighbours use the keyset query of section 4.2. Both use the same visibility rule: for a USER, `selected_user_id = caller`; for an ADMIN, `uploaded_by_user_id = caller`.
- Neighbours are two indexed lookups, one before and one after the given photo in the same order.

### 5.6 Likes (AC-7 to AC-11)

- `PUT` inserts the like with `INSERT ... ON CONFLICT DO NOTHING`, so a repeated like is not recorded twice (BR-18). The response is 201 when a row was inserted and 200 when it already existed.
- The selected user is checked by the same visibility rule. A BLOCKED selected user gets 401 from the token check, before any write (AC-11).
- `DELETE` removes the row if present. The response is 200 either way.

### 5.7 Metadata removal from JPEG and PNG files (owner decision Q13, 2026-12-01; final methods confirmed by the owner, 2026-12-01)

Scope: every uploaded JPEG and every uploaded PNG (replacements included). The owner decided that all metadata is removed from PNG files, the same as from JPEG. The rule is applied after the magic-byte and size checks and before the file is written. The removal changes only the file structure; image data is never re-encoded.

**JPEG method (owner decision Q13, 2026-12-01; final).** Byte-level, no re-encoding. The stored file keeps only the JFIF header, the ICC colour profile and the image data:
1. Parse the JPEG as a sequence of marker segments from the start-of-image marker (`FF D8`) to the end-of-image marker (`FF D9`). A segment is a marker (`FF xx`) followed, except for `FF D8`, `FF D9`, the restart markers `FF D0` to `FF D7` and fill bytes, by a two-byte length that counts the length bytes and the payload. The entropy-coded scan data after each start-of-scan marker (`FF DA`) runs up to the next marker that is not a restart marker or a stuffed `FF 00`.
2. Remove the metadata segments: every application segment `APP1` to `APP15` (`FF E1` to `FF EF`) except the two kept in step 3, and every comment segment (`FF FE`). This removes the EXIF segment (APP1 with `Exif` and two zero bytes, including the GPS IFD and the embedded thumbnail), the XMP segments (APP1 with the XMP identifier, including extended XMP), the IPTC and Photoshop data (APP13), and every other application segment, including APP14 (Adobe).
3. Keep two application segments: APP0 with the identifier `JFIF` followed by a zero byte (the JFIF header), and every APP2 segment with the identifier `ICC_PROFILE` followed by a zero byte (the ICC colour profile, which may be split over several segments). An APP0 with the identifier `JFXX` is an extension of the JFIF header that carries a thumbnail; it is removed.
4. Copy every other segment byte for byte: the frame header, the quantization and Huffman tables, the restart interval and the scan data.
5. Bytes after the end-of-image marker are not copied. They are not image data, and the owner decided that all metadata is removed.
6. The output is the stored file. Its length is not `size_bytes`: `size_bytes` is the uploaded size (5.1 step 3; OQ-151). The stored file is never larger than the uploaded file.

**PNG method (owner decision 2026-12-01; final).** Byte-level, no re-encoding:
1. Check the 8-byte signature. Parse the chunks in order (length, type, data, CRC-32). A bad CRC, a truncated chunk, a missing `IHDR` or `IEND`, an unknown critical chunk (uppercase first letter, not in the list below), or bytes after `IEND` mean the file is damaged: refuse with 400 `UNSUPPORTED_FILE_FORMAT` on `contentBase64`. Nothing is stored.
2. Keep these chunks, copied byte for byte with their CRC: `IHDR`, `PLTE`, `IDAT`, `IEND` (structure and pixels), `tRNS` (transparency), and the colour chunks `gAMA`, `cHRM`, `sRGB`, `iCCP`, `sBIT`. The colour chunks are kept for the same reason as the JPEG ICC profile in step 3 of the JPEG method: they change how the pixels are shown, not what metadata the file carries.
3. Drop every other chunk. This includes the text chunks `tEXt`, `zTXt` and `iTXt`, `eXIf`, `tIME`, `pHYs`, `bKGD`, `hIST`, `sPLT`, and every private or unknown ancillary chunk.
4. The output is the stored file. Its length is not `size_bytes`: `size_bytes` is the uploaded size (5.1 step 3; OQ-151). The stored file is never larger than the uploaded file.

**Damaged file (owner decision 2026-12-01, both formats).** A JPEG or PNG that cannot be parsed to the end is refused with 400 `UNSUPPORTED_FILE_FORMAT` on `contentBase64`, and nothing is stored. For JPEG this means a segment whose length runs past the end of the file, a missing start-of-image, start-of-frame, start-of-scan or end-of-image marker, or a marker that is not valid at its position. For PNG the rules are in step 1 of the PNG method.

Effects:
- The EXIF orientation tag is removed with EXIF. An image that relies on that tag may display in another orientation. This is accepted with Q13 (ADR-0008 consequences).
- Removing the APP14 (Adobe) segment can change the colours shown for a JPEG written by an Adobe application, because the segment can carry the colour transform flag. This is a known effect (ADR-0008 consequences).
- The check for a refused file is on the uploaded bytes (10,000,000 bytes, OQ-068); the stored file can be smaller, but `size_bytes` is the uploaded size either way (OQ-151).

### 5.8 Stale user references (ADR-0011, decision 6)

When `user-service` deletes a user, `photo-service` is not told. A photo whose `selected_user_id` is the deleted account keeps that stale ID. The deleted account's likes stay in the like counts until the photo is changed or deleted. An ADMIN can change the selection to another user or to `null`. Replacing the file or changing the selection clears the likes (section 5.2, 5.3).

### 5.9 Photo name rules and request body size

Name rules (BR-22, AC-23, AC-26, AC-28; owner decisions 2026-12-10, 2026-12-14 and 2026-12-15, OQ-122):

1. **Text.** `name` and `fileName` are strings. A string that contains a lone UTF-16 surrogate, or a control character (U+0000 to U+001F, U+007F), is refused with 400 `VALIDATION_FAILED` on that field, detail `INVALID`. Nothing is stored. This applies to `name` on upload, `PATCH` and the replacement, and to `fileName` on upload.
2. **`name` present and valid, `fileName` invalid.** When `name` is sent and `fileName` is not a string, is blank, or contains a refused character, the request is refused with 400 `VALIDATION_FAILED` on `fileName`, even though `name` is valid. A valid `name` takes precedence over `fileName` for the name; it does not make an invalid `fileName` acceptable. A blank `name` is REQUIRED on `name` (400 `VALIDATION_FAILED`, detail `REQUIRED`) on upload, with no fallback to a valid `fileName` (owner decision 2026-12-14, OQ-081 e, answer 1). On `PATCH` and on the replacement the same blank `name` is `INVALID` (rule 3 and 5.9 "Empty name on `PATCH`", OQ-081 f and g).
3. **`name` absent.** The name is the base name of `fileName`:
   - take the part after the last `/` or `\` (both separate path segments; the path before it is dropped);
   - remove the extension: the part from the last dot of that base name onwards, including the dot;
   - remove the spaces (U+0020) at the start and end; truncate to 128 characters.
   A `fileName` that is not a string, with `name` absent, is 400 `VALIDATION_FAILED` on `fileName` (OQ-081 e, answer 1). An empty result is 400 `VALIDATION_FAILED` on `name`, detail `REQUIRED`. Examples:

   | `fileName` | Name |
   |------------|------|
   | `dir.v2/photo.jpg` | `photo` |
   | `C:\photos.v2\beach.png` | `beach` |
   | `holiday/beach` | `beach` (no extension to remove) |
   | `""` (empty string, `name` absent) | `REQUIRED` on `name` (empty base name; the name rule applies first, owner decision 2026-12-14, OQ-081 d) |
   | `dir/` | `REQUIRED` on `name` (empty base name) |
   | `///` | `REQUIRED` on `name` (empty base name) |
   | `dir.v2/.jpg` | `REQUIRED` on `name` (the base name is `.jpg`; removing from its last dot leaves nothing) |

4. **`name` null.** `name: null` is refused with 400 `VALIDATION_FAILED` on `name`, detail `INVALID`, even when `fileName` is valid, on upload, on `PATCH` and on the replacement. `fileName` is not used as a fallback (owner decision 2026-12-14, OQ-081 e, answer 1). BR-22 (k) in the requirement still carries its ASSUMPTION tag; the BA must update it (section 10).
5. **Storage.** The name is never used as a path on disk. Files are stored under random storage keys (ADR-0008, decision 2; section 3).

Other name rules:
- **Trimming and blank values (OQ-122, BR-22 (m), owner decision 2026-12-15; revision 11).** Spaces (U+0020) at the start and end are removed; other whitespace characters are kept. This applies to `name` on upload, `PATCH` and the replacement, and to the name taken from `fileName`. A **blank** value is a value that is empty after removing U+0020 spaces only. A value made only of U+00A0 (no-break space), U+3000 (ideographic space) or any other character that is not U+0020 is not blank: it is accepted. Tab (U+0009) and the other control characters (U+0000 to U+001F, U+007F) are not removed; they are refused as `INVALID` by rule 1. Order: rule 1 runs first on the raw text; then the removal of U+0020 spaces at the start and end; then the blank check (rule 2, rule 3 or the `PATCH` rule below); then the 128-character truncation.
- **Empty name on `PATCH` and on the replacement (OQ-081 g and OQ-081 f, owner decisions 2026-12-15).** `PATCH` with `name` an empty string, or a blank name, gives 400 `VALIDATION_FAILED` on `name`, detail `INVALID`. The replacement (`PUT .../file`) with `name` an empty string, or blank, gives the same answer. These are the writes where an empty name is `INVALID`. Upload with an empty name stays `REQUIRED` (rule 3; 5.1 step 2).
- A name longer than 128 characters is truncated to 128 characters. It is never refused for its length. The truncation applies to the upload (5.1 step 2), to `PATCH` (`name`) and to the optional `name` of the replacement (5.2). The encoded `contentBase64` is not truncated and not refused by the schema; a longer one gets `FILE_TOO_LARGE` from the application (OQ-119, owner decision 2026-12-15). The truncation on `PATCH` and on the replacement is owner decision 2026-12-14 (OQ-081 e, answer 3); the upload truncation is owner decision 2026-12-10.
- The client sends the file name in the optional upload request field `fileName` (added in revision 4). The extension is removed as in rule 3, so `name` on upload takes its value from `fileName` only when `name` is absent.
- The replacement (`PUT .../file`) has no `fileName` field. When `name` is absent, the stored name is kept; the name of the new file is never used (OQ-081 c, owner decision 2026-12-14; section 5.2 step 2). When `name` is sent and valid, it becomes the photo name (BR-22 (h); owner answer 2026-12-14, OQ-081 e, answer 2). An empty, blank or `null` `name` on the replacement is refused with 400 `VALIDATION_FAILED` on `name`, detail `INVALID`, and nothing changes (OQ-081 f, owner decision 2026-12-15).

Request body size:
- Application limit (BR-27, AC-29; ADR-0008, decision 3; owner decision 2026-12-15): the whole request body is limited to 14,000,000 bytes, on upload and on replacement. A body larger than 14,000,000 bytes gets 400 `VALIDATION_FAILED` with detail `FILE_TOO_LARGE` on `contentBase64`. A body of exactly 14,000,000 bytes is not refused by this rule. The size of the received bytes is checked before the JSON is parsed, so the check comes before any field check and before the base64 is decoded. The refusal happens whatever the decoded size: a body above 14,000,000 bytes is refused even when the decoded file is within 10,000,000 bytes (AC-29). Nothing is stored or changed.
- Relation to the decoded limit (BR-11, AC-12): the two checks are separate. The 14,000,000-byte body limit is measured on the request body, including the JSON overhead and the other fields. The 10,000,000-byte limit is measured on the decoded file after the base64 is decoded (5.1 step 3). The encoded-length check of 5.1 step 2 (13,333,336 characters) applies to a body that is within 14,000,000 bytes. A body within 14,000,000 bytes whose `contentBase64` is longer than 13,333,336 characters gets the same 400 `FILE_TOO_LARGE` on `contentBase64` from the application. Both refusals give the same answer, so the client sees one code for a file that is too large.
- Encoded length: 13,333,336 characters is the base64 length of 10,000,000 bytes. A longer `contentBase64` gets 400 `FILE_TOO_LARGE` (5.1 step 2). The decoded size limit is in 5.1 step 3.
- Transport: the Waitress body limit (`max_request_body_size`) is the single ceiling of 16 MiB, 16,777,216 bytes (owner decision 2026-12-10; ADR-0005 requires it above the application limit). This is the implemented value, and it is the value recorded here. The 20,000,000-byte PROPOSAL of revision 4 is withdrawn. Every body below 16,777,216 bytes reaches the application, and the application's answers (400 `FILE_TOO_LARGE` for a body above 14,000,000 bytes, and the JSON 400s) apply. The value is a constant in the server code, not an environment setting, as in user-service.
- Known exception (owner decision 2026-12-15, to BR-27 and AC-29): a body at or above 16,777,216 bytes is refused by Waitress with its own plain-text 413 before the application runs. The application never sees it, so it gives no 400 `FILE_TOO_LARGE` for that body. The 413 is not an application response, is not in the API error format, and is not one of the confirmed status codes (OQ-037). The contract states it as a known exception (contract 1.0.6); no path has a 413 response.
- BR-27 and the Waitress limit: BR-27 and AC-29 say every body above 14,000,000 bytes is refused with 400 `FILE_TOO_LARGE`. The 400 of this section applies to every body below 16,777,216 bytes. A body at or above 16,777,216 bytes gets the plain-text 413 of the transport ceiling instead. This is a known exception to BR-27 and AC-29, accepted by the owner on 2026-12-15 (section 10). The BA records the exception in REQ-002 BR-27 and AC-29. Waitress has no disable value, so a finite ceiling always has this case.

## 6. Token validation and dependencies

- Each protected request calls `GET /api/v1/users/me` on `user-service` with the same `Authorization` header. The result rules, timeouts and retry are in the overview, section 4.
- A 200 with `accountStatus` other than `ACTIVE` is a 401. `role` and `id` are used; no other field is stored.
- The selection check (5.1 step 5) calls `GET /api/v1/users/{userId}` with the ADMIN's token, under the same timeouts and retry rule.
- `photo-service` calls no other service.

## 7. Configuration

| Variable | Purpose | Default |
|----------|---------|---------|
| `PHOTO_SERVICE_DB_PATH` | SQLite file | `./data/photo-service.sqlite3` |
| `PHOTO_STORAGE_DIR` | Photo files (mode 0700) | `./data/photos` |
| `USER_SERVICE_BASE_URL` | user-service base URL | `http://127.0.0.1:8001` |
| `USER_SERVICE_CONNECT_TIMEOUT_S`, `USER_SERVICE_TIMEOUT_S` | Timeouts | `1`, `3` |
| `PHOTO_UPLOAD_WORKERS` | Bounded pool for upload and replacement (ADR-0008, decision 6) | `2` |
| `HOST`, `PORT`, `LOG_LEVEL`, `SQLITE_BUSY_TIMEOUT_MS` | As user-service | `127.0.0.1`, `8002`, `INFO`, `5000` |

The Waitress body limit is a constant in the server code, not an environment setting (section 5.9).

Start-up: create the storage directory with mode 0700 if missing; open the database; apply migrations; run the orphan-file sweep (ADR-0008, decision 2). Refuse to start if the storage directory is not writable.

## 8. Error codes

Common codes (overview section 3.5): `VALIDATION_FAILED`, `AUTHENTICATION_REQUIRED`, `AUTHENTICATION_FAILED`, `ACCESS_DENIED`, `NOT_FOUND`, `METHOD_NOT_ALLOWED`, `UNSUPPORTED_MEDIA_TYPE`, `SERVICE_UNAVAILABLE`, `INTERNAL_ERROR`.

New codes (in the OpenAPI `Error.code` enum): `PHOTO_NOT_FOUND` (404).

Detail codes (in `details[].code`): `REQUIRED`, `INVALID`, `TOO_LONG`, `UNSUPPORTED_FILE_FORMAT`, `FILE_TOO_LARGE`, `NOT_SELECTABLE`, `NO_UPDATABLE_FIELD`. `TOO_LONG` is not returned in revision 4, because names are truncated (5.9); it stays in the enum until the owner decides to remove it.

Status codes used: 200, 201, 400, 401, 403, 404, 415, 503 (overview section 3.4). A refused upload is 400 (owner decision Q3).

## 9. Traceability

| REQ-002 item | Design element |
|--------------|----------------|
| BR-1 upload by ADMIN | 4, 5.1 |
| BR-2 only ADMIN uploads | 2, 5.1 step 1 |
| BR-3, BR-4 visibility to uploader and selected user; other ADMIN not | 2, 4.2, 5.5 |
| BR-5, BR-13, BR-14 one selected user, change before and after upload, USER only | 3 (`selected_user_id`), 5.1 step 5, 5.3 |
| BR-6, BR-7, BR-8 list and one-at-a-time view | 4, 4.2, 5.5 |
| BR-9, BR-10 like, BLOCKED | 2, 5.6, section 6 |
| BR-11 format and size | 5.1 steps 2 and 3, 5.9, ADR-0008 |
| BR-27, AC-29 request body above 14,000,000 bytes: 400 `FILE_TOO_LARGE` on `contentBase64`, nothing changed, even when the decoded file is within 10,000,000 bytes (AC-12 is the decoded limit) | 5.1 step 2, 5.2 step 2, 5.9 (request body size). Waitress ceiling: section 10 |
| BR-12 delete, replace, revoke | 4, 5.2, 5.3, 5.4 |
| BR-15 to BR-17 order, page size 10, no wrap | 4.2 |
| BR-18, BR-19 like once, remove | 3 (`photo_likes` key), 5.6 |
| BR-20 ADMIN sees like count and liked photo names | 4 (`/likes`, `/photo-likes`) |
| BR-21 revocation keeps the photo for the uploader | 5.3 |
| BR-22 name from the file name without its extension, required, truncated to 128 (owner decision 2026-12-14: `fileName` base name rule, refused characters, `name: null` refused, no path use; replacement keeps the stored name when `name` is absent; a replacement with a valid `name` takes it, OQ-081 e answer 2) | 5.1 step 2, 5.2 step 2, 5.9 rules 1 to 5 |
| AC-26 truncation to 128 characters; AC-23 no name gives 400 | 5.1 step 2, 5.9 |
| BR-23 delete removes likes | 5.4 |
| BR-24 replacement (round 3: keeps likes) | 5.2. **Changed by owner decision Q9: replacement deletes the likes.** BA to update BR-24 |
| Q9 likes deleted on change, revocation, replacement | 5.2, 5.3 |
| Q13 metadata removal from JPEG (EXIF) and PNG (metadata chunks); damaged file refused | 5.1 step 4, 5.7 |

## 10. Open items and assumptions

| ID | Item | Design choice | Owner or BA |
|----|------|---------------|-------------|
| OQ-048 | Storage and owner | Answered: ADR-0007 and ADR-0008 accepted (2026-12-01) | Closed |
| OQ-083 | Refused-upload code | Answered by owner Q3: 400 with detail codes | Closed |
| Q2 | Upload format | Answered by owner Q2: JSON with base64 | Closed |
| Q9 | Likes on change, revocation, replacement, deletion | Answered: all likes on the photo deleted on change, revocation or replacement; deleted with the photo | Closed (REQ-002 BR-24 to be updated by BA) |
| Q13 | EXIF in JPEG | Answered: EXIF removed from every uploaded JPEG (5.7) | Closed for EXIF |
| OQ-081 a | Photo name source and mechanism | Closed by owner decision 2026-12-14 (5.9, rules 1 to 5): the name is the file name without its extension (BR-22), sent in the optional request field `fileName`; `name` takes precedence when it is valid; a valid `name` does not excuse an invalid `fileName`; `name: null` is refused; the name is never a path on disk | Closed (decided 2026-12-14). BA to record in REQ-002 BR-22 |
| OQ-081 d | `fileName` is `""` and `name` is absent | Closed by owner decision 2026-12-14: `400 VALIDATION_FAILED` on `name`, code `REQUIRED` (5.9 rule 3). The name rule applies first. The contract's `fileName` keeps `minLength: 1` (schema unchanged, see the schema row below); the contract descriptions state the precedence, so the field reported is `name` | Closed (2026-12-14). BA to record in REQ-002 BR-22 (e) |
| OQ-081 e | Points the owner decision 2026-12-14 did not state | Owner answers 2026-12-14. Answer 1: the three points as written, (a) `name` absent and `fileName` not a string: 400 `VALIDATION_FAILED` on `fileName`; (b) `name` blank after trimming, with a valid `fileName`: 400 `REQUIRED` on `name`, no fallback to `fileName`; (c) `name: null` on `PATCH` and on the replacement: 400 `INVALID` on `name`. Answer 2: a replacement with a valid `name` takes that name (BR-22 (h)). Answer 3: `name` is truncated to 128 characters on `PATCH` and on the replacement, not refused (5.9). Sections 5.1, 5.2 and 5.9 state these as owner decisions | Closed (2026-12-14). BA to update BR-22 (h) to (k) from DERIVED or ASSUMPTION to owner-stated |
| Schema `minLength` on `name` and `fileName` | Closed by owner approval 2026-12-15 (option A). Contract 1.0.3 removes `minLength: 1` on the request fields `name` (upload, `PATCH`, replacement) and `fileName` (upload). The response field `PhotoBase.name` keeps `minLength: 1`. An empty value now reaches the rules of 5.9, so an empty `name` or `fileName` gives `REQUIRED` on `name` (BR-22 (e)) | Closed (2026-12-15) |
| OQ-081 g | `PATCH` with an empty `name` (not null) | Closed by owner decision 2026-12-15: `400 VALIDATION_FAILED` on `name`, detail `INVALID` (5.9, "Empty name on `PATCH`"). Upload with an empty name stays `REQUIRED`. The owner's decision names the empty string; the design also applies it to a blank name (5.9), which follows from OQ-122. Contract 1.0.3 PATCH description and 400 response | Closed (2026-12-15). BA to record in REQ-002 BR-22 |
| OQ-081 f | Replacement (`PUT .../file`) with an empty `name` | Closed by owner decision 2026-12-15: an empty `name` (an empty string, or a blank name as defined in 5.9) and `name: null` give `400 VALIDATION_FAILED` on `name`, detail `INVALID`, the same as `PATCH`; a refused request changes nothing (5.2 step 2, 5.9 "Empty name on `PATCH` and on the replacement"). Upload keeps `REQUIRED`. Contract 1.0.4 replacement description and 400 response | Closed (2026-12-15) |
| OQ-119 | The decoded-file size limit (BR-11) and the contract's size check | Closed 2026-12-15 (design answer): the encoded length of `contentBase64` above 13,333,336 characters is `400 FILE_TOO_LARGE` on `contentBase64` (5.1 step 2). The decoded bytes are checked against 10,000,000 after decoding, on the uploaded bytes, before metadata removal (5.1 step 3, 5.7). The open part is the contract's `maxLength: 13333336` on `contentBase64`: see OQ-119 (contract) below | Closed (design, 2026-12-15) |
| OQ-119 (contract) | `maxLength: 13333336` on `contentBase64` (upload and replacement) | Closed by owner decision 2026-12-15: option (b). The `maxLength` is removed from the upload and replacement request schemas (contract 1.0.4), so the schema does not refuse a long encoded text; the application gives `400 VALIDATION_FAILED` with detail `FILE_TOO_LARGE` on `contentBase64` (5.1 step 2, 5.9). The 14,000,000-byte body limit still applies (5.9). `FILE_TOO_LARGE` is in the contract's detail-code enum | Closed (2026-12-15) |
| OQ-120 | HTTP and error code for a refused selection | Closed 2026-12-15 (owner): `400 NOT_SELECTABLE` on `selectedUserId` for a selection that is missing or an ADMIN account (5.1 step 5, 5.3 step 1; contract 1.0.3). The BLOCKED case is not part of this closure (see OQ-082 b) | Closed (2026-12-15) |
| OQ-121 | Direction of `next` and `previous` in the one-photo view | Closed 2026-12-15 (owner): `next` is the older photo and `previous` the newer one (4.2, 5.5). The list's `nextCursor` also leads to older photos (4.2). Contract 1.0.3 list description | Closed (2026-12-15). BA to record in REQ-002 BR-7, BR-15, AC-6 |
| OQ-122 | Leading and trailing spaces in a name | Closed 2026-12-15 (owner). Clarified 2026-12-15 (owner decision, BR-22 (m), revision 11): spaces (U+0020) at the start and end are removed from `name` on upload, `PATCH` and the replacement, and from the name taken from `fileName`, before the blank check and the truncation; other whitespace characters (for example U+00A0, U+3000) are kept. A blank name is one that is empty after removing U+0020 spaces only; a name made only of U+00A0 is not blank. Upload gives REQUIRED on `name` for a blank name; `PATCH` and the replacement give INVALID on `name` (5.9, "Trimming and blank values"; contract 1.0.3, clarified in 1.0.8) | Closed (2026-12-15). Clarification approved by the owner (2026-12-15). BA to record in REQ-002 BR-22 (m) |
| OQ-123 | A USER calling an admin-only action | Closed 2026-12-15 (owner): `403 ACCESS_DENIED`, nothing changed (section 2 notes; contract 1.0.3, Forbidden response) | Closed (2026-12-15). BA to record in REQ-002 AC-18 |
| OQ-125 | Is `sizeBytes` the stored or the uploaded size; is the 10,000,000-byte limit checked before or after metadata removal | Closed 2026-12-15. Order of checks (owner decision 2026-12-15, OQ-125 round 13): the 10,000,000-byte limit is checked on the uploaded bytes before the metadata removal (5.1 step 3, 5.7); a file over the limit is refused even if it would be within the limit after removal. `sizeBytes` part closed by OQ-151 (owner decision 2026-12-15, REQ-002 BR-11): `sizeBytes` is the size of the uploaded file, before metadata removal, on upload and on replacement (5.1 steps 3 and 6, 5.2 step 3, 5.7, section 3). Revision 10 replaces the earlier design answer, which used the stored size | Closed (2026-12-15). REQ-002 BR-11 records the sizeBytes rule (OQ-151, round 14). BR-25 and AC-24 do not mention `sizeBytes`; no BA change is pending for them |
| OQ-081 b | Name maximum length | 128 characters; a longer name is truncated, not refused (BR-22, AC-26). Upload: owner decision 2026-12-10. `PATCH` and replacement: owner answer 2026-12-14 (OQ-081 e, answer 3) | Closed (2026-12-14). BA to record |
| Name of a replacement (AC-28 vs contract) | Closed 2026-12-14 (with OQ-081 c and OQ-081 e, answer 2). Owner-stated: a replacement without `name` keeps the stored name, and the new file's name is never used. Owner-stated: a replacement with a valid `name` takes that name (BR-22 (h)). `PUT .../file` (5.2, 5.9) and the contract follow this. REQ-002 BR-22 and AC-28 describe the replacement name differently and must be updated by the BA | BA updates BR-22 and AC-28 (text) | Closed (design); BA to update REQ-002 |
| Body above the Waitress limit | Closed (owner decision 2026-12-15): known exception to BR-27 and AC-29. A body at or above the Waitress ceiling (16 MiB, 16,777,216 bytes; 5.9) gets Waitress's plain-text 413 before the application runs. It is not an application response, not in the API error format, and not a confirmed status code. The owner chose option (a) of the earlier list: the 413 stands as a stated exception. No ADR change is needed, because ADR-0005's rule (transport limit above the application limit) still holds. The contract states the exception (contract 1.0.6); the BA records it in REQ-002 BR-27 and AC-29 | Owner decision 2026-12-15 | Closed (2026-12-15) |
| Waitress limit value | Closed (owner decision 2026-12-15, architect record): the single ceiling value is the implemented 16 MiB (16,777,216 bytes), which is code constant `MAX_REQUEST_BODY_BYTES` in `services/photo-service/app/server.py`. It is above 14,000,000 bytes; the ceiling is 16 MiB (16,777,216 bytes), and a body at or above 16,777,216 bytes is refused by Waitress with its own plain-text 413. The 20,000,000-byte PROPOSAL is withdrawn. 5.9 is updated; the code is unchanged | Owner decision 2026-12-15 | Closed (2026-12-15) |
| BR-27, AC-29 (body limit) | REQ-002 BR-27 and AC-29 (approved 2026-12-15) are reflected in 5.1 steps 2 and 7, 5.2 step 2, 5.9 (request body size), section 9, section 11 and contract 1.0.6. The 14,000,000-byte rule applies to every body below 16,777,216 bytes; the Waitress ceiling is the known exception (row above, closed 2026-12-15) | Architect (revision 9) | Closed for the design text; the BA records the exception in REQ-002 |
| OQ-081 c | Does a replacement keep the name | Closed 2026-12-14. Owner-stated: the stored name is kept when `name` is absent; the new file's name is never used. A `name` that is sent is checked and truncated, and when valid it becomes the photo name (5.2, 5.9; OQ-081 e, answer 2). BA to record in REQ-002 BR-22 and AC-28 | Closed (2026-12-14). BA to record |
| OQ-116 | How the file name reaches the service (QA review C2-1) | Closed 2026-12-14 (owner). Design answer: the optional upload request field `fileName` (contract 1.0.1, 5.1 step 2, 5.9) | Closed. BA to record in REQ-002 |
| OQ-117 | Replacement without a file name: keep the name or refuse (QA review C2-2) | Closed 2026-12-14 (owner): the stored name is kept (5.2 step 2, 5.9) | Closed. BA to record in REQ-002 AC-28 |
| OQ-082 a | Is revocation the same as removing the selected user | Yes [ASSUMPTION]. The owner's Q9 names both; to be confirmed | BA (open) |
| OQ-082 b | Selecting a BLOCKED USER | Closed by owner decision 2026-12-15: a BLOCKED user cannot be selected. Upload and `PATCH` with such a `selectedUserId` give `400 NOT_SELECTABLE` on `selectedUserId`, the same as AC-13 of REQ-002 (5.1 step 5, 5.3 step 1; contract 1.0.4). The earlier conflict with REQ-002 is resolved in the design; the BA still records it in REQ-002 BR-13 and AC-13 wording | Closed (2026-12-15); BA to record |
| OQ-069 order | Place in the order after change, revocation or replacement | Order kept [PROPOSAL]. Not answered by the owner | Owner or BA (open) |
| Q13 a | XMP, IPTC, comment and other JPEG segments | Removed (JPEG method, 5.7): EXIF, XMP, APP13 (IPTC and Photoshop), comments and all other application segments except JFIF (APP0) and ICC (APP2). Owner decision 2026-12-01, consistent with REQ-002 BR-25 | Closed by owner decision 2026-12-01 (design revision 3) |
| Q13 b | PNG metadata and chunk list | All metadata removed from PNG, as from JPEG. The chunk list (keep `tRNS`, `gAMA`, `cHRM`, `sRGB`, `iCCP`, `sBIT`; drop the rest) is the owner's final list (5.7) | Closed by owner decision 2026-12-01 (design revision 3) |
| Q13 c | A damaged file (JPEG or PNG that cannot be parsed to the end) | Refused, 400 `UNSUPPORTED_FILE_FORMAT`, for both formats, by owner decision 2026-12-01. The JPEG test of what counts as damaged is in 5.7 | Closed by owner decision 2026-12-01 (design revision 3) |
| BR-24 | REQ-002 round 3 says replacement keeps likes | Overridden by Q9 | BA must update REQ-002 |

Implementation can start on the parts that do not depend on the open items above. Items Q13 a to Q13 c are closed by the owner decision of 2026-12-01 (section 5.7) and do not block release. The OQ-081 items (a to e) and OQ-116 and OQ-117 are closed by the owner on 2026-12-14. OQ-120 to OQ-123 and OQ-081 g are closed by the owner on 2026-12-15; OQ-081 f, OQ-082 b and OQ-119 (contract) are closed by the owner on 2026-12-15 (revision 7); OQ-119 and OQ-125 are closed in this design on 2026-12-15. The open items left for photo-service are OQ-082 a and OQ-069 order. The body-limit item (Waitress ceiling as a known exception) and the Waitress limit value are closed by the owner on 2026-12-15 (revision 9).

## 11. Handoff notes

- Developer, after the BA closes OQ-082 (section 10): implement the endpoints of the OpenAPI file exactly. Any change is an OpenAPI change first.
- Developer, PATCH and replacement (OQ-081 e, owner answers 2026-12-14): `name: null` is refused (INVALID on `name`); a `name` longer than 128 characters is truncated to 128; a valid `name` on the replacement becomes the photo name; a replacement without `name` keeps the stored name.
- Developer, decisions of 2026-12-15 (contract 1.0.3): `PATCH` with an empty `name` gives 400 `INVALID` on `name` (5.9); spaces (U+0020) at the start and end are removed from `name` on every write (5.9); a missing or ADMIN selection gives 400 `NOT_SELECTABLE` on `selectedUserId` on upload and `PATCH`; the list's `nextCursor` and `next` move to older photos; a USER calling an admin-only action gets 403 `ACCESS_DENIED`. Decisions of 2026-12-15 (contract 1.0.4): the replacement's empty or `null` `name` gives 400 `INVALID` on `name`, nothing changed (5.2 step 2; OQ-081 f); a BLOCKED `selectedUserId` gives 400 `NOT_SELECTABLE` on `selectedUserId` on upload and `PATCH` (5.1 step 5; OQ-082 b); `contentBase64` has no schema `maxLength`, so the encoded-length check is the application's 400 `FILE_TOO_LARGE` on `contentBase64` (5.1 step 2; OQ-119). Do not add a `maxLength` back to the schema.
- Developer, body limit (BR-27, AC-29; section 5.9, revisions 8 and 9): check the body size before the JSON is parsed, on upload (after the role check) and on replacement (after the uploader check). Tests: a body of 14,000,001 bytes with a small valid JPEG gets 400 `FILE_TOO_LARGE` on `contentBase64` on upload and on replacement, with nothing stored or changed; a body of 14,000,000 bytes is not refused by this rule; a body within the limit with an encoded `contentBase64` above 13,333,336 characters gets the same 400. Use padding in an unknown JSON field to reach the size, so the test does not need a large decoded file. The Waitress ceiling (16,777,216 bytes) is above 14,000,000 bytes, so these tests reach the application. A body at or above the ceiling gets the plain-text 413 of the known exception (section 10); a test of that case expects 413 from the server, not 400, and is not a contract test.
- Developer, name rules (section 5.9, owner decision 2026-12-14): implement rules 1 to 5 in the upload validation, with tests for each example of rule 3 (including `fileName` `""` with no `name`: REQUIRED on `name`), for a lone surrogate and a control character in `name` and `fileName`, for a valid `name` with an invalid `fileName`, for `name: null`, and for a `fileName` with a path. The name is never used as a path. For the replacement (5.2): a replacement without `name` keeps the stored name, and a replacement never takes the name from the new file.
- Developer, `sizeBytes` (REQ-002 BR-11, OQ-151; revision 10): on upload and on replacement, `sizeBytes` is the decoded length of the uploaded file. Test with a JPEG that has an EXIF or XMP segment: the response `sizeBytes` equals the uploaded decoded length, not the length of the stored file, and the same on replacement.
- Test cases come from the AC IDs of REQ-002 (as updated by the BA). Tests for the boundary (10,000,000 and 10,000,001 bytes), the magic-byte check and the EXIF removal (a JPEG with a GPS EXIF segment: the stored file has no `Exif` segment, and the scan data is byte-identical) are required by ADR-0008 and Q13. Tests for JPEG are required by the owner's 2026-12-01 decision (5.7): a JPEG with XMP, APP13 and COM segments has none of them in the stored file, its JFIF and ICC segments are kept, its scan data is byte-identical, and a truncated JPEG gets 400 `UNSUPPORTED_FILE_FORMAT` with nothing stored. Tests for PNG are required by the owner's 2026-12-01 decision: a PNG with a text chunk and an `eXIf` chunk has neither in the stored file, and its `IDAT` data is byte-identical; a PNG with a bad CRC gets 400 `UNSUPPORTED_FILE_FORMAT` and nothing is stored.
- Never log file content, tokens or the base64 string. Log request ID, route, status and duration.

## 12. Document history

| Revision | Date | Change | Basis | Status |
|----------|------|--------|-------|--------|
| 0 | 2026-12-01 | First proposal (status Proposed). | Architect | Proposed |
| 1 | 2026-12-01 | Accepted by owner. Adds EXIF removal (5.1, 5.7); likes deleted on change, revocation and replacement (5.2, 5.3); refused upload 400 (section 8); OpenAPI 1.0.0. Open items per section 10 | Owner decisions Q2, Q3, Q9, Q13 (2026-12-01); ADR-0007, ADR-0008 accepted | Accepted |
| 2 | 2026-12-01 | Metadata removal extended to PNG (5.1 step 4, 5.7, section 9, section 10 Q13 b and c, section 11): all metadata removed from JPEG and PNG; a damaged PNG refused with 400. Architect PROPOSAL: PNG chunk list (5.7). Only the PNG part of the owner's decision is applied here; the JPEG scope question is open (Q13 a). No other decision changed. OpenAPI 1.0.0 description updated to match | Owner decision 2026-12-01 (PNG metadata, final); owner decision Q13 | Accepted (owner decision 2026-12-01, PNG part) |
| 3 | 2026-12-01 | Final metadata methods (5.1 step 4, 5.7, section 10 Q13 a to c, section 11): JPEG removes EXIF, XMP, APP13 (IPTC and Photoshop), comments and all other application segments, and keeps JFIF (APP0) and ICC (APP2); PNG keeps `tRNS`, `gAMA`, `cHRM`, `sRGB`, `iCCP`, `sBIT` and the image chunks; a damaged JPEG or PNG is refused with 400. The PROPOSAL wording is removed for these points. OpenAPI 1.0.0 description (`photo-service.yaml`) updated to match; version unchanged | Owner decision 2026-12-01 (approved description change; Q13 a, b, c) | Accepted by owner (2026-12-01) |
| 4 | 2026-12-10 | Owner approval of 2026-12-10: upload name taken from `fileName` (file name without its extension) when `name` is absent, and truncated to 128 characters, not refused (5.1 step 2, 5.9, sections 4, 9, 10); `fileName` added to the upload request. Body size: application limit 14,000,000 bytes with 400 `FILE_TOO_LARGE`; Waitress limit above 16 MB (PROPOSED 20,000,000 bytes); no 413 in the contract (5.9, 7). OpenAPI 1.0.1 | Owner approval 2026-12-10 | Accepted by owner (2026-12-10) |
| 5 | 2026-12-14 | Owner decision of 2026-12-14 on the photo name rules: `fileName` base name when `name` is absent (last `/` or `\` separates segments; extension removed from its last dot; trim; truncate to 128; empty gives `REQUIRED` on `name`); a valid `name` takes precedence, but an invalid `fileName` is refused on `fileName`; a lone surrogate or control character is refused (`INVALID`) on the field; `name: null` is refused (`INVALID`), with no fallback; the name is never a path on disk. Section 5.1 step 2, 5.9 (rules and examples), section 9 (BR-22), section 10, section 11, this history. Owner answers of 2026-12-14 to OQ-081 (included in revision 5): a closed (name source); c closed (a replacement without `name` keeps the stored name; 5.2 steps 2 to 4, 5.9, section 4 row for `PUT .../file`); d closed (empty `fileName` with no `name` gives `REQUIRED` on `name`, example in 5.9 rule 3); e closed on 2026-12-14 with the owner's three answers (section 10, OQ-081 e: answer 1 the three points as written, answer 2 BR-22 (h), answer 3 truncation on PATCH and replacement). OQ-116 and OQ-117 closed the same day. OpenAPI 1.0.2, text only (no schema or status code change) | Owner decision 2026-12-14 | Accepted by owner (2026-12-14) |
| 6 | 2026-12-15 | Owner decisions of 2026-12-15. Empty name: `PATCH` with an empty `name` gives `INVALID` on `name` (5.9, OQ-081 g); the replacement's empty name is open (OQ-081 f). Trimming of `name` on every write (5.9; OQ-122). Refused selection: `NOT_SELECTABLE` on `selectedUserId` on upload and `PATCH` (5.1 step 5, 5.3; OQ-120). Paging: `next` and `nextCursor` move to older photos (4.2; OQ-121). Admin-only action by a USER: 403 `ACCESS_DENIED` (section 2; OQ-123). OQ-119 closed by design, with a new open contract item on `maxLength` (section 10). OQ-125 closed by design (5.1, 5.7). Section 10 rows updated: the `minLength` stop item closed by owner approval; OQ-082 b conflict with REQ-002 recorded. OpenAPI 1.0.3: `minLength` removed on the request fields `name` and `fileName`; text only for the rest, no status code, path or enum change | Owner decisions 2026-12-15 | Accepted by owner (2026-12-15) |
| 7 | 2026-12-15 | Owner decisions of 2026-12-15 (second set). Replacement with an empty, whitespace-only or `null` `name`: 400 `VALIDATION_FAILED` on `name`, detail `INVALID`, nothing changed (5.2 step 2, 5.9; OQ-081 f closed). BLOCKED `selectedUserId`: 400 `NOT_SELECTABLE` on `selectedUserId` (5.1 step 5, 5.3; OQ-082 b closed; the selection rule is no longer an ASSUMPTION). `contentBase64` size: `maxLength` removed from the schema; the application gives 400 `FILE_TOO_LARGE` on `contentBase64` (5.1 step 2, 5.9; OQ-119 contract closed). OQ-119 and OQ-125 main rows unchanged. OQ-081 g confirmed (no change). OpenAPI 1.0.4: schema `maxLength` removed from `contentBase64` (upload and replacement), text for the replacement name, selection and size; no status code, path or enum change (`FILE_TOO_LARGE` already in the enum) | Owner decisions 2026-12-15 | Accepted by owner (2026-12-15) |
| 8 | 2026-12-15 | REQ-002 BR-27 and AC-29 (approved 2026-12-15): a request body above 14,000,000 bytes is refused with 400 `FILE_TOO_LARGE` on `contentBase64` before the JSON is parsed, nothing changed, even when the decoded file is within 10,000,000 bytes. Text added to status, 5.1 steps 2 and 7, 5.2 step 2, 5.9 (request body size, with the relation to BR-11 and AC-12; Waitress conflict note), section 9, section 10 (Waitress conflict stop item; Waitress value difference), section 11. No flow, schema, status code or path change. The architect checked the implemented Waitress ceiling (16 MiB) against the PROPOSAL (20,000,000 bytes): the values differ and are recorded in section 10. OpenAPI 1.0.5, text only | BR-27, AC-29 (REQ-002, owner decision 2026-12-15) | Architect text for owner review; the 14,000,000-byte rule follows the owner decision of 2026-12-15; the Waitress ceiling conflict is open for the owner |
| 9 | 2026-12-15 | Owner decision of 2026-12-15: the Waitress transport ceiling is a known exception to BR-27 and AC-29. A body at or above 16 MiB (16,777,216 bytes) is refused by Waitress with a plain-text 413 before the application runs, not 400 `FILE_TOO_LARGE`. The implemented 16 MiB is the single ceiling value; the 20,000,000-byte PROPOSAL is withdrawn; code unchanged. Changed: status and date header; 5.9 (Transport, Known exception, BR-27 and the Waitress limit bullets, developer test note); section 10 (rows "Body above the Waitress limit" and "Waitress limit value" closed; BR-27 and AC-29 row; open-items sentence); section 12. No flow, schema, status code or path change. OpenAPI 1.0.6, text only (known exception stated in the upload and replacement descriptions and in the info description) | Owner decision 2026-12-15 (known exception to BR-27 and AC-29) | Owner decision recorded by architect (2026-12-15) |
| 10 | 2026-12-15 | Owner decision of 2026-12-15, OQ-151 (REQ-002 BR-11, round 14): `sizeBytes` is the size of the uploaded file, before metadata removal, on upload and on replacement; it is not the stored size. The earlier OQ-125 sizeBytes answer (revision 5 design text: stored size) is replaced. The 10,000,000-byte check on the uploaded bytes before removal is unchanged. Changed: header (status, date, OpenAPI version); section 3 `size_bytes` comment; 5.1 step 6; 5.2 step 3; 5.7 JPEG step 6 and PNG step 4; 5.7 effects; section 10 OQ-125 row; section 11 developer test note. No flow, schema constraint, status code, path or enum change. OpenAPI 1.0.7 (text only, in the upload and replacement descriptions, the `sizeBytes` schema description, info.description and the header comment) | REQ-002 BR-11 (OQ-151, owner decision 2026-12-15) | Accepted text; OpenAPI 1.0.7 approved by the user 2026-12-15 |
| 11 | 2026-12-15 | Owner decision of 2026-12-15, OQ-122 (REQ-002 BR-22 (m)): only the ordinary space U+0020 is removed at the start and end of `name` and of the name taken from `fileName`; other whitespace characters are kept. A blank name is one that is empty after removing U+0020 spaces only; a name made only of U+00A0 is accepted. Upload stays REQUIRED on `name`; `PATCH` and the replacement stay INVALID on `name`. Changed: header (status, date, OpenAPI version); 5.1 step 2; 5.2 step 2; 5.9 (intro, trimming and blank values bullet, rule 2, rule 3, empty-name bullet, replacement bullet); section 4 `PATCH` row; section 10 OQ-081 f, OQ-081 g and OQ-122 rows; section 11 developer note; this history. No flow, schema, status code, path, enum or required field change. OpenAPI 1.0.8 (text only: the name descriptions, info.description and the header comment) | OQ-122, BR-22 (m) (owner decision 2026-12-15) | Approved by the user (2026-12-15) |
| 12 | 2026-12-15 | Owner decision of 2026-12-15, OQ-153 (REQ-002 BR-27 and AC-29, round 19): the Waitress transport ceiling is 16 MiB (16,777,216 bytes). A body at or above 16,777,216 bytes gets the server's plain-text 413 (known exception to BR-27 and AC-29, not an application response). Bodies from 14,000,000 bytes up to 16,777,215 bytes inclusive keep 400 `FILE_TOO_LARGE`. Changed: header (status, date, OpenAPI version); section 10 row "Waitress limit value" (`16 MB` replaced by `16 MiB (16,777,216 bytes)`; boundary stated as at or above 16,777,216 bytes); this history. No flow, schema, status code, path, enum or required field change. OpenAPI 1.0.9 (text only: the body-limit sentence in the upload description, info.description and the header comment) | OQ-153, REQ-002 BR-27 and AC-29 (owner decision 2026-12-15) | Approved by the user (2026-12-15) |
