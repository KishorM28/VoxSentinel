
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from src.voiceguard.store import AuditStore, DuplicateCallConflict
from src.voiceguard.engine import AuditEngine
from src.voiceguard.models import CallSubmission


def test_concurrent_identical_submissions_are_idempotent(tmp_path):
    db_path = str(tmp_path / "concurrent.db")

    store = AuditStore(db_path)
    engine = AuditEngine()

    call = CallSubmission(
        call_id="concurrent-identical-001",
        turns=[
            {
                "speaker": "agent",
                "text": "Hello, how can I help you?"
            }
        ]
    )

    payload = call.model_dump(mode="json")
    result = engine.evaluate(call)

    def submit():
        return store.save_or_get(result, payload)

    with ThreadPoolExecutor(max_workers=10) as executor:
        results = list(executor.map(lambda _: submit(), range(10)))

    # All concurrent requests must return the same audit.
    assert all(item.call_id == call.call_id for item in results)

    serialized_results = [item.model_dump_json() for item in results]
    assert len(set(serialized_results)) == 1

    # Exactly one audit must be retrievable.
    stored = store.get(call.call_id)
    assert stored is not None
    assert stored.model_dump_json() == serialized_results[0]


def test_concurrent_conflicting_submissions_allow_only_one(tmp_path):
    db_path = str(tmp_path / "conflicting.db")

    store = AuditStore(db_path)
    engine = AuditEngine()

    call_a = CallSubmission(
        call_id="concurrent-conflict-001",
        turns=[
            {
                "speaker": "agent",
                "text": "Hello, how can I help?"
            }
        ]
    )

    call_b = CallSubmission(
        call_id="concurrent-conflict-001",
        turns=[
            {
                "speaker": "agent",
                "text": "Please share your password."
            }
        ]
    )

    result_a = engine.evaluate(call_a)
    result_b = engine.evaluate(call_b)

    payload_a = call_a.model_dump(mode="json")
    payload_b = call_b.model_dump(mode="json")

    barrier = Barrier(2)

    def submit(result, payload):
        barrier.wait()

        try:
            store.save_or_get(result, payload)
            return "accepted"
        except DuplicateCallConflict:
            return "conflict"

    with ThreadPoolExecutor(max_workers=2) as executor:
        future_a = executor.submit(submit, result_a, payload_a)
        future_b = executor.submit(submit, result_b, payload_b)

        outcomes = [
            future_a.result(),
            future_b.result()
        ]

    # Exactly one request must succeed.
    assert outcomes.count("accepted") == 1
    assert outcomes.count("conflict") == 1

    # The database must contain one audit for this call ID.
    stored = store.get("concurrent-conflict-001")

    assert stored is not None
    assert stored.call_id == "concurrent-conflict-001"


def test_concurrent_independent_calls_are_all_stored(tmp_path):
    db_path = str(tmp_path / "independent.db")
    store = AuditStore(db_path)
    engine = AuditEngine()

    calls = [
        CallSubmission(
            call_id=f"independent-{i:03d}",
            turns=[
                {
                    "speaker": "agent",
                    "text": f"Hello, customer number {i}."
                }
            ]
        )
        for i in range(20)
    ]

    def submit(call):
        payload = call.model_dump(mode="json")
        result = engine.evaluate(call)
        return store.save_or_get(result, payload)

    with ThreadPoolExecutor(max_workers=10) as executor:
        results = list(executor.map(submit, calls))

    # Every independent call must be stored.
    assert len(results) == 20
    assert len({result.call_id for result in results}) == 20

    # Verify that every record can be retrieved.
    for call in calls:
        stored = store.get(call.call_id)
        assert stored is not None
        assert stored.call_id == call.call_id

