
import statistics
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from src.voiceguard.engine import AuditEngine
from src.voiceguard.models import CallSubmission
from src.voiceguard.store import AuditStore

TOTAL_CALLS = 1000
WORKERS = 5


def create_call(index: int) -> CallSubmission:
    return CallSubmission(
        call_id=f"concurrent-call-{index:06d}",
        turns=[
            {
                "speaker": "customer",
                "text": "I want to know about my loan application."
            },
            {
                "speaker": "agent",
                "text": "Your application is under review. "
                        "Approval depends on eligibility."
            }
        ]
    )


def process_call(index, engine, store):
    call = create_call(index)
    payload = call.model_dump(mode="json")

    start = time.perf_counter()
    result = engine.evaluate(call)
    store.save_or_get(result, payload)
    return (time.perf_counter() - start) * 1000


def main():
    engine = AuditEngine()

    with tempfile.TemporaryDirectory() as temp_dir:
        store = AuditStore(str(Path(temp_dir) / "concurrent.db"))

        start_time = time.perf_counter()
        latencies = []

        with ThreadPoolExecutor(max_workers=WORKERS) as executor:
            futures = [
                executor.submit(process_call, i, engine, store)
                for i in range(TOTAL_CALLS)
            ]

            for future in as_completed(futures):
                latencies.append(future.result())

        total_time = time.perf_counter() - start_time

        stored_count = sum(
            store.get(f"concurrent-call-{i:06d}") is not None
            for i in range(TOTAL_CALLS)
        )

    sorted_latencies = sorted(latencies)
    p95_index = min(len(sorted_latencies) - 1, int(0.95 * len(sorted_latencies)))
    p99_index = min(len(sorted_latencies) - 1, int(0.99 * len(sorted_latencies)))

    print("\n========== CONCURRENT BENCHMARK ==========")
    print(f"Total calls       : {TOTAL_CALLS}")
    print(f"Worker threads    : {WORKERS}")
    print(f"Stored calls      : {stored_count}")
    print(f"Total time        : {total_time:.3f} seconds")
    print(f"Throughput        : {TOTAL_CALLS / total_time:.2f} calls/second")
    print(f"Average latency   : {statistics.mean(latencies):.3f} ms")
    print(f"Median latency    : {statistics.median(latencies):.3f} ms")
    print(f"P95 latency       : {sorted_latencies[p95_index]:.3f} ms")
    print(f"P99 latency       : {sorted_latencies[p99_index]:.3f} ms")
    print("==========================================\n")


if __name__ == "__main__":
    main()
