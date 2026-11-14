# LogFlareX

[![CI](https://github.com/m2ebadian/LogFlareX/actions/workflows/ci.yml/badge.svg)](https://github.com/m2ebadian/LogFlareX/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.12-blue)
![License](https://img.shields.io/badge/license-MIT-green)

LogFlareX is a self-hosted log platform for small teams. Your services send their logs to a REST API, and you search them in a web dashboard. Alert rules can notify Slack or Discord when errors start piling up. The whole stack (FastAPI, PostgreSQL, React) starts with one `docker compose up`.

![Dashboard](docs/screenshots/dashboard.png)

## Features

- **Log ingestion**: send single logs or batches of up to 1,000 over HTTP. Each log can carry a structured `context` object, and you can protect ingestion with an API key.
- **Log explorer**: full-text search plus filters for level, source and time range, with pagination. Click a row to see its full context, export any filtered view to CSV, or turn on **live tail** to watch new logs arrive.
- **Dashboard**: log volume over time, error rate, a level breakdown, the busiest sources and the most recent errors. It refreshes every 15 seconds.
- **Alert rules**: for example, "20+ ERROR logs from any source within 5 minutes". A background worker checks the rules every 30 seconds and saves an entry to the alert history each time a rule fires.
- **Webhooks**: each rule can post to a webhook URL. The payload works with both Slack and Discord incoming webhooks without extra setup.
- **Cooldowns**: after a rule fires, it stays quiet for a set time, so a long incident doesn't spam your channel.
- **Retention**: logs older than `RETENTION_DAYS` are deleted automatically.
- **Prometheus metrics** at `/metrics`, plus optional Prometheus and Grafana containers.
- **Health check** at `/health`. It also checks the database connection.

## Screenshots

| Log explorer (filtered, row expanded) | Alert rules |
| --- | --- |
| ![Logs](docs/screenshots/logs.png) | ![Alerts](docs/screenshots/alerts.png) |

| Editing a rule | Mobile |
| --- | --- |
| ![Rule form](docs/screenshots/alert-rule-form.png) | <img src="docs/screenshots/mobile.png" alt="Mobile dashboard" width="300"> |

## Quick start

You need Docker with Compose v2.

```bash
git clone https://github.com/m2ebadian/LogFlareX.git
cd LogFlareX
cp .env.example .env        # optional, every setting has a default
docker compose up --build
```

| Service | URL |
| --- | --- |
| Dashboard | http://localhost:3000 |
| API + Swagger docs | http://localhost:8000/docs |

To fill the dashboard with realistic demo data (24 hours of logs from 5 fake services, plus a few alert rules):

```bash
pip install httpx
python scripts/seed_demo.py           # add --live to keep streaming new logs
```

## Sending logs

```bash
curl -X POST http://localhost:8000/logs \
  -H "Content-Type: application/json" \
  -d '{"level": "error", "message": "Payment failed for order #1042", "source": "checkout", "context": {"order_id": 1042}}'
```

`level` can be `DEBUG`, `INFO`, `WARNING` (or `WARN`), `ERROR` or `CRITICAL`, in any case. `timestamp` is optional and defaults to the time the server receives the log.

From Python:

```python
import httpx

httpx.post("http://localhost:8000/logs", json={
    "level": "INFO",
    "message": "Nightly backup finished",
    "source": "backup-job",
})
```

If `API_KEY` is set, add an `X-API-Key: <your key>` header to ingestion requests.

## API

| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/logs` | Ingest one log |
| `POST` | `/logs/batch` | Ingest up to 1,000 logs: `{"logs": [...]}` |
| `GET` | `/logs` | List logs. Query params: `level` (comma separated), `source`, `q`, `start`, `end`, `limit`, `offset` |
| `GET` | `/logs/{id}` | Get a single log |
| `GET` | `/logs/export` | Download the filtered logs as CSV (max 10,000 rows) |
| `GET` | `/sources` | Every source, with its log count |
| `GET` | `/stats?hours=24` | Totals, error rate, level breakdown, top sources and a timeline |
| `GET` `POST` | `/alerts/rules` | List or create alert rules |
| `GET` `PUT` `DELETE` | `/alerts/rules/{id}` | Read, update or delete a rule |
| `POST` | `/alerts/check` | Check every rule now instead of waiting for the worker |
| `GET` | `/alerts/events` | Alert history (filter with `rule_id`) |
| `GET` | `/health` | Service and database health |
| `GET` | `/metrics` | Prometheus metrics |

The interactive docs at `/docs` show every request and response schema.

### How alert rules work

A rule fires when at least `threshold` logs match its `level` and `source` within the last `window_minutes`. Leave `level` or `source` empty to match anything. After a rule fires, it won't fire again until `cooldown_minutes` have passed. Every time a rule fires, the event is saved to the history, and if the rule has a `webhook_url`, LogFlareX posts this JSON:

```json
{
  "text": "[LogFlareX] Error spike: 41 ERROR logs across all sources in the last 5 min (threshold 20)",
  "content": "...same message, for Discord...",
  "rule": "Error spike",
  "count": 41,
  "threshold": 20,
  "window_minutes": 5,
  "triggered_at": "2026-11-14T10:22:35+00:00"
}
```

## Configuration

Docker Compose reads these from `.env`. When running the API directly, set them as environment variables.

| Variable | Default | Description |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./logflarex.db` | SQLAlchemy URL. Compose sets this to its Postgres container |
| `API_KEY` | *(empty)* | When set, `POST /logs` and `POST /logs/batch` require the `X-API-Key` header |
| `RETENTION_DAYS` | `30` | Delete logs older than this. `0` keeps everything |
| `ALERT_CHECK_INTERVAL` | `30` | Seconds between alert checks |
| `ENABLE_WORKER` | `1` | Set to `0` to turn off the background worker |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `logflarex` | Postgres credentials (Compose only) |

## Project stats

| | |
| --- | --- |
| Backend tests | 31 tests, **96% line coverage**, run against both SQLite and PostgreSQL in CI |
| Backend code | ~820 lines of Python (app), ~360 lines of tests |
| Frontend code | ~2,150 lines of TypeScript/CSS, code-split by page (84 kB gzipped initial JS) |
| API endpoints | 16 |

### Benchmarks

These numbers come from `scripts/benchmark.py`, run against a single Uvicorn worker and PostgreSQL 16 on a 2-vCPU Linux VM, with about 100k logs in the table. Your numbers will depend on your hardware.

| Operation | Result |
| --- | --- |
| Batch ingest (`/logs/batch`, 1,000 per request) | **~13,900 logs/sec** |
| Single ingest (`/logs`, one client) | ~170 requests/sec, p50 5.6 ms |
| `GET /logs` (latest 50) | p50 12 ms |
| `GET /logs?level=ERROR&source=api` | p50 21 ms |
| `GET /logs?q=...` (full-text search) | p50 78 ms |
| `GET /stats?hours=24` | p50 64 ms |

## Local development

**Backend**

```bash
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload          # uses SQLite unless DATABASE_URL is set
```

**Frontend**

```bash
cd frontend
npm install
npm run dev                            # http://localhost:5173, proxies /api to localhost:8000
```

**Tests and linting**

```bash
cd backend
pytest --cov=app                       # SQLite
TEST_DATABASE_URL=postgresql://user:pass@localhost/logflarex_test pytest   # Postgres
ruff check . ../scripts && ruff format --check . ../scripts

cd ../frontend
npm run lint && npm run build
```

GitHub Actions runs all of these on every push and pull request, and builds the Docker images.

## Monitoring

To also start Prometheus (http://localhost:9090) and Grafana (http://localhost:3001, login `admin` / `admin`), run:

```bash
docker compose --profile monitoring up
```

Grafana comes with Prometheus already set up as a data source. Besides the default HTTP metrics, LogFlareX exports `logflarex_logs_ingested_total{level=...}` and `logflarex_alerts_triggered_total`.

## Project structure

```
backend/
  app/
    main.py          app setup, background worker, health check
    config.py        settings from environment variables
    database.py      engine, session, get_db dependency
    models.py        Log, AlertRule, AlertEvent tables
    schemas.py       request/response models and validation
    alerting.py      rule evaluation, webhooks, retention cleanup
    auth.py          optional API key check
    metrics.py       Prometheus counters
    routes/          logs, alerts and stats endpoints
  tests/
frontend/
  src/
    pages/           Dashboard, Logs, Alerts
    components/      sidebar, level badge, range picker, rule form
    hooks/           usePolling
    api.ts           typed API client
monitoring/          Prometheus and Grafana config
scripts/             demo data seeder and benchmark
```

## Upgrading from v0.1

The `logs` table now has a `context` column and stores timestamps with a time zone. Tables are created on startup but never altered, so if you ran the old version, reset the database first with `docker compose down -v`.

## Next steps

- Database migrations with Alembic
- Login for the dashboard (right now, only ingestion can be protected)
- Saved searches

## License

MIT, see [LICENSE](LICENSE).
