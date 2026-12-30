-- catalog-booking-service: package list indexes (design section 3, revision 3; section 4.1 paging).
-- The paged list orders by (created_at DESC, id DESC). The first index serves the PUBLISHED list for anonymous and
-- USER callers; the second serves the list of all packages for an ADMIN. ix_packages_state (state, name) is replaced
-- because no query orders by name, and it cannot serve the keyset order.

DROP INDEX ix_packages_state;
CREATE INDEX ix_packages_state ON packages (state, created_at, id);
CREATE INDEX ix_packages_created ON packages (created_at, id);
