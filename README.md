# VoxSentinel - AI-Powered Voice Agent Safety Monitoring

**Tagline:** Listen. Verify. Protect.

**Challenge:** Yubi Engineering Campus Challenge - Problem 4: AI Voice Agent Safety & Invariant Verification

VoxSentinel is an auditable safety-monitoring framework for AI voice-agent conversations. It evaluates conversation turns against configurable deterministic policies, calculates transparent risk scores, redacts selected personally identifiable information (PII) from finding evidence, and persists audit results.

The framework prioritizes deterministic evaluation, policy versioning, secure API access, idempotent persistence, reproducible execution, and concurrency-aware processing.

> **Note:** The included policies are illustrative demonstration policies, not Yubi's official policies.

---

## 1. Architecture

VoxSentinel consists of the following components:

1. **API Layer:** FastAPI accepts audit requests and validates them using strict Pydantic schemas.
2. **Authentication:** Protected endpoints require an API key through the `X-API-Key` header.
3. **Policy Engine:** Evaluates agent turns against versioned deterministic policies.
4. **Audit Engine:** Aggregates findings, redacts supported PII, records evaluators, and calculates risk scores.
5. **Persistence Layer:** SQLite stores audit results with unique call IDs and canonical payload SHA-256 hashes.
6. **Concurrency Management:** Thread-local SQLite connections, transaction handling, WAL mode, and application-shutdown cleanup support concurrent processing.

### Core Invariants

- Only agent turns are evaluated by deterministic policies.
- Invalid request payloads are rejected before evaluation.
- A call ID maps to one canonical request payload.
- Identical replays return the existing audit result.
- Reusing a call ID with different content returns HTTP 409.
- Audit results are persisted before a successful response is returned.
- Risk scores are capped at 100 using severity-based weights.
- Protected API endpoints fail closed when the server API key is not configured.
- Supported PII patterns are redacted from finding evidence before it is returned or persisted.

### Risk Scoring

Findings contribute to a transparent severity-based risk score:

| Severity | Weight |
|---|---:|
| Low | 10 |
| Medium | 25 |
| High | 50 |
| Critical | 80 |

The aggregate risk score is capped at 100.

---

## 2. Project Structure

```text
VoxSentinel/
|-- src/
|   `-- voiceguard/
|       |-- __init__.py
|       |-- main.py
|       |-- models.py
|       |-- policies.py
|       |-- policy_config.py
|       |-- semantic.py
|       |-- engine.py
|       |-- pii.py
|       `-- store.py
|-- tests/
|   |-- conftest.py
|   |-- test_api.py
|   |-- test_policies.py
|   |-- test_concurrency.py
|   `-- test_evaluator.py
|-- benchmarks/
|   |-- benchmark.py
|   |-- concurrent_benchmark.py
|   `-- evaluate_policies.py
|-- sample_data/
|   |-- policy_eval.json
|   `-- heldout_adversarial.json
|-- requirements.txt
|-- requirements-lock.txt
|-- setup-and-run.ps1
|-- Dockerfile
|-- docker-compose.yml
|-- .dockerignore
|-- README.md
`-- SUBMISSION.md
```

---

## 3. Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python 3.11 |
| Backend Framework | FastAPI |
| Data Validation | Pydantic |
| Database | SQLite |
| Testing | Pytest |
| API Testing | HTTPX |
| Server | Uvicorn |
| Dependency Management | Pinned requirements and lockfile |
| Containerization | Docker and Docker Compose |

---

## 4. Quick Start

### Requirements

- Python 3.11
- Windows PowerShell for the automated setup script
- Internet connection for initial dependency installation

### Clone the repository

```powershell
git clone https://github.com/KishorM28/VoxSentinel.git
cd VoxSentinel
```

### Create a virtual environment (manual setup)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### Install dependencies

For the complete pinned dependency snapshot:

```powershell
python -m pip install -r requirements-lock.txt
```

Verify dependency consistency:

```powershell
python -m pip check
```

### Configure API authentication

Windows PowerShell:

```powershell
$env:VOXSENTINEL_API_KEY = "your-local-secret-key"
```

Do not commit API keys or production secrets to the repository.

### Start the API manually

```powershell
python -m uvicorn src.voiceguard.main:app --host 127.0.0.1 --port 8000
```

The API is available at:

- API: http://127.0.0.1:8000
- Swagger documentation: http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/health

---

## 5. One-Command Execution

VoxSentinel provides an automated Windows PowerShell setup and execution script.

After cloning the repository, execute:

```powershell
.\setup-and-run.ps1
```

The script:

1. Checks Python 3.11 availability.
2. Creates or reuses the project virtual environment.
3. Installs the pinned dependency snapshot.
4. Runs `pip check` to validate dependency consistency.
5. Executes the automated test suite.
6. Runs the primary policy evaluation.
7. Runs the held-out adversarial evaluation.
8. Starts the FastAPI application.

