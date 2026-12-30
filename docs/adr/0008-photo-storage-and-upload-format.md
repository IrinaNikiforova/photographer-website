# ADR-0008: Photo storage on local disk, JSON upload with base64 content, and the refused-upload code

- Status: Accepted (owner, 2026-12-01). REQ-002 is still Draft in the requirements folder. Owner decision of 2026-12-01 extends Q13 to PNG: decision 7 now covers PNG files (all metadata removed, damaged file refused with 400). Decision 7 amended on 2026-12-01 with the owner's final JPEG and PNG lists (photo-service design revision 3). No other decision changed.
- Date: 2026-12-01
- Related requirements: REQ-002 BR-11, BR-12, BR-18 to BR-24; AC-1, AC-12, AC-19, AC-20, AC-23. Open: OQ-048 (storage, owner: architect), OQ-081 (photo name), OQ-083 (refused-upload code), OQ-068 (byte value, closed: 10,000,000 bytes), OQ-046 (415 means a body that is not `application/json`).
- Related ADRs: ADR-0001 (JSON is the only request and response body format), ADR-0002 (local disk, one writer per SQLite file), ADR-0004 (bounded worker pool pattern), ADR-0005 (Waitress body limit), ADR-0007 (service split).

## Owner decision (2026-12-01)

- Q2: accepted. Upload and content use JSON with base64 (decision 3). ADR-0001 is unchanged.
- Q3: accepted. A refused upload returns 400 `VALIDATION_FAILED` with the detail codes `UNSUPPORTED_FILE_FORMAT` or `FILE_TOO_LARGE` (decision 4). The 413 and 415 options are rejected.
- Q13: accepted. EXIF metadata, including GPS, is removed from every uploaded JPEG (decision 7).
- Q13 for PNG (2026-12-01, final): all metadata is removed from uploaded PNG files, the same as from JPEG. A damaged file is refused with HTTP 400 (decision 7).

## Context

OQ-048 asks whether photo files live in the service database or outside it. REQ-002 requires JPEG or PNG files of at most 10,000,000 bytes (BR-11). OQ-083 asks which code a refused upload gets.

Two rules constrain the answer:

- ADR-0001 says JSON is the only request and response body format. A multipart upload or a raw image body would break it.
- The confirmed status code set (OQ-037) is 200, 201, 400, 401, 403, 404, 405, 409, 415, 500, 503. It has no 204 and no 413. OQ-046 gives 415 a meaning: the request body's `Content-Type` is not `application/json`.

## Decision

1. **Storage of file content: files on the local disk of `photo-service`.** Metadata and likes are rows in the photo-service SQLite file. File content is not stored in SQLite.
   - Directory: configuration `PHOTO_STORAGE_DIR`, on local disk, not on a network file system (ADR-0002), readable and writable only by the service user (mode 0700). Nothing serves this directory directly; files are reached only through the API.
   - File name: a random UUID v4 plus an extension chosen from the detected type (`.jpg` or `.png`). The client's name is never used as a path.
2. **Write order (keeps files and rows consistent without a distributed transaction).**
   - Upload: validate everything in memory first (section 3). Write the file under its final random name and `fsync` it. Then open `BEGIN IMMEDIATE`, insert the row, and commit. If the insert fails, delete the file.
   - Replacement: validate. Write the new file under a new random name and `fsync` it. Then, in one short transaction, update the row's storage key, content type and size. After the commit, delete the old file. A failure before the commit deletes the new file.
   - Deletion: in one transaction, delete the row and its likes. After the commit, delete the file.
   - Crash recovery: at start-up, and every hour, the service deletes files in `PHOTO_STORAGE_DIR` that no row references and that are older than 15 minutes. This removes the orphans a crash can leave behind.
3. **Upload format: JSON with base64 content.** `POST /api/v1/photos` and `PUT /api/v1/photos/{photoId}/file` take a JSON object with `contentBase64`. The content is read as base64, decoded, and checked.
   - Format check by magic bytes, not by any client-supplied type. JPEG starts with `FF D8 FF`. PNG starts with `89 50 4E 47 0D 0A 1A 0A`. The client's content type is ignored.
   - Size check after decoding: at most 10,000,000 bytes (BR-11, OQ-068). A file of exactly 10,000,000 bytes is accepted; 10,000,001 bytes is refused. The base64 text is checked against the maximum encoded length first, so an oversized body is refused before it is decoded.
   - Content is returned the same way: `GET /api/v1/photos/{photoId}/content` returns JSON with `contentBase64` and `contentType`. No binary response bodies are used.
   - Application body limit for `photo-service`: 14,000,000 bytes. The Waitress limit is set above it (ADR-0005), so the application's JSON error is always the response.
4. **Refused-upload code (answer to OQ-083, proposed): 400 `VALIDATION_FAILED` for both a wrong format and a file that is too large,** with a detail code on field `contentBase64`:
   - `UNSUPPORTED_FILE_FORMAT`: the bytes are not JPEG or PNG.
   - `FILE_TOO_LARGE`: more than 10,000,000 bytes.
   - A missing or blank name uses the normal `VALIDATION_FAILED` detail (REQ-002 AC-23).
   - Nothing is stored in any of these cases.
