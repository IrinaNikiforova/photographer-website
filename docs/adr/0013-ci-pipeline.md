# ADR-0013: CI pipeline for the Photographer Website backend

- Status: Accepted — 2026-12-10, by the user, with the recommended option for each open item (see Open items)
- Date: 2026-12-10
- Related requirements: none directly (CI is a delivery decision, not a product behaviour). Traces to ADR-0001 (action item 4, OpenAPI validation in CI), ADR-0006 (decisions 8, 10, 11, 12; open items OI-25, OI-26, NEW-4, NEW-7), CLAUDE.md (GitHub Actions; no secrets or `test-results/` committed), and the REQ-001 test cases run through the harness. Companion page: `docs/architecture/test-automation.md` section 10.

## Context

No CI exists yet. `.github/` is not present on disk (verified 2026-12-10). The pieces the pipeline must run are:

- `services/user-service/` (Python 3.12+, `requires-python >=3.12`). Its tool configuration lives in `services/user-service/pyproject.toml`: ruff (lint and format), mypy in strict mode for `app`, pytest with `--strict-markers`, `faulthandler_timeout = 120`, and `filterwarnings = ["error"]`. The service README lists the commands: `ruff check .`, `ruff format --check .`, `mypy app`, and `pytest` (unit tests, and API tests against a live Waitress server on an ephemeral port).
- `qa/` (harness, Python 3.12+ per `qa/pyproject.toml`). Its tool configuration: ruff, and mypy in strict mode for `config`, `clients`, `data`, `support`, `tests` and `conftest.py`. `qa/pytest.ini` registers the markers, uses `--strict-markers`, and writes JUnit XML to `../test-results/qa/junit-qa.xml` (the results folder of ADR-0006, section 11; corrected in this pass, C6). The harness starts the service itself in managed mode (ADR-0006, decision 3), so CI does not need Docker or a running service.
- `docs/architecture/openapi/user-service.yaml`: the accepted contract. It declares `openapi: 3.0.3`, so the linter must support OpenAPI 3.0. ADR-0001 action item 4 asks for an OpenAPI check in CI, and it leaves the tool to a later ADR. This ADR chooses it.
- ADR-0006, decision 10, proposes the job split: lint and collection on every pull request, smoke on every pull request, full regression on push to main, nightly and on demand, and process tests in a serial job. ADR-0006 decision 11 leaves the Python matrix to the user (OI-25). Decision 12 leaves the seed password to the user (NEW-7).

Verified facts that shape the design:
- The harness generates the seed admin password per run in managed mode (ADR-0006, decision 12). No secret is needed for the default path.
- The service and the harness use separate Python environments (ADR-0006, decision 2). CI creates two environments and tells the harness where the service interpreter is (`USER_SERVICE_PYTHON`).
- Process tests stop the service with SIGINT and rely on POSIX process groups (ADR-0006, Note 2). CI runs on Linux.
- The SQLite file of a failed run holds synthetic data and password hashes of placeholder passwords. It must not be uploaded as a CI artifact.
- Quarantined tests are strict `xfail` (ADR-0006, decision 8; OI-26 open).

## Decision

### D1. Platform and workflow file

GitHub Actions, as CLAUDE.md states. One workflow file, `.github/workflows/ci.yml`, holds all jobs. Path filters are not used on the workflow, so every job runs on every triggered event. Required status checks (set in branch protection) are always reported. A workflow skipped by path filters would leave a required check pending. The name `ci.yml` replaces `qa.yml`. The agent files and `qa/README.md` now use `ci.yml` (C1). The file has one owner, `qa-automation`, which writes all jobs, service jobs included (C9).

### D2. Triggers

```yaml
on:
  pull_request:
    branches: [main]
  push:
    branches: [main]
  schedule:
    - cron: "0 2 * * *"   # nightly, 02:00 UTC; GitHub runs scheduled workflows on the default branch only
  workflow_dispatch:
```

