from datetime import UTC, datetime, timedelta


def post_log(client, **overrides):
    payload = {"level": "INFO", "message": "user logged in", "source": "auth-service"}
    payload.update(overrides)
    return client.post("/logs", json=payload)


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_create_log(client):
    response = post_log(client, context={"user_id": 7})
    assert response.status_code == 201
    body = response.json()
    assert body["id"] > 0
    assert body["level"] == "INFO"
    assert body["context"] == {"user_id": 7}
    assert body["timestamp"].endswith("Z") or body["timestamp"].endswith("+00:00")


def test_level_is_case_insensitive(client):
    assert post_log(client, level="error").json()["level"] == "ERROR"
    assert post_log(client, level="Warn").json()["level"] == "WARNING"


def test_rejects_bad_input(client):
    assert post_log(client, level="LOUD").status_code == 422
    assert post_log(client, message="").status_code == 422
    assert post_log(client, source="   ").status_code == 422


def test_batch_insert(client):
    logs = [{"level": "INFO", "message": f"msg {i}", "source": "worker"} for i in range(25)]
    response = client.post("/logs/batch", json={"logs": logs})
    assert response.status_code == 201
    assert response.json() == {"inserted": 25}
    assert client.get("/logs").json()["total"] == 25


def test_batch_rejects_empty(client):
    assert client.post("/logs/batch", json={"logs": []}).status_code == 422


def test_filters_and_search(client):
    post_log(client, level="ERROR", message="payment declined", source="billing")
    post_log(client, level="CRITICAL", message="db connection lost", source="billing")
    post_log(client, level="INFO", message="payment ok", source="billing")
    post_log(client, level="ERROR", message="timeout", source="api")

    assert client.get("/logs", params={"level": "error"}).json()["total"] == 2
    assert client.get("/logs", params={"level": "ERROR,CRITICAL"}).json()["total"] == 3
    assert client.get("/logs", params={"source": "billing"}).json()["total"] == 3
    assert client.get("/logs", params={"q": "PAYMENT"}).json()["total"] == 2
    assert client.get("/logs", params={"level": "nope"}).status_code == 422


def test_search_treats_wildcards_literally(client):
    post_log(client, message="disk 100% full")
    post_log(client, message="disk 1000 blocks free")
    assert client.get("/logs", params={"q": "100%"}).json()["total"] == 1


def test_time_range_filter(client):
    old = datetime.now(UTC) - timedelta(days=2)
    post_log(client, timestamp=old.isoformat())
    post_log(client)
    since = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
    assert client.get("/logs", params={"start": since}).json()["total"] == 1


def test_pagination_newest_first(client):
    for i in range(5):
        post_log(client, message=f"msg {i}")
    page = client.get("/logs", params={"limit": 2, "offset": 1}).json()
    assert page["total"] == 5
    assert [log["message"] for log in page["items"]] == ["msg 3", "msg 2"]


def test_limit_is_bounded(client):
    assert client.get("/logs", params={"limit": 0}).status_code == 422
    assert client.get("/logs", params={"limit": 10_000}).status_code == 422


def test_get_single_log(client):
    log_id = post_log(client).json()["id"]
    assert client.get(f"/logs/{log_id}").status_code == 200
    assert client.get("/logs/9999").status_code == 404


def test_sources(client):
    post_log(client, source="api")
    post_log(client, source="api")
    post_log(client, source="worker")
    assert client.get("/sources").json() == [
        {"source": "api", "count": 2},
        {"source": "worker", "count": 1},
    ]


def test_export_csv(client):
    post_log(client, level="ERROR", message="boom, with a comma", context={"a": 1})
    post_log(client, level="INFO")
    response = client.get("/logs/export", params={"level": "ERROR"})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    lines = response.text.strip().splitlines()
    assert lines[0] == "id,timestamp,level,source,message,context"
    assert len(lines) == 2
    assert '"boom, with a comma"' in lines[1]


def test_naive_timestamp_is_treated_as_utc(client):
    body = post_log(client, timestamp="2026-01-01T12:00:00").json()
    assert body["timestamp"].startswith("2026-01-01T12:00:00")
    assert body["timestamp"].endswith(("Z", "+00:00"))


def test_api_key_required_when_configured(client, api_key):
    assert post_log(client).status_code == 401
    wrong = client.post(
        "/logs",
        json={"level": "INFO", "message": "hi", "source": "x"},
        headers={"X-API-Key": "wrong-key"},
    )
    assert wrong.status_code == 401
    response = client.post(
        "/logs",
        json={"level": "INFO", "message": "hi", "source": "x"},
        headers={"X-API-Key": api_key},
    )
    assert response.status_code == 201
    # reading logs doesn't need the key
    assert client.get("/logs").status_code == 200


def test_metrics_endpoint(client):
    post_log(client, level="ERROR")
    body = client.get("/metrics").text
    assert 'logflarex_logs_ingested_total{level="ERROR"}' in body
