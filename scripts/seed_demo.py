"""Fills a LogFlareX instance with realistic-looking demo data.

    python scripts/seed_demo.py                      # 24h of history + a few alert rules
    python scripts/seed_demo.py --live               # then keep streaming new logs
    python scripts/seed_demo.py --url http://localhost:8000 --hours 48 --per-hour 1000

Only needs httpx (pip install httpx).
"""

import argparse
import random
import time
from datetime import UTC, datetime, timedelta

import httpx

SERVICES = {
    "api-gateway": [
        ("INFO", "GET /api/products 200 in {ms}ms"),
        ("INFO", "POST /api/cart 201 in {ms}ms"),
        ("INFO", "GET /api/users/{id} 200 in {ms}ms"),
        ("WARNING", "Slow request: GET /api/search took {slow}ms"),
        ("ERROR", "Upstream timeout calling payments-service after 5000ms"),
        ("WARNING", "Rate limit hit for client {ip}"),
    ],
    "auth-service": [
        ("INFO", "User {id} logged in"),
        ("INFO", "Issued refresh token for user {id}"),
        ("WARNING", "Failed login attempt for user {id} from {ip}"),
        ("ERROR", "JWT signature verification failed"),
        ("DEBUG", "Session cache hit ratio 0.{pct}"),
    ],
    "payments-service": [
        ("INFO", "Charge succeeded for order #{order} (${amount})"),
        ("INFO", "Refund processed for order #{order}"),
        ("WARNING", "Card declined for order #{order}: insufficient funds"),
        ("ERROR", "Stripe API returned 502 for order #{order}"),
        ("CRITICAL", "Payment provider unreachable, queueing charges"),
    ],
    "worker": [
        ("INFO", "Job send_receipt_email finished in {ms}ms"),
        ("INFO", "Job resize_images processed {n} files"),
        ("DEBUG", "Polling queue, {n} jobs pending"),
        ("WARNING", "Job sync_inventory retry {retry}/3"),
        ("ERROR", "Job sync_inventory failed: connection reset by peer"),
    ],
    "postgres": [
        ("INFO", "checkpoint complete: wrote {n} buffers"),
        ("WARNING", "slow query ({slow}ms): SELECT * FROM orders WHERE ..."),
        ("ERROR", "deadlock detected on relation orders"),
    ],
}

# Rough share of traffic each service produces.
SERVICE_WEIGHTS = {
    "api-gateway": 40,
    "auth-service": 20,
    "payments-service": 15,
    "worker": 15,
    "postgres": 10,
}
LEVEL_WEIGHTS = {"DEBUG": 6, "INFO": 75, "WARNING": 12, "ERROR": 6, "CRITICAL": 1}

ALERT_RULES = [
    {"name": "Error spike", "level": "ERROR", "threshold": 20, "window_minutes": 5, "cooldown_minutes": 15},
    {
        "name": "Payments critical",
        "level": "CRITICAL",
        "source": "payments-service",
        "threshold": 1,
        "window_minutes": 10,
        "cooldown_minutes": 30,
    },
    {
        "name": "Auth brute force",
        "level": "WARNING",
        "source": "auth-service",
        "threshold": 40,
        "window_minutes": 5,
        "cooldown_minutes": 10,
    },
    {
        "name": "Worker failures",
        "level": "ERROR",
        "source": "worker",
        "threshold": 10,
        "window_minutes": 15,
        "cooldown_minutes": 30,
        "enabled": False,
    },
]


def fill(template):
    return template.format(
        ms=random.randint(8, 240),
        slow=random.randint(1200, 4800),
        id=random.randint(1000, 9999),
        ip=f"10.0.{random.randint(0, 255)}.{random.randint(1, 254)}",
        pct=random.randint(70, 99),
        order=random.randint(10000, 99999),
        amount=f"{random.uniform(5, 300):.2f}",
        n=random.randint(1, 80),
        retry=random.randint(1, 3),
    )


def random_log(timestamp, error_boost=1.0):
    source = random.choices(list(SERVICE_WEIGHTS), weights=SERVICE_WEIGHTS.values())[0]
    templates = SERVICES[source]

    weights = []
    for level, _ in templates:
        weight = LEVEL_WEIGHTS[level]
        if level in ("ERROR", "CRITICAL"):
            weight *= error_boost
        weights.append(weight)
    level, template = random.choices(templates, weights=weights)[0]

    log = {"level": level, "message": fill(template), "source": source, "timestamp": timestamp.isoformat()}
    if level in ("ERROR", "CRITICAL"):
        log["context"] = {"request_id": f"req_{random.randint(100000, 999999)}", "region": "us-east-1"}
    return log


def send(client, logs):
    for start in range(0, len(logs), 1000):
        response = client.post("/logs/batch", json={"logs": logs[start : start + 1000]})
        response.raise_for_status()


def seed_history(client, hours, per_hour):
    now = datetime.now(UTC)
    # A few incidents so the charts have something interesting in them. The last one is
    # still "ongoing", which makes the error-spike rule fire right after seeding.
    incidents = [
        now - timedelta(hours=hours * 0.7),
        now - timedelta(hours=hours * 0.25),
        now - timedelta(minutes=5),
    ]

    logs = []
    for _ in range(hours * per_hour):
        timestamp = now - timedelta(seconds=random.uniform(0, hours * 3600))
        near_incident = any(abs((timestamp - t).total_seconds()) < 900 for t in incidents)
        # daily traffic curve: busier in the afternoon (UTC), quieter at night
        busy = 0.6 + 0.4 * abs(12 - timestamp.hour) / 12
        if random.random() > busy and not near_incident:
            continue
        logs.append(random_log(timestamp, error_boost=8 if near_incident else 1))

    send(client, logs)
    print(f"Inserted {len(logs)} historical logs over the last {hours}h")


def create_rules(client):
    existing = {rule["name"] for rule in client.get("/alerts/rules").json()}
    for rule in ALERT_RULES:
        if rule["name"] not in existing:
            client.post("/alerts/rules", json=rule).raise_for_status()
    client.post("/alerts/check")
    print(f"Alert rules ready ({len(ALERT_RULES)})")


def stream(client):
    print("Streaming live logs, Ctrl+C to stop")
    while True:
        boost = 10 if random.random() < 0.05 else 1
        logs = [random_log(datetime.now(UTC), error_boost=boost) for _ in range(random.randint(1, 5))]
        send(client, logs)
        time.sleep(1)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--api-key", default=None)
    parser.add_argument("--hours", type=int, default=24)
    parser.add_argument("--per-hour", type=int, default=2500)
    parser.add_argument("--live", action="store_true", help="keep sending logs after seeding")
    parser.add_argument("--skip-history", action="store_true")
    args = parser.parse_args()

    headers = {"X-API-Key": args.api_key} if args.api_key else {}
    with httpx.Client(base_url=args.url, headers=headers, timeout=30) as client:
        if not args.skip_history:
            seed_history(client, args.hours, args.per_hour)
            create_rules(client)
        if args.live:
            try:
                stream(client)
            except KeyboardInterrupt:
                print("\nStopped")


if __name__ == "__main__":
    main()
