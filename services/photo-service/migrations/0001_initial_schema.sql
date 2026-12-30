-- photo-service initial schema (photo-service design section 3; ADR-0007, ADR-0008).
-- Photo files are not stored here: the file content lives in PHOTO_STORAGE_DIR and storage_key names it.
-- No foreign keys reference another service's data (ADR-0002): user IDs are plain text.

CREATE TABLE photos (
  id                  TEXT    PRIMARY KEY,
  uploaded_by_user_id TEXT    NOT NULL,
  selected_user_id    TEXT    NULL,
  name                TEXT    NOT NULL CHECK (length(name) BETWEEN 1 AND 128),
  storage_key         TEXT    NOT NULL UNIQUE,
  content_type        TEXT    NOT NULL CHECK (content_type IN ('image/jpeg', 'image/png')),
  size_bytes          INTEGER NOT NULL CHECK (size_bytes BETWEEN 1 AND 10000000),
  uploaded_at         TEXT    NOT NULL,
  updated_at          TEXT    NOT NULL
);

CREATE INDEX ix_photos_selected ON photos (selected_user_id, uploaded_at, id);
CREATE INDEX ix_photos_uploader ON photos (uploaded_by_user_id, uploaded_at, id);

CREATE TABLE photo_likes (
  photo_id   TEXT NOT NULL REFERENCES photos (id) ON DELETE CASCADE,
  user_id    TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (photo_id, user_id)
);

CREATE INDEX ix_photo_likes_user ON photo_likes (user_id, photo_id);
