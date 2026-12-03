
import hashlib
import json
import os
import sqlite3
import threading
import time

from pathlib import Path

from .models import AuditResult


DEFAULT_DB = os.getenv("VOXSENTINEL_DB_PATH", "voiceguard.db")


class DuplicateCallConflict(Exception):
    pass


class AuditStore:
    def __init__(self, db_path: str = DEFAULT_DB):
        self.db_path = db_path

        # Optional persistence profiling.
        self.profile_enabled = os.getenv("VOXSENTINEL_PROFILE") == "1"
        self._profile_lock = threading.Lock()

        self._profile = {
            "calls": 0,
            "hash_serialization_ms": 0.0,
            "connection_ms": 0.0,
            "lock_wait_ms": 0.0,
            "select_ms": 0.0,
            "insert_ms": 0.0,
            "commit_ms": 0.0,
            "unattributed_ms": 0.0,
            "total_ms": 0.0,
        }

        # Each worker thread gets its own SQLite connection.
        self._local = threading.local()

        # Keep references so all connections can be closed at shutdown.
        self._connections = []
        self._connections_lock = threading.Lock()

        Path(db_path).parent.mkdir(parents=True, exist_ok=True)

        # Initialize database and enable WAL mode.
        conn = sqlite3.connect(db_path, timeout=10)

        try:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS audits (
                    call_id TEXT PRIMARY KEY,
                    payload_hash TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)
            conn.commit()
        finally:
            conn.close()

    def _connect(self):
        # check_same_thread=False allows centralized shutdown cleanup.
        # Normal database operations still use thread-local connections.
        conn = sqlite3.connect(
            self.db_path,
            timeout=10,
            check_same_thread=False,
        )

        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout = 10000")

        return conn

    def _get_connection(self):
        conn = getattr(self._local, "connection", None)

        if conn is None:
            conn = self._connect()
            self._local.connection = conn

            with self._connections_lock:
                self._connections.append(conn)

        return conn

    def close_all(self):
        """Close all worker connections during application shutdown."""
        with self._connections_lock:
            connections = self._connections
            self._connections = []

        for conn in connections:
            try:
                conn.close()
            except sqlite3.Error:
                pass

        self._local.connection = None

    @staticmethod
    def payload_hash(payload: dict) -> str:
        canonical = json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
        )

        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def _record_profile(self, timings):
        if not self.profile_enabled:
            return

        with self._profile_lock:
            self._profile["calls"] += 1

            for key, value in timings.items():
                self._profile[key] += value

    def get_profile_stats(self):
        """Return aggregate persistence profiling measurements."""
        with self._profile_lock:
            stats = dict(self._profile)

        calls = stats["calls"]

        if calls:
            for key in list(stats.keys()):
                if key != "calls":
                    stats[key] = round(stats[key] / calls, 4)

        return stats

    def save_or_get(
        self,
        result: AuditResult,
        payload: dict,
    ) -> AuditResult:

        total_start = time.perf_counter()

        timings = {
            "hash_serialization_ms": 0.0,
            "connection_ms": 0.0,
            "lock_wait_ms": 0.0,
            "select_ms": 0.0,
            "insert_ms": 0.0,
            "commit_ms": 0.0,
            "unattributed_ms": 0.0,
            "total_ms": 0.0,
        }

        try:
            # 1. Hash payload and serialize result.
            start = time.perf_counter()

            digest = self.payload_hash(payload)
            serialized = result.model_dump_json()

            timings["hash_serialization_ms"] = (
                time.perf_counter() - start
            ) * 1000

            # 2. Get this worker's persistent connection.
            start = time.perf_counter()

            conn = self._get_connection()

            timings["connection_ms"] = (
                time.perf_counter() - start
            ) * 1000

            # 3. Acquire write transaction lock.
            start = time.perf_counter()

            conn.execute("BEGIN IMMEDIATE")

            timings["lock_wait_ms"] = (
                time.perf_counter() - start
            ) * 1000

            try:
                # 4. Check whether call already exists.
                start = time.perf_counter()

                row = conn.execute(
                    """
                    SELECT payload_hash, result_json
                    FROM audits
                    WHERE call_id = ?
                    """,
                    (result.call_id,),
                ).fetchone()

                timings["select_ms"] = (
                    time.perf_counter() - start
                ) * 1000

                if row:
                    if row["payload_hash"] != digest:
                        raise DuplicateCallConflict(
                            "call_id already exists with a different payload"
                        )

                    returned_result = AuditResult.model_validate_json(
                        row["result_json"]
                    )

                else:
                    # 5. Insert new audit.
                    start = time.perf_counter()

                    conn.execute(
                        """
                        INSERT INTO audits(
                            call_id,
                            payload_hash,
                            result_json,
                            created_at
                        )
                        VALUES (?, ?, ?, ?)
                        """,
                        (
                            result.call_id,
                            digest,
                            serialized,
                            result.created_at,
                        ),
                    )

                    timings["insert_ms"] = (
                        time.perf_counter() - start
                    ) * 1000

                    returned_result = result

                # 6. Commit transaction.
                start = time.perf_counter()

                conn.commit()

                timings["commit_ms"] = (
                    time.perf_counter() - start
                ) * 1000

                return returned_result

            except Exception:
                conn.rollback()
                raise

        finally:
            # Persistent connections are not closed after each request.
            timings["total_ms"] = (
                time.perf_counter() - total_start
            ) * 1000

            measured_ms = sum(
                value
                for key, value in timings.items()
                if key not in ("total_ms", "unattributed_ms")
            )

            timings["unattributed_ms"] = max(
                0.0,
                timings["total_ms"] - measured_ms,
            )

            self._record_profile(timings)

    def get(self, call_id: str) -> AuditResult | None:
        conn = self._get_connection()

        row = conn.execute(
            """
            SELECT result_json
            FROM audits
            WHERE call_id = ?
            """,
            (call_id,),
        ).fetchone()

        return (
            AuditResult.model_validate_json(row["result_json"])
            if row
            else None
        )
