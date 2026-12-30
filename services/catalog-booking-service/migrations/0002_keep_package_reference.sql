-- catalog-booking-service: a booking keeps its packageId when the package is deleted (REQ-003 BR-11, AC-11;
-- owner decision of 2026-12-10 on OQ-127). The foreign key with ON DELETE SET NULL is removed, so package_id is
-- kept as it was stored and may name a package that no longer exists. The package snapshot columns are unchanged.
-- SQLite cannot drop a foreign key in place, so the bookings table is rebuilt and its rows are copied.

CREATE TABLE bookings_new (
  id                       TEXT    PRIMARY KEY,
  user_id                  TEXT    NOT NULL,
  package_id               TEXT    NULL,
  package_name             TEXT    NULL,
  package_description      TEXT    NULL,
  package_price_units      INTEGER NULL,
  package_discount_type    TEXT    NULL,
  package_discount_value   INTEGER NULL,
  package_duration_minutes INTEGER NULL,
  package_people_min       INTEGER NULL,
  package_people_max       INTEGER NULL,
  number_of_people         INTEGER NOT NULL CHECK (number_of_people >= 1),
  starts_at                TEXT    NOT NULL,
  ends_at                  TEXT    NOT NULL,
  status                   TEXT    NOT NULL CHECK (status IN ('ACTIVE', 'CANCELLED')),
  created_at               TEXT    NOT NULL,
  updated_at               TEXT    NOT NULL,
  CHECK (ends_at > starts_at)
);

INSERT INTO bookings_new (
  id, user_id, package_id, package_name, package_description, package_price_units, package_discount_type,
  package_discount_value, package_duration_minutes, package_people_min, package_people_max, number_of_people,
  starts_at, ends_at, status, created_at, updated_at
)
SELECT
  id, user_id, package_id, package_name, package_description, package_price_units, package_discount_type,
  package_discount_value, package_duration_minutes, package_people_min, package_people_max, number_of_people,
  starts_at, ends_at, status, created_at, updated_at
FROM bookings;

DROP TABLE bookings;
ALTER TABLE bookings_new RENAME TO bookings;
CREATE INDEX ix_bookings_time ON bookings (status, starts_at);
CREATE INDEX ix_bookings_user ON bookings (user_id, starts_at);
