"""Rough performance numbers for a running LogFlareX API.

    python scripts/benchmark.py --url http://localhost:8000

Writes test data, so point it at a throwaway database, not production.
"""

import argparse
import statistics
import time
from datetime import UTC, datetime

import httpx


def percentile(values, pct):
    values = sorted(values)
    index = min(len(values) - 1, round(pct / 100 * (len(values) - 1)))
    return values[index]


def timed(fn, runs):
    durations = []
    for _ in range(runs):
        start = time.perf_counter()
        fn()
        durations.append((time.perf_counter() - start) * 1000)
    return durations


def report(name, durations):
    print(f"{name:<34} p50 {statistics.median(durations):6.1f} ms   p95 {percentile(durations, 95):6.1f} ms")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--batches", type=int, default=100, help="batches of 1000 logs to insert")
    parser.add_argument("--singles", type=int, default=1000)
    args = parser.parse_args()

    levels = ["INFO"] * 8 + ["WARNING", "ERROR"]
    sources = ["api", "worker", "auth", "billing", "db"]

    with httpx.Client(base_url=args.url, timeout=60) as client:

        def batch(i):
            now = datetime.now(UTC).isoformat()
            return {
                "logs": [
                    {
                        "level": levels[n % len(levels)],
                        "message": f"request {i}-{n} finished with timeout={n % 7 == 0}",
                        "source": sources[n % len(sources)],
                        "timestamp": now,
                    }
                    for n in range(1000)
                ]
            }

        payloads = [batch(i) for i in range(args.batches)]
        start = time.perf_counter()
        for payload in payloads:
            client.post("/logs/batch", json=payload).raise_for_status()
        elapsed = time.perf_counter() - start
        total = args.batches * 1000
        print(f"Batch ingest: {total:,} logs in {elapsed:.1f}s -> {total / elapsed:,.0f} logs/sec")

        single = {"level": "ERROR", "message": "single insert", "source": "bench"}
        durations = timed(lambda: client.post("/logs", json=single).raise_for_status(), args.singles)
        print(f"Single ingest: {1000 / statistics.mean(durations):,.0f} requests/sec (one client)")
        report("POST /logs", durations)

        count = client.get("/logs", params={"limit": 1}).json()["total"]
        print(f"\nQuery latency with {count:,} logs in the table:")
        report("GET /logs (latest 50)", timed(lambda: client.get("/logs"), 50))
        report(
            "GET /logs?level=ERROR&source=api",
            timed(lambda: client.get("/logs", params={"level": "ERROR", "source": "api"}), 50),
        )
        report(
            "GET /logs?q=timeout=True", timed(lambda: client.get("/logs", params={"q": "timeout=True"}), 20)
        )
        report("GET /stats?hours=24", timed(lambda: client.get("/stats", params={"hours": 24}), 20))


if __name__ == "__main__":
    main()
