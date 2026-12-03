
import statistics
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from fastapi.testclient import TestClient

from src.voiceguard import main as main_module
from src.voiceguard.store import AuditStore

TOTAL_CALLS = 500
WORKERS = 5
API_KEY = "benchmark-voxsentinel-key"


def create_payload(index):
    return {
        "call_id": f"http-read-{index:06d}",
        "turns": [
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
    }


def retrieve_call(index):
    start = time.perf_counter()
    response = client.get(f"/v1/audits/http-read-{index:06d}")
    latency = (time.perf_counter() - start) * 1000
    return response.status_code, latency


def main():
    global client

    with tempfile.TemporaryDirectory() as temp_dir:
        main_module.store = AuditStore(
            str(Path(temp_dir) / "http_read.db")
        )
        main_module.os.environ["VOXSENTINEL_API_KEY"] = API_KEY

        with TestClient(
            main_module.app,
            headers={"X-API-Key": API_KEY}
        ) as client_instance:

            client = client_instance

            # Prepopulate the database before measuring GET requests.
            for index in range(TOTAL_CALLS):
                response = client.post(
                    "/v1/audits",
                    json=create_payload(index)
                )
                if response.status_code != 200:
                    raise RuntimeError(
                        f"Prepopulation failed: {response.status_code}"
                    )

            latencies = []
            status_counts = {}

            start_time = time.perf_counter()

            with ThreadPoolExecutor(max_workers=WORKERS) as executor:
                futures = [
                    executor.submit(retrieve_call, i)
                    for i in range(TOTAL_CALLS)
                ]

                for future in as_completed(futures):
                    status_code, latency = future.result()
                    latencies.append(latency)
                    status_counts[status_code] = (
                        status_counts.get(status_code, 0) + 1
                    )

            total_time = time.perf_counter() - start_time

    sorted_latencies = sorted(latencies)
    p95_index = min(len(sorted_latencies) - 1, int(0.95 * len(sorted_latencies)))
    p99_index = min(len(sorted_latencies) - 1, int(0.99 * len(sorted_latencies)))

    print("\n========== HTTP READ BENCHMARK ==========")
    print(f"Total requests    : {TOTAL_CALLS}")
    print(f"Worker threads    : {WORKERS}")
    print(f"HTTP status codes : {status_counts}")
    print(f"Total time        : {total_time:.3f} seconds")
    print(f"Throughput        : {TOTAL_CALLS / total_time:.2f} requests/sec")
    print(f"Average latency   : {statistics.mean(latencies):.3f} ms")
    print(f"Median latency    : {statistics.median(latencies):.3f} ms")
    print(f"P95 latency       : {sorted_latencies[p95_index]:.3f} ms")
    print(f"P99 latency       : {sorted_latencies[p99_index]:.3f} ms")
    print("=========================================\n")


if __name__ == "__main__":
    main()
