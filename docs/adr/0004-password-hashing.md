# ADR-0004: Password hashing with Argon2id

- Status: Accepted (owner, 2026-11-11)
- Date: 2026-11-11
- Related requirements: REQ-001 BR-8, BR-9, BR-10, BR-11, BR-12, BR-43, BR-45; AC-35, AC-53, AC-54, AC-55. Open: OQ-025 (owner to confirm protected storage; algorithm is the architect's decision).

## Context

REQ-001 requires that passwords are never returned (BR-8) and stored only in a protected form that cannot be read back (BR-9). The owner has not confirmed the storage form (OQ-025). The algorithm and its parameters are the architect's decision and are proposed here for the owner to confirm.

Passwords are short (5 to 10 characters, BR-10), so a brute-force attack on a leaked hash is the main risk. The hashing cost also affects login and password change latency, and the memory cost of each hash matters on a small server.

## Decision

**Proposed, for owner confirmation (OQ-025): store passwords as Argon2id hashes in PHC string format, using the `argon2-cffi` library.**

Default parameters (configurable by environment variables, with these values as defaults):
- Variant: Argon2id.
- Memory cost: 19456 KiB (19 MiB).
- Time cost (iterations): 2.
- Parallelism: 1.
- Salt: 16 bytes, generated per hash by the library.
- Hash length: 32 bytes.

The PHC string carries its own parameters, so the cost can be raised later. On a successful login, if the stored hash uses older parameters, the service rehashes the password (`verify_and_rehash`) in the same write as the login success. [ASSUMPTION: rehash-on-login is part of the design; it is not a REQ rule.]

Operational rules:
- Hashing and verification run outside database transactions, so the SQLite write lock is not held during the slow operation.
- Hashing runs in a bounded worker pool (for example, 2 concurrent hashes). Each hash uses about 19 MiB, so unbounded concurrency could exhaust memory.
- When the login email does not exist, the service still runs one verification against a fixed dummy hash, so response time does not reveal whether an email is registered.
- Passwords and hashes are never logged, returned, or included in error details.
- No pepper is used in the MVP. A pepper would need a secret store; it is not justified by the MVP scope.

The parameters are a starting point. Before release, the developer measures verify time on the target hardware; the target is roughly 50 to 250 ms per verification. Outside that range, the parameters are changed in configuration, not in code.

## Alternatives considered

- **A. Argon2id (chosen).** Current recommendation of the OWASP Password Storage Cheat Sheet and the Password Hashing Competition winner. Memory-hard. Parameters are self-describing in the hash. Cost: one third-party dependency with compiled wheels.
- **B. scrypt (Python standard library `hashlib.scrypt`).** Memory-hard, no third-party dependency. Acceptable and a fallback if the dependency is rejected. Parameters are less commonly tuned in libraries, and there is no built-in rehash helper, so the service would need its own format for stored parameters.
- **C. bcrypt.** Widely used, simple. Rejected: not memory-hard, and it silently truncates input at 72 bytes. The password maximum is 10 characters, so truncation is not a practical problem here, but it is a design trap for future changes to the policy.
- **D. PBKDF2-HMAC-SHA256 (standard library).** Acceptable if the standard library must be the only dependency. Weaker against GPU and ASIC attacks at equal cost than the memory-hard options. Not chosen.
- **E. Salted SHA-256 (or any fast hash).** Rejected. Too fast for passwords; brute force on a leaked table is cheap.

## Consequences

Positive:
- A leaked database does not reveal passwords at a practical cost for short passwords with an adequate parameter set.
- Parameter upgrades are possible without a migration of all hashes, because hashes self-describe their parameters.
- The dummy verification removes a timing channel for account enumeration at login.

Negative:
- One compiled dependency (`argon2-cffi`) in the user-service.
- Each login and password change uses about 19 MiB transiently and some tens of milliseconds of CPU. Login throughput is bounded by the worker pool.
- The dummy hash must be created at service start and kept in code or configuration; it is not a secret.

Follow-up work:
- Owner: confirm protected storage and this algorithm (OQ-025).
- Developer: benchmark the default parameters on the target host and record the measured values in the service's README.
- Developer: add a test that the stored value is never the plain password and never appears in any response.
