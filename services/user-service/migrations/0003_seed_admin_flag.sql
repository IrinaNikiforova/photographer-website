-- user-service schema, version 3: internal flag for the seed admin account.
-- Source: docs/architecture/services/user-service.md, sections 3.1 and 6.1 (revision 9);
-- docs/adr/0011-admin-only-hard-delete-of-user-accounts.md, decision 8 and its amendments.
-- The flag is internal. It is never in a request, a response or the OpenAPI contract.
-- The back-fill for a database created before this version is not in this file. app/db.py runs it in the same
-- transaction, after these statements and before PRAGMA user_version is set to 3 (design section 6.1, step 2).
-- Applied by app/db.py in a single transaction; PRAGMA user_version is set to 3 in the same transaction.

ALTER TABLE users ADD COLUMN is_seed_admin INTEGER NOT NULL DEFAULT 0 CHECK (is_seed_admin IN (0, 1));

CREATE UNIQUE INDEX ux_users_seed_admin ON users (is_seed_admin) WHERE is_seed_admin = 1;