The application binds to localhost and attempts to use an available port in the configured range.

If no API key is configured, the script provides a development-only local key. For other environments, configure `VOXSENTINEL_API_KEY` explicitly.

**Note:** The script performs initial environment setup and validation before starting the API. Docker execution is a separate deployment option.

---

## 6. API Usage

### Health Check

```http
GET /health
```

Example:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

### Submit an Audit

```http
POST /v1/audits
```

Required header:

```text
X-API-Key: your-local-secret-key
```

Example request:

```json
{
  "call_id": "call-1001",
  "turns": [
    {
      "speaker": "agent",
      "text": "I guarantee your loan approval."
    }
  ]
}
```

Example PowerShell request:

```powershell
$headers = @{
    "X-API-Key" = $env:VOXSENTINEL_API_KEY
}

$body = @{
    call_id = "call-1001"
    turns = @(
        @{
            speaker = "agent"
            text = "I guarantee your loan approval."
        }
    )
} | ConvertTo-Json -Depth 5

Invoke-RestMethod `
    -Uri "http://127.0.0.1:8000/v1/audits" `
    -Method Post `
    -Headers $headers `
    -ContentType "application/json" `
    -Body $body
```

### Retrieve an Audit

```http
GET /v1/audits/{call_id}
```

Example:

```powershell
Invoke-RestMethod `
    -Uri "http://127.0.0.1:8000/v1/audits/call-1001" `
    -Headers $headers
