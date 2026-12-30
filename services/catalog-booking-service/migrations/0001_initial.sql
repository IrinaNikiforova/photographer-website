-- catalog-booking-service: initial schema (design section 3, revision 2).
-- Money is an integer count of ten-thousandths of a CAD dollar (REQ-003 BR-12). Timestamps are UTC, ISO 8601 with Z.
-- Slots are not stored; they are computed from configuration (design 6.3).

CREATE TABLE packages (
  id               TEXT    PRIMARY KEY,
  name             TEXT    NOT NULL CHECK (length(name) BETWEEN 1 AND 512),
  description      TEXT    NOT NULL,
  price_units      INTEGER NOT NULL CHECK (price_units >= 0),
  discount_type    TEXT    NULL CHECK (discount_type IN ('PERCENT', 'FIXED')),
  discount_value   INTEGER NULL CHECK (discount_value >= 0),
  duration_minutes INTEGER NOT NULL CHECK (duration_minutes BETWEEN 1 AND 60),
  people_min       INTEGER NULL CHECK (people_min IS NULL OR people_min >= 0),
  people_max       INTEGER NULL CHECK (people_max IS NULL OR people_max >= 0),
  state            TEXT    NOT NULL CHECK (state IN ('DRAFT', 'PUBLISHED')),
  created_at       TEXT    NOT NULL,
  updated_at       TEXT    NOT NULL,
  CHECK ((discount_type IS NULL) = (discount_value IS NULL)),
  CHECK (discount_type IS NULL OR discount_type <> 'PERCENT' OR discount_value <= 100),
  CHECK (discount_type IS NULL OR discount_type <> 'FIXED' OR discount_value <= price_units),
  CHECK ((people_min IS NULL) = (people_max IS NULL)),
  CHECK (people_min IS NULL OR people_min <= people_max)
);
CREATE INDEX ix_packages_state ON packages (state, name);

CREATE TABLE bookings (
  id                       TEXT    PRIMARY KEY,
  user_id                  TEXT    NOT NULL,
  package_id               TEXT    NULL REFERENCES packages (id) ON DELETE SET NULL,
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
CREATE INDEX ix_bookings_time ON bookings (status, starts_at);
CREATE INDEX ix_bookings_user ON bookings (user_id, starts_at);
