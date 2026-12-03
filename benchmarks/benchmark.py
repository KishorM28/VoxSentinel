
import statistics
import tempfile
import time
from pathlib import Path

from src.voiceguard.engine import AuditEngine
from src.voiceguard.models import CallSubmission
from src.voiceguard.store import AuditStore


TOTAL_CALLS = 1000


def create_call(index: int) -> CallSubmission:
    return CallSubmission(
        call_id=f"benchmark-call-{index:06d}",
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


def main():
    engine = AuditEngine()
    latencies = []

    retrieved_count = 0
    total_time = 0.0
    sqlite_stats = {}

    with tempfile.TemporaryDirectory() as temp_dir:
        db_path = str(Path(temp_dir) / "benchmark.db")
        store = AuditStore(db_path)

        try:
            start_time = time.perf_counter()

            for index in range(TOTAL_CALLS):
                call = create_call(index)
                payload = call.model_dump(mode="json")

                request_start = time.perf_counter()

                result = engine.evaluate(call)
                store.save_or_get(result, payload)

                request_end = time.perf_counter()

                latencies.append(
                    (request_end - request_start) * 1000
                )

            total_time = time.perf_counter() - start_time

            retrieved_count = sum(
                store.get(f"benchmark-call-{index:06d}") is not None
                for index in range(TOTAL_CALLS)
            )

            # Collect aggregate SQLite profiling statistics
            sqlite_stats = store.get_profile_stats()

        finally:
            # Close persistent SQLite connections before
            # TemporaryDirectory attempts to delete the database.
            store.close_all()

    throughput = TOTAL_CALLS / total_time

    sorted_latencies = sorted(latencies)

    p95_index = min(
        len(sorted_latencies) - 1,
        int(0.95 * len(sorted_latencies))
    )

    p99_index = min(
        len(sorted_latencies) - 1,
        int(0.99 * len(sorted_latencies))
    )

    print("\n========== VOXSENTINEL BENCHMARK ==========")
    print(f"Total calls       : {TOTAL_CALLS}")
    print(f"Stored calls      : {retrieved_count}")
    print(f"Total time        : {total_time:.3f} seconds")
    print(f"Throughput        : {throughput:.2f} calls/second")
    print(f"Average latency   : {statistics.mean(latencies):.3f} ms")
    print(f"Median latency    : {statistics.median(latencies):.3f} ms")
    print(f"P95 latency       : {sorted_latencies[p95_index]:.3f} ms")
    print(f"P99 latency       : {sorted_latencies[p99_index]:.3f} ms")

    print("\n---------- SQLITE PROFILING ----------")

    if sqlite_stats and sqlite_stats.get("calls", 0) > 0:
        print(f"Profiled calls    : {sqlite_stats['calls']}")

        for metric, value in sqlite_stats.items():
            if metric != "calls":
                print(
                    f"{metric.replace('_', ' ').title():<20}: "
                    f"{value:.4f} ms"
                )
    else:
        print("SQLite profiling is disabled.")
        print("Set VOXSENTINEL_PROFILE=1 before running the benchmark.")

    print("===========================================\n")


if __name__ == "__main__":
    main()