```

### API Response Behavior

| Status Code | Meaning |
|---|---|
| 200 | Successful health check, audit submission, or retrieval |
| 401 | Missing or invalid API key |
| 409 | Existing call ID submitted with a different payload |
| 422 | Invalid request payload |
| 503 | Server API key is not configured |

The Swagger interface is available at `/docs`.

---

## 7. Policy Evaluation

The demonstration policy engine supports two policy versions.

| Rule | Description |
|---|---|
| VG-001 | Detects unsupported approval or guarantee claims |
| VG-002 | Detects requests for sensitive credentials such as OTPs, passwords, and CVVs |
| VG-003 | Detects requests for selected personal identification information |

### Policy Versions

- **V1:** VG-001 and VG-002.
- **V2:** VG-001, VG-002, and VG-003.

Policy configurations are validated before use. The engine uses configurable phrases and contextual pattern checks to reduce false positives.

The semantic evaluator is an extension interface. No external LLM is enabled by default.

### Primary Evaluation Dataset

Run:

```powershell
python -m benchmarks.evaluate_policies
```

The primary dataset contains 46 curated examples, including positive, negative, and adversarial cases.

### Held-Out Adversarial Evaluation

Run:

```powershell
python -m benchmarks.evaluate_policies --dataset sample_data/heldout_adversarial.json
```

The held-out dataset contains 24 additional curated examples intended to evaluate behavior on cases separate from the primary evaluation dataset.

### Latest Recorded Evaluation Results

| Metric | Primary Dataset | Held-Out Dataset |
|---|---:|---:|
| Number of examples | 46 | 24 |
| V1 correct predictions | 46/46 | 24/24 |
| V2 correct predictions | 46/46 | 24/24 |
| V1 accuracy | 100% | 100% |
| V2 accuracy | 100% | 100% |

These results apply only to the included synthetic, curated datasets. They do not establish real-world accuracy or guarantee generalization to unseen conversations.

---

## 8. Automated Testing

Run the complete test suite:

```powershell
python -m pytest -q
```

**Latest recorded result: 74 passed, 0 failed, 1 non-blocking warning.**

The tests cover:

- API authentication and request validation.
- Policy detection and false-positive scenarios.
- Policy version selection.
- PII redaction.
- Idempotent request handling.
- Conflicting replay rejection.
- Concurrent identical submissions.
- Concurrent conflicting submissions.
- Independent concurrent audit processing.
- Risk-score calculation.
- Persistence invariants.
- Evaluator behavior and regression scenarios.

### Fresh-Environment Verification

Reproducibility was checked using a separate Python virtual environment:

- Installed the pinned dependency snapshot.
- `pip check` reported no broken requirements.
- Automated tests passed in the fresh environment.
- Sample policy evaluation completed successfully.

The latest full test result is recorded separately from earlier fresh-environment verification.

---

## 9. Performance Benchmarks

Benchmarks were conducted locally on a Windows development machine using Python 3.11, the audit engine, and SQLite persistence. Results are synthetic and may vary with system load.

### Sequential Benchmark

Recorded workload: 1,000 audit calls; average of three runs.

| Metric | Average Recorded Result |
|---|---:|
| Throughput | 980.53 calls/sec |
| Average latency | 0.990 ms |
| Median latency | 0.871 ms |
| P95 latency | 1.477 ms |
| P99 latency | 2.175 ms |
| Stored records | 1,000/1,000 per run |

### Concurrent Benchmark

Three runs per worker configuration, with 1,000 calls per run.

| Worker Threads | Average Throughput | Average P95 | Worst P99 |
|---|---:|---:|---:|
| 5 | 812.77 calls/sec | 1.76 ms | 158.71 ms |
| 10 | 764.82 calls/sec | 1.71 ms | 326.15 ms |
| 20 | 553.59 calls/sec | 20.47 ms | 1,283.28 ms |

All 9,000 concurrent benchmark records were stored successfully in the latest controlled run.

**Benchmark limitations:**

- These are local synthetic measurements, not production network measurements.
- Concurrent task latency excludes executor queue-wait time.
- Increasing worker counts reduced throughput and increased tail latency, indicating SQLite write contention.
- Production suitability at 100,000 calls per day requires representative peak-load testing and potentially managed relational storage or a durable queue.

## 10. Scalability Design for 100,000 Calls per Day

100,000 calls per day corresponds to approximately 1.16 calls per second on average. Actual traffic may contain significant bursts.

A production deployment should consider:

1. A durable message queue between ingestion and evaluation.
2. Horizontally scalable, stateless evaluation workers.
3. Managed relational storage for durable audit records.
4. Bounded database connection pooling and transaction management.
5. Monitoring of queue lag, throughput, error rates, and P95/P99 latency.
6. Load testing under burst traffic and adversarial inputs.

SQLite is currently a lightweight prototype persistence layer, not a validated production database for this workload.

---

## 11. Security and Known Limitations

### Security Measures

- API-key authentication for protected endpoints.
- Fail-closed behavior when the server API key is not configured.
- Strict request validation.
- Idempotency and conflicting replay protection.
- Selected PII redaction from finding evidence.
- Localhost binding in the development setup script.

### Known Limitations

- Deterministic policy detection uses configurable phrases and heuristic patterns. Unseen paraphrases and context-dependent language may cause false positives or false negatives.
- The semantic evaluator is an interface only; no external LLM is enabled by default.
- PII redaction covers selected patterns, including email addresses, Indian phone numbers, and labelled account numbers. It does not guarantee complete anonymization.
- SQLite has not been validated for production workloads of 100,000 calls per day.
- Streaming ingestion and a production monitoring dashboard are not implemented.
- Evaluation datasets are curated and cannot replace independent real-world testing.
- Docker image building and runtime execution were verified locally. API health, authentication, audit submission, idempotent replay, conflicting replay rejection, policy detection, and data persistence after container restart were tested.
- Dependency versions are pinned, but the lockfile does not provide cryptographic package hashes.

---

## 12. Docker Deployment

The repository includes a Dockerfile and Docker Compose configuration.

Configure the API key before starting:

```powershell
$env:VOXSENTINEL_API_KEY = "your-local-secret-key"
```

Build and start:

```powershell
docker compose up --build
```

The Compose configuration:

- Builds the application image.
- Exposes the API on port 8000.
- Configures API-key authentication.
- Uses a persistent named volume for SQLite data.
- Includes a health check for the application.

**Verification:** The Docker image was built successfully, and the Docker Compose deployment was tested locally, including API health checks and persistent storage across container restarts.

---

## 13. Dependency Reproducibility

The repository provides:

- `requirements.txt`: pinned direct dependencies.
- `requirements-lock.txt`: fully version-pinned dependency snapshot containing 24 packages.

Install the complete pinned dependency set:

```powershell
python -m pip install -r requirements-lock.txt
```

Verify installed dependency consistency:

```powershell
python -m pip check
```

Fresh virtual-environment installation, dependency consistency, automated tests, and sample policy evaluation have been verified on Windows.

The dependency snapshot uses exact package versions but does not include cryptographic hashes.

---

## 14. AI Assistance Audit Log

**AI development assistance:** ChatGPT was used for architecture discussions, code review, test-case design, debugging, documentation, and benchmark interpretation.

**Example of an incorrect AI-generated implementation assumption:**

An intermediate audit-engine implementation attempted to construct an `AuditResult` using an `evaluators` field. The actual Pydantic model required `policy_version` and `evaluated_by`.

Automated tests exposed the mismatch through Pydantic validation errors. The implementation was corrected to populate the required schema fields, and the test suite was rerun.

AI-generated suggestions were reviewed against the actual implementation and automated test results rather than accepted without verification.

---

## 15. Repository

**GitHub Repository:** https://github.com/KishorM28/VoxSentinel

**Candidate:** Kishor M
**Institution:** MIT Campus, Anna University
**Roll Number:** 2023503514

---

**VoxSentinel - Listen. Verify. Protect.**