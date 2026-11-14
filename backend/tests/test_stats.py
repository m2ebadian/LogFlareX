from datetime import UTC, datetime, timedelta

from app.routes.stats import pick_bucket_minutes


def test_bucket_size():
    assert pick_bucket_minutes(1) == 1
    assert pick_bucket_minutes(6) == 5
    assert pick_bucket_minutes(24) == 30
    assert pick_bucket_minutes(24 * 7) == 180


def test_stats_empty(client):
    stats = client.get("/stats").json()
    assert stats["total"] == 0
    assert stats["error_rate"] == 0
    assert stats["by_level"]["ERROR"] == 0
    assert len(stats["timeline"]) >= 48


def test_stats_counts(client):
    old = (datetime.now(UTC) - timedelta(days=3)).isoformat()
    logs = [
        {"level": "INFO", "message": "a", "source": "api"},
        {"level": "INFO", "message": "b", "source": "api"},
        {"level": "ERROR", "message": "c", "source": "worker"},
        {"level": "CRITICAL", "message": "d", "source": "api"},
        {"level": "ERROR", "message": "too old", "source": "api", "timestamp": old},
    ]
    client.post("/logs/batch", json={"logs": logs})
    client.post("/alerts/rules", json={"name": "errors", "level": "ERROR", "threshold": 1})

    stats = client.get("/stats", params={"hours": 24}).json()
    assert stats["total"] == 4
    assert stats["by_level"]["INFO"] == 2
    assert stats["error_rate"] == 0.5
    assert stats["top_sources"][0] == {"source": "api", "count": 3}
    assert stats["source_count"] == 2
    assert stats["active_alerts"] == 1

    timeline_total = sum(sum(point["counts"].values()) for point in stats["timeline"])
    assert timeline_total == 4
    assert stats["bucket_minutes"] == 30
