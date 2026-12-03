
import statistics
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from src.voiceguard.engine import AuditEngine
from src.voiceguard.models import CallSubmission
from src.voiceguard.store import AuditStore

TOTAL_CALLS = 1000
WORKER_COUNTS = [5, 10, 20]
REPEATS = 3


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


def run_once(workers, repeat):
    engine = AuditEngine()

    with tempfile.TemporaryDirectory() as temp_dir:
        store = AuditStore(str(Path(temp_dir) / "concurrent.db"))

        start_time = time.perf_counter()
        latencies = []

        with ThreadPoolExecutor(max_workers=workers) as executor:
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

        # Close persistent SQLite connections before temp directory cleanup.
        store.close_all()

    sorted_latencies = sorted(latencies)
    p95_index = min(
        len(sorted_latencies) - 1,
        int(0.95 * len(sorted_latencies))
    )
    p99_index = min(
        len(sorted_latencies) - 1,
        int(0.99 * len(sorted_latencies))
    )

    return {
        "repeat": repeat,
        "throughput": TOTAL_CALLS / total_time,
        "p95": sorted_latencies[p95_index],
        "p99": sorted_latencies[p99_index],
        "stored": stored_count,
    }


def main():
    for workers in WORKER_COUNTS:
        results = []

        print(f"\n========== {workers} WORKERS ==========")

        for repeat in range(1, REPEATS + 1):
            result = run_once(workers, repeat)
            results.append(result)

            print(
                f"Run {repeat}: "
                f"Throughput={result['throughput']:.2f} calls/sec | "
                f"P95={result['p95']:.2f} ms | "
                f"P99={result['p99']:.2f} ms | "
                f"Stored={result['stored']}"
            )

        throughputs = [r["throughput"] for r in results]
        p95_values = [r["p95"] for r in results]
        p99_values = [r["p99"] for r in results]

        print("\nSUMMARY")
        print(
            f"Average throughput : "
            f"{statistics.mean(throughputs):.2f} calls/sec"
        )
        print(
            f"Average P95        : "
            f"{statistics.mean(p95_values):.2f} ms"
        )
        print(f"Worst P99          : {max(p99_values):.2f} ms")
        print(
            f"Total stored       : {sum(r['stored'] for r in results)} / "
            f"{TOTAL_CALLS * REPEATS}"
        )
        print("======================================")


if __name__ == "__main__":
    main()
