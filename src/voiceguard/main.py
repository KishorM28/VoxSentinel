
import os
import hmac

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Depends, Header

from .engine import AuditEngine
from .models import CallSubmission, AuditResult
from .store import AuditStore, DuplicateCallConflict


engine = AuditEngine()
store = AuditStore()


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    store.close_all()


app = FastAPI(
    title="VoxSentinel",
    description="Auditable safety and policy checks for AI voice-agent transcripts.",
    version="0.2.0",
    lifespan=lifespan,
)


def require_api_key(
    api_key: str | None = Header(default=None, alias="X-API-Key")
):
    expected_key = os.getenv("VOXSENTINEL_API_KEY")

    if not expected_key:
        raise HTTPException(
            status_code=503,
            detail="Authentication is not configured",
        )

    if not api_key or not hmac.compare_digest(api_key, expected_key):
        raise HTTPException(
            status_code=401,
            detail="Invalid or missing API key",
        )


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post(
    "/v1/audits",
    response_model=AuditResult,
    dependencies=[Depends(require_api_key)],
)
def create_audit(call: CallSubmission):
    try:
        result = engine.evaluate(call)
        return store.save_or_get(result, call.model_dump(mode="json"))

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except DuplicateCallConflict as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc


@app.get(
    "/v1/audits/{call_id}",
    response_model=AuditResult,
    dependencies=[Depends(require_api_key)],
)
def get_audit(call_id: str):
    result = store.get(call_id)

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Audit not found",
        )

    return result
