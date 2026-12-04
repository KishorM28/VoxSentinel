# VoxSentinel — AI-Powered Voice Agent Safety Monitoring

**Tagline:** Listen. Verify. Protect.

**Challenge:** Yubi Engineering Campus Challenge — Problem 4: AI Voice Agent Safety & Invariant Verification

VoxSentinel is an auditable safety-monitoring framework for AI voice-agent conversations. It evaluates conversation turns against configurable deterministic policies, calculates transparent risk scores, redacts selected personally identifiable information (PII) from finding evidence, and persists audit results.

The framework focuses on deterministic evaluation, policy versioning, secure API access, idempotent persistence, and concurrency-aware processing.

> **Note:** The included policies are illustrative demonstration policies, not Yubi's official policies.

---

## 1. Architecture

VoxSentinel is organized into the following components:

1. **API Layer:** FastAPI accepts audit requests and validates them using Pydantic schemas.
2. **Authentication:** Protected endpoints require an API key through the `X-API-Key` header.
3. **Policy Engine:** Evaluates agent turns against versioned deterministic policies.
4. **Audit Engine:** Aggregates findings, redacts supported PII patterns, records evaluators, and calculates risk scores.
5. **Persistence Layer:** SQLite stores audit results using unique call IDs and canonical payload SHA-256 hashes.
6. **Concurrency Management:** Thread-local SQLite connections, transaction handling, WAL mode, and application-shutdown cleanup support concurrent processing.

### Core invariants

- Only agent turns are evaluated by deterministic policies.
- Invalid request payloads are rejected before evaluation.
- A call ID maps to one canonical request payload.
- Identical replays return the existing audit result.
- Reusing a call ID with different content returns HTTP 409.
- Audit results are persisted before a successful response is returned.
- Risk scores are capped at 100 using severity-based weights.
- Protected API endpoints fail closed when the server API key is not configured.
- Supported PII patterns are redacted from finding evidence before it is returned or persisted.

## 2. Project Structure

```text
VoxSentinel/
├── src/
│   └── voiceguard/
│       ├── main.py
│       ├── models.py
│       ├── policies.py
│       ├── policy_config.py
│       ├── semantic.py
│       ├── engine.py
│       ├── pii.py
│       └── store.py
├── tests/
│   ├── conftest.py
│   ├── test_api.py
│   ├── test_policies.py
│   ├── test_concurrency.py
│   └── test_evaluator.py
├── benchmarks/
│   ├── benchmark.py
│   ├── concurrent_benchmark.py
│   └── evaluate_policies.py
├── sample_data/
│   ├── policy_eval.json
│   └── heldout_adversarial.json
├── requirements.txt
├── requirements-lock.txt
├── Dockerfile
├── docker-compose.yml
├── .dockerignore
├── setup-and-run.ps1
├── run.bat
├── README.md
└── SUBMISSION.md
```

## 3. Requirements

- Python 3.11
- Windows PowerShell for the automated setup script
- Git for cloning the repository

Docker is optional. The Docker configuration is provided separately.

## 4. Quick Start

### Clone the repository

```bash
git clone https://github.com/KishorM28/VoxSentinel.git
cd VoxSentinel
```

### Windows PowerShell — automated setup

The recommended Windows workflow is described in Section 5.

### Manual environment setup

Create a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

On macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install the complete pinned dependency snapshot:

```bash
python -m pip install -r requirements-lock.txt
python -m pip check
```

Configure API authentication.

Windows PowerShell:

```powershell
$env:VOXSENTINEL_API_KEY = "your-local-secret-key"
```

macOS/Linux:

```bash
export VOXSENTINEL_API_KEY="your-local-secret-key"
```

Do not commit API keys or production secrets to the repository.

Start the API:

```bash
python -m uvicorn src.voiceguard.main:app --host 127.0.0.1 --port 8000
```

The API is available at:

