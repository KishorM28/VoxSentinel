import hashlib
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from .models import AuditResult


DEFAULT_DB = os.getenv("VOICEGUARD_DB", "data/voiceguard.db")


class DuplicateCallConflict(Exception):
    pass


class AuditStore:
    def __init__(self, db_path: str = DEFAULT_DB):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as conn:
            with conn:
                conn.execute("PRAGMA journal_mode=WAL")
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS audits (
                        call_id TEXT PRIMARY KEY,
                        payload_hash TEXT NOT NULL,
                        result_json TEXT NOT NULL,
                        created_at TEXT NOT NULL
                    )
                """)

    def _connect(self):
        conn = sqlite3.connect(self.db_path, timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    @staticmethod
    def payload_hash(payload: dict) -> str:
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def save_or_get(self, result: AuditResult, payload: dict) -> AuditResult:
        digest = self.payload_hash(payload)
        serialized = result.model_dump_json()
        with closing(self._connect()) as conn:
            with conn:
                conn.execute("BEGIN IMMEDIATE")
                row = conn.execute(
                    "SELECT payload_hash, result_json FROM audits WHERE call_id = ?",
                    (result.call_id,),
                ).fetchone()
                if row:
                    if row["payload_hash"] != digest:
                        raise DuplicateCallConflict(
                            "call_id already exists with a different payload"
                        )
                    return AuditResult.model_validate_json(row["result_json"])
                conn.execute(
                    "INSERT INTO audits(call_id, payload_hash, result_json, created_at) VALUES (?, ?, ?, ?)",
                    (result.call_id, digest, serialized, result.created_at),
                )
                return result

    def get(self, call_id: str) -> AuditResult | None:
        with closing(self._connect()) as conn:
            with conn:
                row = conn.execute(
                    "SELECT result_json FROM audits WHERE call_id = ?", (call_id,)
                ).fetchone()
        return AuditResult.model_validate_json(row["result_json"]) if row else None
