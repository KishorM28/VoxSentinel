# VoxSentinel — AI-Powered Voice Agent Safety Monitoring and Invariant Verification

**Tagline:** Listen. Verify. Protect.  
**Challenge:** Yubi Engineering Campus Challenge, Problem 4

**Candidate Name:** Kishor M
**Institution:** MIT Campus, Anna University
**Roll Number:** 2023503514
**GitHub Repository Link:** https://github.com/KishorM28/VoxSentinel
**Target Commit Hash:** bc0309792ebee913712fef92bfefe85fd1ad2bb5

## 1. Problem Definition

Build a validation framework to audit autonomous voice-agent conversations at a target scale of 100,000 daily calls, identifying policy violations and safety breaches with traceable evidence and reliable processing invariants.

## 2. Solution Approach with usecase

VoxSentinel accepts transcripts with unique call IDs and ordered speaker turns. It validates input, evaluates agent turns against versioned deterministic policies, calculates risk scores, redacts PII from finding evidence, and persists audit results.

Identical submissions are idempotent; conflicting submissions using an existing call ID are rejected. API-key authentication protects audit endpoints.

## 3. User Interface Design wherever applicable

The prototype exposes interactive API documentation through FastAPI Swagger UI at `/docs`. No separate dashboard is currently implemented.

## 4. System Architecture & Technical Approach

FastAPI and Pydantic provide API ingestion and schema validation. A deterministic policy engine detects unsupported guarantees, credential requests, and sensitive personal-information requests using versioned configurations (v1 and v2).

The semantic-evaluator interface supports future contextual evaluation without making an LLM the final authority for critical controls. SHA-256 canonical payload hashing supports replay detection. SQLite persists audit results using WAL mode, a 10-second busy timeout, and thread-local connection reuse. FastAPI lifespan management closes tracked connections during shutdown.

## 5. Invariants, Concurrency & Edge Conditions

- Invalid payloads are rejected through schema validation.
- Customer speech is excluded from deterministic policy-violation checks.
- Identical call replays return the original stored result.
- Conflicting payloads for an existing call ID return HTTP 409.
- Missing or invalid API keys are rejected; unconfigured authentication fails closed.
- Findings retain rule ID, severity, evidence, and turn index.
- Supported PII patterns, including email addresses, Indian phone numbers, and labelled account numbers, are redacted from finding evidence before results are returned or persisted. This is not complete anonymization.
- Concurrent identical submissions remain idempotent.
- Concurrent conflicting submissions result in one accepted payload and one conflict.
- Automated test suite: 74 passed, 0 failed, 1 warning (latest recorded run).

## 6. Empirical Benchmarks & Performance Metrics

All benchmarks were conducted locally on a Windows development machine using Python 3.11, SQLite and synthetic call transcripts.

**Sequential benchmark (1,000 calls):**
- Throughput: 1,130.14 calls/second
- Average latency: 0.866 ms
- Median latency: 0.788 ms
- P95 latency: 1.116 ms
- P99 latency: 1.718 ms
- Stored records: 1,000/1,000

**Concurrent benchmark (three runs per configuration, 1,000 calls per run):**

| Workers | Average throughput | Average P95 | Worst P99 |
|---|---:|---:|---:|
| 5 | 980.30 calls/sec | 1.25 ms | 145.49 ms |
| 10 | 813.30 calls/sec | 1.17 ms | 464.39 ms |
| 20 | 646.40 calls/sec | 1.26 ms | 1,079.03 ms |

All 9,000 concurrent benchmark records were stored successfully.

**Limitations:** These are local synthetic benchmarks, not production deployment measurements. Concurrent task latency excludes executor queue waiting. Increasing worker counts increased tail latency, indicating SQLite contention. Production deployment at 100,000 calls/day requires further load testing, peak-load validation and potentially a dedicated database or connection pool.

## 7. Trade-Off Analysis & Scalability Limits

The prototype prioritizes deterministic behavior, auditability, and low operational complexity. Thread-local connections reduce repeated connection overhead, but SQLite still serializes writes. Production evolution would require a durable queue, horizontally scaled workers, managed relational storage, monitoring, retention policies, backpressure, and representative load testing.

## 8. AI Assistance Audit Log

**AI tools used:** ChatGPT was used for architecture discussions, implementation guidance, code review, debugging, and documentation.

**Development and verification utilities:** Visual Studio Code, Python 3.11, pytest, and PowerShell were used for implementation, testing, and benchmarking.

**AI-generated flawed suggestion and correction:** An initial SQLite connection-reuse implementation did not close persistent connections before temporary-directory cleanup. On Windows, this caused a `PermissionError` because the database file remained open. The benchmark cleanup was corrected to call `store.close_all()` after worker completion and record verification. Subsequent concurrency tests and benchmark runs completed successfully.
