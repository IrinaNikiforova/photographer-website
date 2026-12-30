-- user-service schema, version 2: remove the address column.
-- Source: docs/architecture/services/user-service.md, section 3.1 (revision 3), owner answer OQ-009.
-- Stored addresses are lost, as the owner intended.
-- Requires SQLite 3.35 or later (ALTER TABLE ... DROP COLUMN). The column has no index, constraint or view.
-- Applied by app/db.py in a single transaction; PRAGMA user_version is set to 2 in the same transaction.

ALTER TABLE users DROP COLUMN address;
