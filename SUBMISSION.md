# VoxSentinel — AI-Powered Voice Agent Safety Monitoring and Invariant Verification

**Tagline:** Listen. Verify. Protect.  
**Challenge:** Yubi Engineering Campus Challenge, Problem 4

**Candidate Name:** [Full name]  
**Institution & Roll Identifier:** [College | Roll number]  
**GitHub Repository Link:** [URL]  
**Target Commit Hash:** [SHA]

## 1. Problem Definition
Build a validation framework to continuously audit autonomous voice-agent conversations at the stated scale of 100,000 daily calls, identifying policy violations and safety breaches with traceable evidence.

## 2. Solution Approach with Use Case
A transcript is submitted with a unique call ID and ordered speaker turns. The API validates the payload, evaluates agent turns against versioned policies, calculates a risk score, and persists findings. An identical replay returns the original audit; a conflicting replay using the same call ID is rejected.

## 3. User Interface
The prototype exposes interactive API documentation at `/docs`. [Describe dashboard only if implemented.]

## 4. System Architecture & Technical Approach
FastAPI and Pydantic provide typed ingestion and schema validation. A deterministic rule engine performs explicit policy checks. A semantic-evaluator interface allows contextual model-based checks to be added without making an LLM the final authority for critical controls. SQLite stores audit results; a canonical SHA-256 payload hash supports idempotency and conflict detection.

## 5. Invariants, Concurrency & Edge Conditions
- Invalid input is rejected before processing.
- Customer speech is not treated as an agent policy violation by the deterministic rules.
- Identical replays are idempotent.
- Conflicting content for an existing call ID is rejected.
- Findings retain rule ID, severity, evidence, and turn index.
- [Add test evidence and any additional invariants actually implemented.]

## 6. Empirical Benchmarks & Performance Metrics
### Empirical Benchmarks

All benchmarks were conducted locally on a Windows 11 laptop using Python 3.11.8, SQLite, FastAPI TestClient, and 5 worker threads unless otherwise specified.

**Sequential engine and database benchmark**

- 1,000 calls per run; three runs.
- Average throughput: 124.48 calls/second.
- Average latency across runs: approximately 7.98 ms.
- All 3,000 records were successfully stored.

**Concurrent engine and database benchmark**

- 1,000 calls with 5, 10, and 20 worker threads.
- Throughput: 135.92, 142.85, and 152.49 calls/second, respectively.
- At 5 workers, P95 and P99 latency were 104.29 ms and 185.55 ms.
- At 20 workers, P95 and P99 increased to 606.62 ms and 2,437.88 ms.
- All tested records were stored successfully. Higher concurrency produced diminishing throughput gains and significantly increased tail latency.

**HTTP API benchmarks**

- Concurrent POST: 500 requests per run, three runs; average throughput 118.73 requests/second. All 1,500 requests returned HTTP 200.
- Concurrent GET: 500 requests; throughput 502.14 requests/second. All requests returned HTTP 200.
- Mixed workload: 250 GET and 250 POST requests per run, three runs; average combined throughput 190.05 requests/second. All 1,500 requests returned HTTP 200.
- In the mixed workload, average POST P95 latency across runs was approximately 105.72 ms, while GET P95 averaged approximately 27.49 ms.

**Limitations and interpretation**

These are local, in-process prototype benchmarks, not production deployment or network-throughput measurements. They do not establish capacity for 100,000 daily calls under real traffic patterns. SQLite write contention is visible as concurrency increases. Production deployment would require load testing with a network server, durable scalable storage, monitoring, and capacity testing under representative burst traffic.
## 7. Trade-Off Analysis & Scalability Limits
The prototype favors deterministic behavior and low operational complexity over distributed infrastructure. At 10× traffic, SQLite and synchronous request processing become bottlenecks. A production evolution would add a durable queue, horizontally scaled workers, managed relational storage, partitioning/retention, and backpressure.

## 8. AI Assistance Audit Log
[Name the actual AI assistants and developer tools used. Include one real flawed suggestion/assumption, how it was diagnosed, and the fix.]