5. **Name (OQ-081, placeholder).** The name is required, trimmed, and 1 to 128 characters long. The limit is an assumption copied from the package name rule (REQ-003 BR-3); the owner has not decided it. A replacement keeps the name unless the request sends a new `name`.
6. **Memory bound.** Decoding can hold about 24 MB per upload (about 13.3 MB of base64 plus 10 MB of bytes). Uploads and replacements run through a bounded worker pool of 2, as ADR-0004 does for hashing. Content is never logged.
7. **Metadata removal from JPEG and PNG (owner decision Q13, 2026-12-01; final methods confirmed by the owner, 2026-12-01; amended in this decision on that date).** All metadata is removed from every uploaded JPEG and every uploaded PNG before the file is written. The removal changes only the file structure; the image data is not re-encoded. The stored file, and its `sizeBytes`, are the result after removal. The 10,000,000-byte limit applies to the uploaded bytes (BR-11). The methods are in photo-service design, section 5.7:
   - **JPEG:** EXIF (including GPS location), XMP, IPTC and Photoshop data (APP13), comment segments and every other application segment are removed. The JFIF header (APP0) and the ICC colour profile (APP2) are kept.
   - **PNG:** `tEXt`, `zTXt`, `iTXt`, `eXIf`, `tIME`, `pHYs` and every other ancillary chunk that is not colour or transparency are removed. `tRNS`, `gAMA`, `cHRM`, `sRGB`, `iCCP` and `sBIT` are kept, with the image chunks.
   - **Damaged file:** a JPEG or PNG that cannot be parsed to the end is refused with 400 `VALIDATION_FAILED` and detail `UNSUPPORTED_FILE_FORMAT` on `contentBase64`, for both formats.
   The earlier text of this decision, which left XMP, IPTC and comment segments open and called the PNG chunk list a proposal, is withdrawn.

## Alternatives considered

Storage:
- **A. Files on disk plus SQLite metadata (chosen).** The database stays small and fast for the single writer. Two stores need the write order in decision 2. Backups have to copy both the SQLite file and the directory.
- **B. BLOBs in SQLite.** One transaction covers everything. But 10 MB rows sit in the single-writer file, the write lock is held longer, WAL grows fast, and backups grow. Rejected.
- **C. Object storage (for example an S3-compatible bucket).** Good for scale. Needs a new infrastructure component, which the MVP scope does not justify. Rejected for now; a future ADR can move `photo-service` to it behind the same API.

Upload format:
- **i. Base64 in JSON (chosen).** Keeps ADR-0001 unchanged. Costs about 33% more transfer and memory.
- **ii. Multipart form data.** Efficient, but it is not JSON. It would need an ADR-0001 amendment.
- **iii. Raw image body with `Content-Type: image/jpeg`.** Not JSON, and it would make a wrong `Content-Type` ambiguous with OQ-046's 415 rule. Rejected.

Refused-upload code:
- **400 for both (chosen).** One error path for "this file is not acceptable". It uses the code set already confirmed.
- **415 for the format, 400 for the size.** Reuses 415, which the contract already defines as "the body is not JSON" (OQ-046). A client would see two meanings for one code. Rejected.
- **413 for the size (Payload Too Large), 415 for the format.** The most standard choice. 413 is not in the confirmed code set. If the owner adds 413, this becomes the better option (question Q3 in the final report).

## Consequences

Positive:
- The database stays small. Upload and replacement do not hold the SQLite write lock while the file is written.
- No new body format and no new code beyond the confirmed set.
- Magic-byte checking blocks a file whose name or declared type lies about its format.

Negative:
- Base64 adds about 33% size and CPU. Responses with content are large (up to about 13 MB of JSON). Listing never returns content; only the single-photo content call does.
- Two stores need the write order and the orphan sweep. A crash in the window between the file write and the commit leaves an orphan, removed by the sweep.
- A file with valid magic bytes but a broken body is stored and cannot be displayed. The MVP does not fully decode images. A full decode would need an image library; not proposed here.
- EXIF metadata is removed from JPEG files (decision 7, owner Q13). The removal also removes the EXIF orientation tag, so an image that relies on it may display in another orientation. Accepted by the owner as part of Q13; recorded as a known effect.
- The JPEG marker parser and the PNG chunk parser both refuse a damaged file, by the owner's 2026-12-01 decision (photo-service design, section 5.7).
- The PNG chunk removal keeps only the image chunks, `tRNS` and the colour chunks `gAMA`, `cHRM`, `sRGB`, `iCCP` and `sBIT`, by the owner's 2026-12-01 decision (photo-service design, section 5.7).
- Removing the APP14 (Adobe) JPEG segment can change how a JPEG written by an Adobe application is shown, because that segment can carry the colour transform flag. This is a known effect of the final JPEG method. It is recorded here and in photo-service design section 5.7; the owner has not reviewed it separately.

Follow-up work:
- Owner decisions Q2, Q3 and Q13 are recorded (2026-12-01), including the final JPEG and PNG methods and the damaged-file rule for both formats (photo-service design revision 3, sections 5.7 and 10). No metadata question remains open.
- Developer: implement the write order and the orphan sweep; set `PHOTO_STORAGE_DIR`; set the Waitress limit above 14,000,000 bytes; write tests for 10,000,000 and 10,000,001 bytes, for a PNG and a JPEG, and for a wrong format with a correct extension.
