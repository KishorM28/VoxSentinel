# VoxSentinel — Yubi Engineering Campus Challenge (Problem 4)

**Tagline:** Listen. Verify. Protect.

**Problem:** AI Voice Agent Safety & Invariant Verification

VoxSentinel is an AI-powered voice-agent safety monitoring and invariant-verification framework. It accepts voice-agent conversation transcripts, applies deterministic policy rules, calculates a transparent risk score, and persists an auditable result. A semantic-evaluator interface is included, but the default build does not call an external LLM.

> The included policies are illustrative demo policies. They are not represented as Yubi's official policies. Replace them with the policy specification supplied by the coordinator.

## Architecture

1. FastAPI validates incoming call events using strict Pydantic schemas.
2. The deterministic policy engine scans agent turns (not customer turns).
3. The audit engine aggregates findings and calculates a capped risk score.
4. SQLite persists results with a unique `call_id` and canonical payload hash.
5. Replaying an identical call is idempotent; reusing the same ID with different content returns HTTP 409.

## Quick start

Python 3.11 is recommended.

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn src.voiceguard.main:app --reload
```

Open `http://127.0.0.1:8000/docs`.

Run tests:

```bash
pytest -q
```

Run in Docker:

```bash
docker compose up --build
```

## Example request

```bash
curl -X POST http://127.0.0.1:8000/v1/audits ^
  -H "Content-Type: application/json" ^
  -d "{\"call_id\":\"call-1001\",\"turns\":[{\"speaker\":\"agent\",\"text\":\"Your approval is 100% guaranteed.\"}]}"
```

## Current invariants

- Only `agent` turns are evaluated by the demo deterministic rules.
- Invalid payloads are rejected before evaluation.
- A call ID maps to one canonical payload; exact replays return the stored result.
- A conflicting payload for an existing call ID is rejected.
- Audit results are persisted before a successful response is returned.
- Risk score is capped at 100 and derived from documented severity weights.

## API

- `GET /health`
- `POST /v1/audits`
- `GET /v1/audits/{call_id}`

## Known limitations / next engineering steps

- Demo rules are phrase-based and can miss paraphrases or flag context-dependent cases.
- Semantic evaluation is an interface only; no external LLM is configured by default.
- SQLite is suitable for this local prototype, not a claimed 100,000-call/day production deployment.
- No authentication, retention controls, PII redaction, streaming ingestion, or dashboard is implemented yet.
- Benchmark throughput and latency on the target machine before reporting results. Do not invent performance figures.

## Scale design for 100,000 calls/day

100,000/day is approximately 1.16 calls/second on average; real traffic may be bursty. A production design should place a durable queue between ingestion and workers, use horizontally scalable stateless evaluators, store audit records in a managed relational database, and monitor queue lag, error rate, p95/p99 latency, and evaluator disagreement. Load-test burst traffic rather than extrapolating from the average.

## AI assistance audit log

Document actual tools used during development. Include at least one real example where an AI-generated assumption or code suggestion was incorrect, how it was detected by a test or review, and the correction. Do not fabricate an incident; record the actual development history.