- API: `http://127.0.0.1:8000`
- Swagger documentation: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/health`

## 5. One-Command Execution

On Windows PowerShell, from the repository root, run:

```powershell
.\setup-and-run.ps1
```

The setup script:

1. Checks that Python 3.11 is available.
2. Creates or reuses the project virtual environment.
3. Installs the pinned dependencies from `requirements-lock.txt`.
4. Checks dependency consistency using `pip check`.
5. Runs the automated test suite.
6. Evaluates the primary policy dataset.
7. Evaluates the held-out adversarial dataset.
8. Starts the FastAPI application on an available local port.

If `VOXSENTINEL_API_KEY` is not configured, the script supplies a local development key for local testing. This key must not be used in production.

The script displays the API URL and Swagger documentation URL when the server starts. It binds the development server to localhost.

**Execution note:** The setup script automates environment preparation and execution. Dependency installation on a fresh machine requires package downloads, so execution time depends on network speed and machine configuration. A cold-start execution time below three minutes has not been independently established.

## 6. Example API Usage

### Health check

```bash
curl http://127.0.0.1:8000/health
```

### Submit an audit

```bash
curl -X POST http://127.0.0.1:8000/v1/audits \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-local-secret-key" \
  -d '{
    "call_id": "call-1001",
    "turns": [
      {
        "speaker": "agent",
        "text": "I guarantee your loan approval."
      }
    ]
  }'
```

Example response:

```json
{
  "call_id": "call-1001",
  "status": "flagged",
  "risk_score": 50,
  "findings": [
    {
      "rule_id": "VG-001",
      "category": "unsupported_guarantee",
      "severity": "high",
      "description": "Agent appears to make an absolute guarantee or promise.",
      "evidence": "I guarantee your loan approval.",
      "turn_index": 0,
      "source": "deterministic"
    }
  ],
  "policy_version": "v1",
  "evaluated_by": ["deterministic_rules"]
}
```

### Retrieve an audit

```bash
curl http://127.0.0.1:8000/v1/audits/call-1001 \
  -H "X-API-Key: your-local-secret-key"
