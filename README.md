# VoxSentinel â€” AI-Powered Voice Agent Safety Monitoring

**Tagline:** Listen. Verify. Protect.

**Challenge:** Yubi Engineering Campus Challenge â€” Problem 4: AI Voice Agent Safety & Invariant Verification

VoxSentinel is an auditable safety-monitoring framework for AI voice-agent conversations. It evaluates conversation turns against configurable deterministic policies, calculates transparent risk scores, redacts selected personally identifiable information (PII) from finding evidence, and persists audit results.

The framework prioritizes deterministic evaluation, policy versioning, secure API access, idempotent persistence, and concurrency-aware processing.

> The included policies are illustrative demonstration policies, not Yubi's official policies.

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

## 2. Project Structure

```text
VoxSentinel/
â”œâ”€â”€ src/
â”‚   â””â”€â”€ voiceguard/
â”‚       â”œâ”€â”€ main.py
â”‚       â”œâ”€â”€ models.py
â”‚       â”œâ”€â”€ policies.py
â”‚       â”œâ”€â”€ policy_config.py
â”‚       â”œâ”€â”€ semantic.py
â”‚       â”œâ”€â”€ engine.py
â”‚       â”œâ”€â”€ pii.py
â”‚       â””â”€â”€ store.py
â”œâ”€â”€ tests/
â”‚   â”œâ”€â”€ conftest.py
â”‚   â”œâ”€â”€ test_api.py
â”‚   â”œâ”€â”€ test_policies.py
â”‚   â””â”€â”€ test_concurrency.py
â”œâ”€â”€ benchmarks/
â”‚   â”œâ”€â”€ benchmark.py
â”‚   â”œâ”€â”€ concurrent_benchmark.py
â”‚   â””â”€â”€ evaluate_policies.py
â”œâ”€â”€ sample_data/
â”‚   â””â”€â”€ policy_eval.json
â”œâ”€â”€ requirements.txt
â”œâ”€â”€ requirements-lock.txt
â”œâ”€â”€ Dockerfile
â”œâ”€â”€ docker-compose.yml
â”œâ”€â”€ run.bat
â”œâ”€â”€ README.md
â””â”€â”€ SUBMISSION.md
```

## 3. Quick Start

**Requirements:** Python 3.11 or later.

### Clone the repository

```bash
git clone https://github.com/KishorM28/VoxSentinel.git
cd VoxSentinel
```

### Create a virtual environment

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Install dependencies

For the pinned direct dependencies:

```bash
python -m pip install -r requirements.txt
```

For the complete pinned dependency snapshot:

```bash
python -m pip install -r requirements-lock.txt
```

### Configure API authentication

Windows PowerShell:

```powershell
$env:VOXSENTINEL_API_KEY = "your-local-secret-key"
```

macOS/Linux:

```bash
export VOXSENTINEL_API_KEY="your-local-secret-key"
```

Do not commit API keys or production secrets to the repository.

### Start the API

```bash
python -m uvicorn src.voiceguard.main:app --host 127.0.0.1 --port 8000
```

The API is available at:

- API: `http://127.0.0.1:8000`
- Swagger documentation: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/health`

## 4. One-Command Execution

On Windows, after creating the virtual environment and installing dependencies, configure the API key and execute:

```powershell
$env:VOXSENTINEL_API_KEY = "your-local-secret-key"
.\run.bat
```

The runner:

1. Checks Python availability.
2. Validates installed dependencies.
3. Executes the automated test suite.
4. Runs the sample policy evaluation.
5. Starts the FastAPI application.

The runner uses the existing Python environment; initial environment creation and dependency installation are separate setup steps.

## 5. Example API Usage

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

## 6. Policy Evaluation

The demonstration policy engine supports two versions:

| Rule | Description |
|---|---|
| VG-001 | Detects unsupported approval or guarantee claims |
| VG-002 | Detects requests for sensitive credentials such as OTPs, passwords, and CVVs |
| VG-003 | Detects requests for selected personal identification information |

- **V1:** VG-001 and VG-002.
- **V2:** VG-001, VG-002, and VG-003.

Policy configurations are validated before use. The engine uses configurable phrases and contextual pattern checks to reduce false positives.

The semantic evaluator is an extension interface. No external LLM is enabled by default.

### Run sample policy evaluation

```bash
python benchmarks/evaluate_policies.py
```

The evaluation dataset contains 46 curated examples, including adversarial and negative cases.

Latest recorded results:

| Metric | V1 | V2 |
|---|---:|---:|
| Exact-match accuracy | 100% | 100% |
| Precision | 100% | 100% |
| Recall | 100% | 100% |
| F1 score | 100% | 100% |

These results apply only to the included curated dataset. They do not establish real-world accuracy or guarantee generalization to unseen conversations.

## 7. Testing

Run the automated test suite:

```bash
python -m pytest -q
```

The 58-test suite covers:

- API authentication and request validation.
- Policy detection and false-positive scenarios.
- Policy version selection.
- PII redaction.
- Idempotent requests and conflicting replays.
- Concurrent identical and conflicting submissions.
- Independent concurrent audit processing.
- Risk-score and persistence invariants.

### Fresh-environment verification

Reproducibility was checked using a separate Python virtual environment:

- Installed the pinned dependency snapshot.
- `pip check` reported no broken requirements.
- All 58 automated tests passed.
- Both policy versions passed all 46 curated evaluation examples.

The test environment was separate from the original development environment.

## 8. Performance Benchmarks

All benchmarks were conducted locally on a Windows development machine using Python 3.11, the audit engine, and SQLite persistence.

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

**Benchmark limitations:** These are local synthetic measurements, not production network measurements. Concurrent task latency excludes executor queue-wait time. Increasing worker counts increased tail latency, indicating SQLite write contention. These results do not prove production capacity at 100,000 calls per day.

## 9. Scale Design for 100,000 Calls/Day

100,000 calls per day corresponds to approximately 1.16 calls per second on average. Actual traffic may contain significant bursts.

A production deployment should consider:

1. A durable message queue between ingestion and evaluation.
2. Horizontally scalable, stateless evaluation workers.
3. Managed relational storage for durable audit records.
4. Bounded database connection pooling and transaction management.
5. Monitoring of queue lag, throughput, error rates, and P95/P99 latency.
6. Load testing under burst traffic and adversarial inputs.

SQLite is currently a lightweight prototype persistence layer, not a validated production database for this workload.

## 10. Known Limitations

- Deterministic policy detection uses configurable phrases and heuristic patterns. Unseen paraphrases and context-dependent language may cause false positives or false negatives.
- The semantic evaluator is an interface only; no external LLM is enabled by default.
- PII redaction covers selected patterns and does not guarantee complete anonymization.
- SQLite has not been validated for production workloads of 100,000 calls per day.
- Streaming ingestion and a production monitoring dashboard are not implemented.
- The evaluation dataset is curated and cannot replace independent out-of-sample testing.
- Docker configuration is provided, but Docker image building and execution have not been verified in the development environment.

## 11. Docker

The repository includes a Dockerfile and Docker Compose configuration.

To build and start the deployment:

```bash
docker compose up --build
```

Configure `VOXSENTINEL_API_KEY` in the environment before starting the container. The Compose configuration uses `VOXSENTINEL_DB_PATH` for the persistent SQLite database.

Docker execution must be verified in an environment with Docker installed before treating the container workflow as validated.

## 12. Dependency Reproducibility

The repository provides:

- `requirements.txt`: pinned direct dependencies.
- `requirements-lock.txt`: fully version-pinned dependency snapshot containing 24 packages.

Install the complete pinned dependency set using:

```bash
python -m pip install -r requirements-lock.txt
```

Fresh virtual-environment installation, dependency consistency, automated tests, and sample policy evaluation have been verified on Windows.

## 13. AI Assistance Audit Log

**AI development assistance:** ChatGPT was used for architecture discussions, code review, test-case design, debugging, and benchmark interpretation.

**Example of an incorrect AI-generated implementation assumption:** An intermediate audit-engine implementation attempted to construct an `AuditResult` using an `evaluators` field. The actual Pydantic model required `policy_version` and `evaluated_by`. Automated tests exposed the mismatch through Pydantic validation errors. The implementation was corrected to populate the required schema fields, and the test suite was rerun.

AI-generated suggestions were reviewed against the actual implementation and automated test results rather than accepted without verification.

---

**Repository:** https://github.com/KishorM28/VoxSentinel

**Candidate:** Kishor M
**Institution:** MIT Campus, Anna University
**Roll Identifier:** 2023503514
