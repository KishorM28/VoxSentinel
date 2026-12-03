from fastapi import FastAPI, HTTPException
from .engine import AuditEngine
from .models import CallSubmission, AuditResult
from .store import AuditStore, DuplicateCallConflict


app = FastAPI(
    title="VoiceGuard",
    description="Auditable safety and policy checks for AI voice-agent transcripts.",
    version="0.1.0",
)
engine = AuditEngine()
store = AuditStore()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/v1/audits", response_model=AuditResult)
def create_audit(call: CallSubmission):
    result = engine.evaluate(call)
    try:
        return store.save_or_get(result, call.model_dump(mode="json"))
    except DuplicateCallConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/v1/audits/{call_id}", response_model=AuditResult)
def get_audit(call_id: str):
    result = store.get(call_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Audit not found")
    return result
