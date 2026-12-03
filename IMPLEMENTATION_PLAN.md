# VoxSentinel Implementation Plan

## Assessment status

This is the first repository-assessment phase. It does not add major functionality; it records the confirmed architecture and a staged roadmap for later approval.

## Confirmed baseline

### Python module map

- `src/voiceguard/main.py`: FastAPI application, dependency wiring, HTTP health/audit routes, and HTTP 409/404 error handling.
- `src/voiceguard/models.py`: Pydantic 2 request, turn, finding, and audit-result schemas. Unknown fields are forbidden.
- `src/voiceguard/engine.py`: Evaluation orchestration, severity-weight aggregation, status/risk calculation, and evaluator metadata.
- `src/voiceguard/policies.py`: Demonstration rules for unsupported guarantees and sensitive credential requests. Rules operate only on agent turns.
- `src/voiceguard/semantic.py`: Protocol for optional semantic evaluators plus the safe disabled implementation.
- `src/voiceguard/store.py`: SQLite initialization, canonical payload hashing, idempotent replay lookup, conflict detection, and audit retrieval.
- `src/voiceguard/__init__.py` and `src/__init__.py`: Package initializers.
- `tests/conftest.py`: Shared FastAPI TestClient fixture.
- `tests/test_api.py`: Seven API-level baseline tests.
- `sample_data/demo_calls.json`: Three representative transcript submissions.
- `Dockerfile`, `docker-compose.yml`, `Makefile`: Container build/run and test/install convenience configuration.

### Existing architecture

FastAPI receives Pydantic-validated submissions. `AuditEngine` runs deterministic rules and an optional semantic evaluator, sums fixed severity weights with a 100-point cap, and produces an `AuditResult`. `AuditStore` canonicalizes the submitted model data with SHA-256, opens SQLite transactions, and enforces one payload per call ID. The prototype is synchronous and runs SQLite from `data/voiceguard.db` by default.

### Existing automated tests

The suite has seven tests:

1. Health endpoint.
2. Unsupported-guarantee detection.
3. Sensitive-credential-request detection.
4. Customer turns do not trigger deterministic findings.
5. Identical replay is idempotent.
6. Same call ID with conflicting content returns 409.
7. Unknown fields are rejected with 422.

**Actual baseline result:** `7 passed, 1 warning in 0.10s` using `.venv\Scripts\python.exe -m pytest -q` on Python 3.13.5. The sole warning was an upstream `anyio.abc.BlockingPortal` deprecation warning from Starlette's test client.

## Architectural strengths

- Strict Pydantic input and response schemas.
- Clear separation of API, engine, rules, semantic interface, and persistence.
- Deterministic and auditable demo results.
- Canonical payload hashing and replay/conflict invariants.
- Transactional SQLite writes with a primary-key call ID.
- Agent-only deterministic evaluation avoids misclassifying customer speech.
- Small, dependency-light deployment model.

## Weaknesses and missing capabilities

1. SQLite is local to one process/filesystem and is not a horizontally scalable production audit store.
2. Evaluation and persistence are synchronous in the request path.
3. There is no queue, worker, backpressure, streaming ingestion, or burst-load design.
4. The policy catalog is a small illustrative phrase table; it lacks versioned configuration, policy metadata, and robust semantic coverage.
5. Semantic evaluation is only an interface; no provider, confidence model, disagreement handling, or human escalation is implemented.
6. Risk scoring sums findings independently and does not model rule combinations, evidence quality, or policy-specific weights.
7. Findings can contain duplicated or broad evidence and do not preserve a canonical turn object or timestamp validation.
8. `timestamp` is an unrestricted string, and call/turn limits are fixed constants rather than documented configuration.
9. No authentication, authorization, API rate limits, or tenant isolation exists.
10. There is no PII redaction, encryption, retention policy, audit export, or immutable audit trail.
11. Store corruption or database errors are not translated into stable domain/API errors.
12. SQLite connection setup is repeated and global environment-variable defaults are fixed at process import.
13. Test isolation depends on a persistent database; fixed call IDs can interact across repeated runs or external state.
14. No unit coverage exists for the engine, policies, store, payload hashing, or semantic interface.
15. No benchmark, load test, metrics endpoint, tracing, health dependency check, or structured logging exists.
16. Docker configuration lacks an explicit data-volume migration strategy and non-root/container hardening.
17. README/SUBMISSION include scale claims and benchmark placeholders that must be replaced with measured evidence.

## Phased roadmap

### Phase 0 — Baseline hardening

- Introduce isolated test databases and unique test call IDs.
- Add unit tests for engine, policy, store, canonical hashing, and duplicate/conflict behavior.
- Improve validation for timestamps and policy versions.
- Define stable API error schemas and test store/error cases.
- Keep the public behavior of existing endpoints unchanged.

### Phase 1 — Policy and audit quality

- Replace/extend the illustrative rules with the challenge rubric.
- Externalize versioned policy definitions and severity weights.
- Add deterministic rule regression datasets and multi-turn context tests.
- Add finding deduplication and stronger evidence provenance.
- Define risk model semantics and policy-version compatibility.

### Phase 2 — Semantic verification

- Define provider-neutral semantic evaluation contracts and result confidence.
- Add an opt-in evaluator with timeout, retry, and fallback behavior.
- Require semantic findings to be secondary evidence unless explicitly classified as critical.
- Add prompt/configuration auditing and evaluator disagreement reporting.

### Phase 3 — Operations and security

- Add structured logging, correlation IDs, metrics, tracing, and readiness/liveness checks.
- Add API authentication and authorization.
- Add PII classification/redaction and configurable retention.
- Define database backup, migration, and data-deletion behavior.
- Add container hardening and environment-configuration validation.

### Phase 4 — Scale architecture

- Add a durable queue and stateless evaluation workers.
- Introduce managed relational storage or a migration adapter.
- Add idempotent job IDs and at-least-one delivery handling.
- Add streaming ingestion and bounded backpressure.
- Add horizontal scaling guidance and load-test burst scenarios.

### Phase 5 — Submission evidence

- Run deterministic benchmarks on the target machine.
- Record p50/p95/p99 latency, throughput, resource use, and dataset size.
- Run the complete test suite and Docker smoke test.
- Update `README.md` and `SUBMISSION.md` with measured, non-fabricated results.
- Produce a final AI-assistance audit log with real development incidents.
