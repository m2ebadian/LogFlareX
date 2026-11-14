from datetime import UTC, datetime, timedelta

import httpx

from app.alerting import delete_old_logs, evaluate_rules
from app.models import Log

RULE = {"name": "Too many errors", "level": "ERROR", "threshold": 3, "window_minutes": 5}


def add_errors(client, count, source="api"):
    logs = [{"level": "ERROR", "message": "failed", "source": source} for _ in range(count)]
    client.post("/logs/batch", json={"logs": logs})


def test_rule_crud(client):
    created = client.post("/alerts/rules", json=RULE)
    assert created.status_code == 201
    rule = created.json()
    assert rule["level"] == "ERROR"
    assert rule["source"] is None
    assert rule["enabled"] is True

    updated = client.put(f"/alerts/rules/{rule['id']}", json={**RULE, "threshold": 10, "source": "api"})
    assert updated.json()["threshold"] == 10
    assert updated.json()["source"] == "api"

    assert len(client.get("/alerts/rules").json()) == 1
    assert client.delete(f"/alerts/rules/{rule['id']}").status_code == 204
    assert client.get(f"/alerts/rules/{rule['id']}").status_code == 404


def test_rule_validation(client):
    assert client.post("/alerts/rules", json={**RULE, "threshold": 0}).status_code == 422
    assert client.post("/alerts/rules", json={**RULE, "level": "SOMETIMES"}).status_code == 422
    assert client.post("/alerts/rules", json={**RULE, "webhook_url": "not a url"}).status_code == 422


def test_blank_level_and_source_mean_any(client):
    rule = client.post("/alerts/rules", json={**RULE, "level": "", "source": " "}).json()
    assert rule["level"] is None
    assert rule["source"] is None


def test_rule_fires_when_threshold_reached(client):
    client.post("/alerts/rules", json=RULE)
    add_errors(client, 2)
    assert client.post("/alerts/check").json() == []

    add_errors(client, 1)
    events = client.post("/alerts/check").json()
    assert len(events) == 1
    assert events[0]["count"] == 3
    assert events[0]["rule_name"] == "Too many errors"

    rule = client.get("/alerts/rules").json()[0]
    assert rule["firing"] is True
    assert rule["current_count"] == 3
    assert rule["last_triggered_at"] is not None


def test_cooldown_prevents_repeat_alerts(client, db):
    client.post("/alerts/rules", json={**RULE, "cooldown_minutes": 10})
    add_errors(client, 5)
    assert len(evaluate_rules(db)) == 1
    assert len(evaluate_rules(db)) == 0
    # pretend 11 minutes passed (logs are still inside a big enough window)
    later = datetime.now(UTC) + timedelta(minutes=11)
    client.put("/alerts/rules/1", json={**RULE, "cooldown_minutes": 10, "window_minutes": 60})
    assert len(evaluate_rules(db, now=later)) == 1


def test_source_filter_on_rule(client):
    client.post("/alerts/rules", json={**RULE, "source": "billing"})
    add_errors(client, 5, source="api")
    assert client.post("/alerts/check").json() == []


def test_disabled_rule_never_fires(client):
    client.post("/alerts/rules", json={**RULE, "enabled": False})
    add_errors(client, 5)
    assert client.post("/alerts/check").json() == []


def test_webhook_called(client, monkeypatch):
    calls = []

    def fake_post(url, json, timeout):
        calls.append((url, json))
        return httpx.Response(200)

    monkeypatch.setattr("app.alerting.httpx.post", fake_post)
    client.post("/alerts/rules", json={**RULE, "webhook_url": "https://hooks.example.com/abc"})
    add_errors(client, 3)

    events = client.post("/alerts/check").json()
    assert events[0]["webhook_status"] == "HTTP 200"
    url, payload = calls[0]
    assert url == "https://hooks.example.com/abc"
    assert "Too many errors" in payload["text"]
    assert payload["count"] == 3


def test_webhook_failure_is_recorded(client, monkeypatch):
    def broken_post(url, json, timeout):
        raise httpx.ConnectError("nope")

    monkeypatch.setattr("app.alerting.httpx.post", broken_post)
    client.post("/alerts/rules", json={**RULE, "webhook_url": "https://hooks.example.com/abc"})
    add_errors(client, 3)
    assert client.post("/alerts/check").json()[0]["webhook_status"] == "failed"


def test_events_history(client):
    rule_id = client.post("/alerts/rules", json=RULE).json()["id"]
    add_errors(client, 3)
    client.post("/alerts/check")
    events = client.get("/alerts/events", params={"rule_id": rule_id}).json()
    assert len(events) == 1
    # deleting the rule removes its history too
    client.delete(f"/alerts/rules/{rule_id}")
    assert client.get("/alerts/events").json() == []


def test_retention_deletes_old_logs(db):
    now = datetime.now(UTC)
    db.add_all(
        [
            Log(level="INFO", message="old", source="x", timestamp=now - timedelta(days=40)),
            Log(level="INFO", message="new", source="x", timestamp=now),
        ]
    )
    db.commit()
    assert delete_old_logs(db, days=30) == 1
    assert delete_old_logs(db, days=0) == 0
    assert db.query(Log).count() == 1