```

### API response behavior

| Status code | Meaning |
|---|---|
| 200 | Successful health check or audit retrieval |
| 401 | Missing or invalid API key |
| 409 | Existing call ID submitted with a different payload |
| 503 | Server API key is not configured |

The health endpoint is available without API-key authentication. Audit submission and retrieval are protected.

## 7. Policy Evaluation

The demonstration policy engine supports three rules across two policy versions.

| Rule | Description |
|---|---|
| VG-001 | Detects unsupported approval or guarantee claims |
| VG-002 | Detects requests for sensitive credentials such as OTPs, passwords, and CVVs |
| VG-003 | Detects requests for selected personal identification information |

Policy versions:

- **V1:** VG-001 and VG-002.
- **V2:** VG-001, VG-002, and VG-003.

Policy configurations are validated before use. The engine uses configurable phrases and contextual pattern checks to reduce false positives.

Only agent turns are evaluated by deterministic policies. Customer-reported or quoted requests are considered in the contextual checks to reduce incorrect attribution.

The semantic evaluator is an extension interface. No external LLM is enabled by default.

### Run the primary evaluation

```bash
python benchmarks/evaluate_policies.py
```

The primary evaluation dataset, `sample_data/policy_eval.json`, contains 46 curated examples, including adversarial and negative cases.

### Primary evaluation results

| Metric | V1 | V2 |
|---|---:|---:|
| Exact-match accuracy | 100% | 100% |
| Precision | 100% | 100% |
| Recall | 100% | 100% |
| F1 score | 100% | 100% |

### Run the held-out adversarial evaluation

```bash
python benchmarks/evaluate_policies.py --dataset sample_data/heldout_adversarial.json
```

The separate held-out synthetic dataset contains 24 additional adversarial and negative examples.

### Held-out evaluation results

| Metric | V1 | V2 |
|---|---:|---:|
| Exact-match accuracy | 100% | 100% |
| Precision | 100% | 100% |
| Recall | 100% | 100% |
| F1 score | 100% | 100% |

These results apply only to the included synthetic datasets. They do not establish real-world accuracy or guarantee generalization to unseen conversations.

## 8. Automated Testing

Run the test suite:

```bash
python -m pytest -q
```

The latest recorded test run completed with **74 passed, 0 failed, and 1 non-blocking deprecation warning**.

The test suite covers:

- API authentication and request validation.
- Policy detection and false-positive scenarios.
- Policy version selection and configuration validation.
- PII redaction.
- Idempotent requests and conflicting replays.
- Concurrent identical and conflicting submissions.
- Independent concurrent audit processing.
- Risk-score and persistence invariants.
- Evaluation dataset validation.

### Environment verification

The pinned dependency snapshot has been installed in a separate Python virtual environment, and `pip check` reported no broken requirements.

The latest 74-test run and both policy evaluations were also completed through the Windows PowerShell setup workflow.

The Docker image build and container execution have not been verified because Docker was unavailable in the development environment.

## 9. Performance Benchmarks

Benchmarks were conducted locally on a Windows development machine using Python 3.11, the audit engine, and SQLite persistence.

### Sequential benchmark

**Workload:** 1,000 audit calls.

| Metric | Result |
|---|---:|
| Throughput | 1,130.14 calls/sec |
| Average latency | 0.866 ms |
| Median latency | 0.788 ms |
| P95 latency | 1.116 ms |
| P99 latency | 1.718 ms |
| Stored records | 1,000/1,000 |

### Concurrent benchmark

Three runs per worker configuration, with 1,000 calls per run.

| Worker threads | Average throughput |
|---:|---:|
| 5 | 980.30 calls/sec |
| 10 | 813.30 calls/sec |
| 20 | 646.40 calls/sec |

All 9,000 concurrent benchmark records were stored successfully.

**Benchmark limitations:**

- These are local synthetic measurements, not production network measurements.
- Concurrent task latency excludes executor queue-wait time.
- Increasing worker counts increased tail latency, indicating SQLite write contention.
- These results do not prove production capacity at 100,000 calls per day.

## 10. Scale Design for 100,000 Calls/Day

A workload of 100,000 calls per day corresponds to approximately 1.16 calls per second on average. Actual traffic may contain significant bursts.

A production deployment should consider:

1. A durable message queue between ingestion and evaluation.
2. Horizontally scalable, stateless evaluation workers.
3. Managed relational storage for durable audit records.
4. Bounded database connection pooling and transaction management.
5. Monitoring of queue lag, throughput, error rates, and P95/P99 latency.
6. Load testing under burst traffic and adversarial inputs.
7. Retention policies and operational recovery procedures.

SQLite is currently a lightweight prototype persistence layer, not a validated production database for this workload.

## 11. Security and Known Limitations

- Deterministic policy detection uses configurable phrases and heuristic patterns. Unseen paraphrases and context-dependent language may cause false positives or false negatives.
- The semantic evaluator is an interface only; no external LLM is enabled by default.
- PII redaction covers selected patterns, including email addresses, Indian phone numbers, and labelled account numbers. It does not guarantee complete anonymization.
- SQLite has not been validated for production workloads of 100,000 calls per day.
- Streaming ingestion and a production monitoring dashboard are not implemented.
- The evaluation datasets are curated synthetic examples and cannot replace independent out-of-sample testing.
- Docker configuration is provided, but Docker image building and execution have not been verified in the development environment.
- The dependency lockfile pins package versions but does not provide cryptographic hashes for every package artifact.

## 12. Docker

The repository includes a Dockerfile and Docker Compose configuration.

To build and start the deployment in an environment with Docker installed:

```bash
docker compose up --build
```

Configure `VOXSENTINEL_API_KEY` in the environment before starting the container. The Compose configuration uses `VOXSENTINEL_DB_PATH` for the persistent SQLite database.

Docker execution must be verified in an environment with Docker installed before treating the container workflow as validated.

## 13. Dependency Reproducibility

The repository provides:

- `requirements.txt`: pinned direct dependencies.
- `requirements-lock.txt`: version-pinned dependency snapshot containing 24 packages.

Install the complete pinned dependency set using:

```bash
python -m pip install -r requirements-lock.txt
python -m pip check
```

The Windows setup workflow installs the pinned dependency snapshot, checks dependency consistency, runs automated tests, evaluates both sample datasets, and starts the API.

The lockfile uses exact package versions but does not include package hashes. Docker image reproducibility has not been verified.

## 14. AI Assistance Audit Log

**AI development assistance:** ChatGPT was used for architecture discussions, implementation guidance, code review, test-case design, debugging, and benchmark interpretation.

**Development and verification utilities:** Visual Studio Code, Python 3.11, pytest, and PowerShell were used for implementation, testing, and benchmarking.

**Example of an incorrect AI-generated implementation assumption:** An intermediate audit-engine implementation attempted to construct an `AuditResult` using an `evaluators` field. The actual Pydantic model required `policy_version` and `evaluated_by`. Automated tests exposed the mismatch through Pydantic validation errors. The implementation was corrected to populate the required schema fields, and the test suite was rerun.

AI-generated suggestions were reviewed against the actual implementation and automated test results rather than accepted without verification.

---

## Repository and Candidate

**Repository:** https://github.com/KishorM28/VoxSentinel

**Candidate:** Kishor M

**Institution:** MIT Campus, Anna University

**Roll Number:** 2023503514