- No `pull_request_target`, no `workflow_run`, and no event that runs untrusted pull-request code with secrets.
- The nightly time is a proposal (OI-39 covers the user's review).

### D3. Jobs and their triggers

| Job | pull_request | push to main | nightly | workflow_dispatch | Merge-blocking | Timeout (min) |
|-----|:---:|:---:|:---:|:---:|:---:|:---:|
| `service-lint` | yes | yes | yes | yes | yes | 10 |
| `service-test` | yes | yes | yes | yes | yes | 15 |
| `openapi-lint` | yes | yes | yes | yes | yes | 5 |
| `qa-lint` | yes | yes | yes | yes | yes | 10 |
| `qa-smoke` | yes | no | no | no | yes | 20 |
| `qa-regression` | no | yes | yes | yes | no (post-merge) | 40 |
| `qa-process` | no | yes | yes | yes | no (post-merge) | 20 |

Notes:
- `qa-smoke` is not run after merge because `qa-regression` contains every smoke case (`smoke` implies `p0`, and regression covers all automated cases).
- `qa-process` runs on `workflow_dispatch` as well. ADR-0006 decision 10 lists only push and nightly, but `docs/architecture/test-automation.md` section 10 lists on-demand too. This ADR follows section 10, so that a manual run can check everything (change from decision 10; the user should confirm).
- The timeouts are starting values. qa-automation measures the real durations and the user accepts the final values.

Commands (run with `working-directory` set to the job's project directory):

| Job | Commands |
|-----|----------|
| `service-lint` (in `services/user-service`) | `ruff check .`; `ruff format --check .`; `mypy app` |
| `service-test` (in `services/user-service`) | `pytest` with JUnit output (for example `--junitxml=...`, passed on the command line, not added to `pyproject.toml`) |
| `openapi-lint` (repository root) | the linter from D5, on `docs/architecture/openapi/user-service.yaml` (and the other files in OI-36, once accepted) |
| `qa-lint` (in `qa`) | `ruff check .`; `ruff format --check .`; `mypy` (the configuration in `qa/pyproject.toml`); `pytest --collect-only` |
| `qa-smoke` (in `qa`) | `pytest -m "smoke and not process"` |
| `qa-regression` (in `qa`) | `pytest -m "regression and not process"` |
| `qa-process` (in `qa`) | `pytest -m process -p no:xdist` |

`qa-lint` adds `mypy`, which is not in `test-automation.md` section 10. The harness configuration already sets strict mypy, so a lint job that skipped it would leave that configuration unchecked.

`qa-smoke`, `qa-regression` and `qa-process` run in managed mode. They set `USER_SERVICE_PYTHON` to the interpreter of the service environment that the job creates. They never set `USER_SERVICE_BASE_URL`, and they never set `APP_ENV`. They do not set `SEED_ADMIN_PASSWORD` either, unless NEW-7 chooses the secret option (D9).

### D4. Environments in each job

- Each job that runs Python uses `actions/setup-python` with the version from the matrix decision (D8).
- The service environment is `services/user-service/.venv`, installed with `pip install -e ".[dev]"` for the lint and test jobs. The smoke, regression and process jobs install only the runtime dependencies (`pip install -e .`), as `test-automation.md` section 10 proposes.
- The harness environment is `qa/.venv`, installed from `qa/pyproject.toml` (ADR-0006, decision 2). `pytest-playwright` is installed in the harness environment as declared. No browser is installed in any job in this ADR (D11).
- Each job prints the SQLite library version (`sqlite3.sqlite_version`) and fails if it is below 3.35. The service refuses to start on an older SQLite (service README, Requirements). The check keeps a runner image change from showing up as a confusing start-up failure.
- The runner image is pinned to `ubuntu-24.04`, not `ubuntu-latest`, so that a silent image change does not alter the tools.

### D5. OpenAPI linter

Recommendation: **openapi-spec-validator**, a Python package, installed in a throwaway environment inside the `openapi-lint` job, at an exact version pinned in the workflow. It validates the file against the OpenAPI 3.0 schema and fails on any error. The job covers `docs/architecture/openapi/user-service.yaml` now. The file list is an explicit list in the workflow, and a draft file (`*.draft.yaml`) is never on the list.

Why this tool:
- It is Python, like the rest of the toolchain, so there is no Node runtime in CI and no second package manager.
- It checks structure against the official schema, which is the minimum ADR-0001 asks for.
- Semantic checks (every expected status declared on the operation, every expected error code in the `Error.code` enum) already belong to the harness contract tests (ADR-0006, decision 9). A second linter would repeat them.

Trade-off: it is a schema validator. It does not enforce house style (for example, descriptions on every operation or unique operationIds). Redocly CLI and Spectral enforce such rules, but both need Node, and each adds a rule set the team must own. They are the upgrade path if style rules are wanted later (a new ADR).

The tool's latest version was not confirmed on pypi.org during this review (a search result listed 0.9.0 on a mirror). qa-automation must pin the version it actually runs and record it in the handoff.

### D6. Caching

- Use `actions/setup-python` with `cache: pip` and `cache-dependency-path` set to the `pyproject.toml` of the project the job installs. The cache key then changes with the dependency declaration.
- Virtual environments are not cached. They are created in each job. This avoids stale interpreter paths and keeps the cache simple.
- No cache for ruff or mypy results in the MVP. Their caches are small and their value is not measured.
- Browser binaries are not cached here. They come with the UI job (D11).

### D7. Artifacts

- `actions/upload-artifact` with `retention-days: 14` and `if-no-files-found: ignore`.
- Always upload the JUnit XML of each pytest job (`if: always()`).
- On failure only (`if: failure()`), upload the harness and service logs written under the results directory. qa-automation sets the exact paths and lists them one by one.
- Never upload: `*.sqlite3`, `*.sqlite3-wal`, `*.sqlite3-shm`, `service.pid`, `.env` files, or any file that can hold the seed password. The harness keeps the SQLite file of a failed run in the results directory for local use. The upload steps list their paths explicitly, so the directory is never uploaded as a whole.
- Test reports are never committed. `test-results/` and `playwright-report/` stay git-ignored (CLAUDE.md, the root `.gitignore`).
- Recommended: a step before the upload that searches the log files for the generated seed password and fails the job when it appears. This is a second check on top of the harness assertion (ADR-0006, section 11). It is optional; qa-automation decides.

### D8. Python matrix (OI-25, user decision, not decided here)

- Minimum for every Python job: **3.12**. CLAUDE.md requires 3.12 or later, and `requires-python` is `>=3.12`. ADR-0006 decision 11 uses it as the default.
- Options for the user:
  - **Option A (default in use).** 3.12 only in every job.
  - **Option B.** 3.12 in every job, plus 3.15 in `service-test` and `qa-regression` only. 3.15 is the version on which the service was measured (CLAUDE.md status line, service README). Cost: two more runs of those jobs.
  - **Option C.** A full matrix of 3.12, 3.13, 3.14 and 3.15 in all Python jobs. Highest cost and the longest feedback time.
- Recommendation for the user: Option A now, and Option B when the user is ready to pay for the extra time. Option B also shows whether 3.12 and 3.15 both pass.
- Whatever is chosen, the chosen Python versions must be checked against the setup-python release available at implementation time. This review could not verify that every version is available there.

### D9. Seed password (NEW-7, user decision, not decided here)

The seed admin password is needed in managed mode. It must satisfy the service's password policy. Options:

- **Option 1. GitHub Secret.** One fixed value, stored as a repository secret and passed as `SEED_ADMIN_PASSWORD`.
  - Pros: runs are reproducible; the same value works for an external-mode run later.
  - Cons: a secret to create and rotate; pull requests from forks get no secrets (GitHub default), so fork PRs cannot run the smoke job; a value that is echoed by mistake leaks, so it needs a log mask.
- **Option 2. Generated per run (current default).** The harness generates a policy-compliant value at the start of each managed run and passes it to the child process only (ADR-0006, decision 12).
  - Pros: no secret to manage; works for fork PRs; nothing to rotate; the value never reaches the repository or the logs.
  - Cons: runs are not reproducible from the value. An external-mode run still needs a credential from somewhere, and that need is not part of this ADR.

Recommendation: Option 2 for the managed-mode jobs. It is the default in use. A secret is needed only for a future external-mode job against a deployed instance, which is out of scope here.

### D10. Permissions, supply chain and injection

- Top-level `permissions: contents: read`. No job asks for more. No job uses `write` scopes, because nothing is published or commented on in the MVP.
- `actions/checkout` with `persist-credentials: false` and `fetch-depth: 1`.
- Every `uses:` reference pins a full commit SHA, with the release tag in a comment. qa-automation looks up each SHA and records the tag in the handoff. `latest` and floating major tags are not used (qa-automation agent rules).
- Recommended follow-up: a Dependabot configuration for the `github-actions` ecosystem, so that pinned SHAs are updated. Not part of the first pipeline.
- Never put `${{ github.event.* }}` text (titles, branch names, bodies) into a `run:` script. Pass such values through `env:` if they are needed.
- Secrets are never passed with `secrets: inherit`. Each job receives only the secret it uses (none under D9 Option 2).
- Python packages are installed from the declared ranges. No lock file exists yet (OI-38).

### D11. Non-goals of this ADR

- The UI (Playwright) job. It comes later, in its own job, with browsers installed only there (`test-automation.md` section 10). This ADR does not change that.
- Deployment, release, publishing, container images, and Docker Compose. The harness manages the service process, so none of these is needed for testing.
- Coverage thresholds, dependency or secret scanning (for example pip-audit, CodeQL). They may be proposed later in a separate ADR.
- Self-hosted runners.

### D12. Failure reporting and quarantine

- Merge-blocking jobs: `service-lint`, `service-test`, `openapi-lint`, `qa-lint` and `qa-smoke`. The repository owner sets these five as required status checks on `main` (OI-37).
- Post-merge jobs: `qa-regression` and `qa-process`. They run after a push to main, nightly, or on demand. They cannot block a merge, because they run after it. A failure is reported in Actions and in the notification. The orchestrator routes it under CLAUDE.md: a product defect goes to `qa-analyst` (BUG-NNN) and then to `developer`; a defect in the test goes to `qa-automation`.
- Quarantine (strict `xfail`, ADR-0006 decision 8; OI-26): a quarantined test reports as xfailed and does not fail its job. When the defect is fixed, the test passes, which strict `xfail` reports as a failure. The job then fails until the marker is removed. `-ra` in the pytest options prints the xfail summary, so every job shows how many tests are quarantined. A quarantined P0 test does not stop the smoke job; that is why the xfail count is visible in every run.
- If OI-26 is decided as `skip`, the blocking behaviour changes: a fixed defect goes unnoticed. This ADR then needs an amendment.
- No automatic retry of any test (CLAUDE.md, ADR-0006). A flaky test is fixed or quarantined with a BUG-NNN reason.
- Job failures without test results (for example a missing interpreter, a timeout, a failed install) are reported as job failures. They are not hidden by the test summary.

### D13. Concurrency

```yaml
concurrency:
  group: ci-${{ github.event_name == 'pull_request' && github.head_ref || github.ref }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}
```

- A new push to a pull request cancels the older run of the same pull request.
- Runs for pushes to main, nightly runs and manual runs are never cancelled. They queue behind each other. A newer main run does not hide the result of an older one.

## Alternatives considered

**Workflow layout.**
- Two workflows, `service.yml` and `qa.yml`, with path filters. Smaller runs for small changes. Rejected: a required check skipped by a path filter stays pending, and the two files would duplicate the trigger rules.
- One workflow, all jobs on every event (chosen). Simplest, one place to read, and the required checks are always reported.

**Regression on pull requests.** Rejected for the MVP. It would add the full regression time (70 cases, a service process per worker) to every pull request. Smoke (21 cases) covers the critical path before merge, and regression runs right after merge. Revisit if regression reveals defects that smoke misses.

**OpenAPI linter.**
- openapi-spec-validator (chosen): Python, schema validation, no new runtime.
- Redocly CLI or Spectral: style rules and a richer rule set, but Node tooling and a rule set to maintain. Deferred, to be added in a new ADR if style rules are wanted.
- No linter, rely on the harness contract tests: the contract test checks only the codes listed in `expected.py`. It does not check that the file is valid OpenAPI. Rejected.

**Python environments.** A single environment for the service and the harness. Rejected in ADR-0006, decision 2; it stays rejected here.

**Seed password.** See D9. A secret for every run was rejected as the default because it breaks fork pull requests and adds rotation work the MVP does not need.

**Runner image.** `ubuntu-latest` (rejected: silent image changes). `macos` (rejected: slower and more costly, and the process tests are POSIX, which Linux matches).

## Consequences

Positive:
- Every pull request gets lint, type, unit, API, contract and smoke results before merge.
- The main branch gets the full regression and the process tests after each merge, and nightly.
- Secrets are not needed for the default path, and fork pull requests work.
- The OpenAPI contract is checked for validity by a tool, and its expected codes are checked by the harness.

Negative:
- Two Python environments per job that uses the harness. Setup time is added to each run.
- The regression job runs one service process per worker, so it is slow. Its duration is not measured yet. The timeout of 40 minutes is a starting value.
- A merge can be followed by a red regression run on main. The team must treat that as a stop signal for the next merge, which this ADR does not enforce.
- Python 3.12 is the only version tested in the default option (D8). 3.15, the measured version, is not in CI until the user chooses Option B or C.
- The OpenAPI linter does not check style. Style issues stay visible only in review.

Follow-up work (after acceptance):
1. qa-automation writes `.github/workflows/ci.yml` with all jobs (C9). The file follows D1 to D13. Action pinning uses real SHAs looked up at implementation time.
2. Agent definitions and `qa/README.md` are aligned with this ADR (done in the pass of 2026-12-10, see Conflicts).
3. Set the five required status checks in GitHub branch protection (user).
4. Measure job durations on the first runs and propose timeouts from them.
5. Add a Dependabot configuration for GitHub Actions (optional).

## Conflicts and their resolution

Found during the design review, and resolved in a pass of 2026-12-10 on the user's instruction to resolve them. Accepted ADRs were not edited.

- **C1. Workflow file name.** Resolved: `ci.yml`. `qa-automation.md`, `qa-reviewer.md` and `qa/README.md` now name `ci.yml`.
- **C2. qa-automation pipeline spec.** Resolved: the "Pipeline" section of `qa-automation.md` now follows D1 to D13. No Docker, no Chromium until the UI job, nightly and process job included.
- **C3. CLAUDE.md status line.** Resolved: CLAUDE.md now says ADR-0001 to ADR-0012 are Accepted and ADR-0013 is Proposed, that `qa/` exists, and that the service requires Python `>=3.12` (3.15 verified).
- **C4. Process job on on-demand runs.** Resolved: included, as in `test-automation.md` section 10. This changes ADR-0006 decision 10 at one point. ADR-0006 is not edited; this ADR records the change. OI-39 still asks for confirmation.
- **C5. Marker list.** Resolved: `br("BR-n")` added to `test-automation.md` section 8.
- **C6. Results folder.** Resolved: JUnit XML goes to `../test-results/qa/junit-qa.xml`, the folder that ADR-0006 section 11 names. `qa/pytest.ini` and `qa/README.md` are updated.
- **C7. Service pyproject path.** No action. This ADR uses the real paths.
- **C8. Node versus Python for the linter.** Not a conflict. Still for the user to accept (OI-36).
- **C9. Owner of `ci.yml`.** Found in this pass. D1 gave the service jobs to `developer`, but the `developer` write hook allows only `services/`. Resolved: `qa-automation` owns the whole file, service jobs included. The commands come from the service README.

## Open items

| ID | Item | Owner | Blocks |
|----|------|-------|--------|
| OI-25 | **Decided: Option A.** Python 3.12 only in every job. Option B (add 3.15) can be decided later as a change to this ADR. | user | — |
| NEW-7 | **Decided: Option 2.** The seed password is generated per run by the harness. No GitHub Secret is needed. | user | — |
| OI-26 | **Decided: strict `xfail`.** A quarantined test is `xfail(strict=True)` with a BUG-NNN reason (D12). | user | — |
| OI-36 | **Decided: openapi-spec-validator**, checking `docs/architecture/openapi/user-service.yaml` only. `photo-service.yaml` and `catalog-booking-service.yaml` are added to the list in a later change, after the architect confirms their specs are accepted. | user | — |
| OI-37 | **Open, user action.** Set the five merge-blocking job names as required status checks in GitHub branch protection. The file name is decided: `ci.yml` (C1). | user | Required checks |
| OI-38 | **Decided: keep the declared ranges.** No constraints file now. Ruff and mypy are pinned to exact versions in the workflow, because a new release can fail the checks without any code change. | user | — |
| OI-39 | **Decided:** `qa-regression` and `qa-process` do not block a merge. Nightly run at 02:00 UTC. The process job also runs on demand (C4). | user | — |

Conflicts C1 to C9 are resolved as listed above. The open items in this table are decisions, not conflicts, and they stay open until the user answers them.

## Not verified in this review

- No workflow has been run. No file under `.github/` exists or was written by this review.
- The SHAs and tags for the actions, the exact linter version, and the availability of Python 3.15 in `actions/setup-python` were not checked. They are checked at implementation time.
- The GitHub-hosted runner image (`ubuntu-24.04`) and its SQLite version were not checked on a live runner.
- The durations and timeouts in D3 are estimates. They are not measured.
