
import statistics
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from fastapi.testclient import TestClient

from src.voiceguard import main as main_module
from src.voiceguard.store import AuditStore

TOTAL_REQUESTS = 500
WORKERS = 5
API_KEY = "benchmark-voxsentinel-key"


def create_payload(index):
    return {
        "call_id": f"http-mixed-{index:06d}",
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


def execute_request(request_type, index):
    start = time.perf_counter()

    if request_type == "POST":
        response = client.post(
            "/v1/audits",
            json=create_payload(index)
        )
    else:
        response = client.get(
            f"/v1/audits/http-mixed-{index:06d}"
        )

    latency = (time.perf_counter() - start) * 1000
    return request_type, response.status_code, latency


def main():
    global client

    with tempfile.TemporaryDirectory() as temp_dir:
        main_module.store = AuditStore(
            str(Path(temp_dir) / "http_mixed.db")
        )
        main_module.os.environ["VOXSENTINEL_API_KEY"] = API_KEY

        with TestClient(
            main_module.app,
            headers={"X-API-Key": API_KEY}
        ) as client_instance:

            client = client_instance

            # Prepopulate records for the GET requests.
            for index in range(TOTAL_REQUESTS // 2):
                response = client.post(
                    "/v1/audits",
                    json=create_payload(index)
                )
                if response.status_code != 200:
                    raise RuntimeError(
                        f"Prepopulation failed: {response.status_code}"
                    )

            # Prepare 250 GET and 250 POST requests.
            requests = [
                ("GET", index)
                for index in range(TOTAL_REQUESTS // 2)
            ] + [
                ("POST", index + TOTAL_REQUESTS // 2)
                for index in range(TOTAL_REQUESTS // 2)
            ]

            latencies = {"GET": [], "POST": []}
            status_counts = {}

            start_time = time.perf_counter()

            with ThreadPoolExecutor(max_workers=WORKERS) as executor:
                futures = [
                    executor.submit(execute_request, method, index)
                    for method, index in requests
                ]

                for future in as_completed(futures):
                    method, status_code, latency = future.result()
                    latencies[method].append(latency)

                    key = f"{method} {status_code}"
                    status_counts[key] = status_counts.get(key, 0) + 1

            total_time = time.perf_counter() - start_time

    print("\n========== HTTP MIXED BENCHMARK ==========")
    print(f"Total requests    : {TOTAL_REQUESTS}")
    print(f"Worker threads    : {WORKERS}")
    print(f"Request mix       : 250 GET + 250 POST")
    print(f"Status codes      : {status_counts}")
    print(f"Total time        : {total_time:.3f} seconds")
    print(f"Throughput        : {TOTAL_REQUESTS / total_time:.2f} requests/sec")

    for method in ("GET", "POST"):
        values = sorted(latencies[method])
        p95 = values[min(len(values) - 1, int(0.95 * len(values)))]
        p99 = values[min(len(values) - 1, int(0.99 * len(values)))]

        print(f"\n{method} requests:")
        print(f"  Count           : {len(values)}")
        print(f"  Average latency : {statistics.mean(values):.3f} ms")
        print(f"  Median latency  : {statistics.median(values):.3f} ms")
        print(f"  P95 latency     : {p95:.3f} ms")
        print(f"  P99 latency     : {p99:.3f} ms")

    print("==========================================\n")


if __name__ == "__main__":
    main()
