-- user-service schema, version 1.
-- Source: docs/architecture/services/user-service.md, section 3.1.
-- Applied by app/db.py in a single transaction; PRAGMA user_version is set to 1 in the same transaction.

CREATE TABLE users (
  id                    TEXT    PRIMARY KEY,
  email                 TEXT    NOT NULL,
  password_hash         TEXT    NOT NULL,
  first_name            TEXT    NOT NULL,
  last_name             TEXT    NOT NULL,
  date_of_birth         TEXT    NOT NULL,
  phone_number          TEXT    NULL,
  address               TEXT    NULL,
  role                  TEXT    NOT NULL CHECK (role IN ('USER', 'ADMIN')),
  account_status        TEXT    NOT NULL CHECK (account_status IN ('ACTIVE', 'BLOCKED')),
  failed_login_attempts INTEGER NOT NULL DEFAULT 0 CHECK (failed_login_attempts >= 0),
  created_at            TEXT    NOT NULL,
  updated_at            TEXT    NOT NULL
);

CREATE UNIQUE INDEX ux_users_email_nocase ON users (email COLLATE NOCASE);

CREATE TABLE auth_tokens (
  token_hash  TEXT PRIMARY KEY,
  user_id     TEXT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
  created_at  TEXT NOT NULL,
  expires_at  TEXT NOT NULL
);

CREATE INDEX ix_auth_tokens_user    ON auth_tokens (user_id);
CREATE INDEX ix_auth_tokens_expires ON auth_tokens (expires_at);
