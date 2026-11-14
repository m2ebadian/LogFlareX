# LogFlareX

[![CI](https://github.com/m2ebadian/LogFlareX/actions/workflows/ci.yml/badge.svg)](https://github.com/m2ebadian/LogFlareX/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.12-blue)
![License](https://img.shields.io/badge/license-MIT-green)

LogFlareX is a small self-hosted logging and alerting tool. Your apps send logs to it over HTTP, you can search through them in a web dashboard, and it can ping Slack or Discord when errors start piling up. The backend is FastAPI + PostgreSQL and the frontend is React, and everything runs with one `docker compose up`.

I wanted something like a mini Datadog/Papertrail that I actually understood end to end, so I built one.

![Dashboard](docs/screenshots/dashboard.png)

## Features

- Send logs one at a time or in batches (up to 1,000 per request). Logs can include a `context` object for extra data like a user id or request id.
- Search logs and filter by level, source and time range. Clicking a row shows the full log, and there's a CSV export button.
- Live tail mode that keeps pulling in new logs every couple of seconds.
- Dashboard with log volume over time, error rate, a breakdown by level, the busiest sources and the latest errors.
- Alert rules like "20 or more ERROR logs in 5 minutes". A background job checks them every 30 seconds and keeps a history of every time one fires.
- Webhooks for alerts. The same payload works for both Slack and Discord.
- Cooldowns so one long outage doesn't spam your channel.
- Old logs get deleted automatically after `RETENTION_DAYS`.
- Optional API key for sending logs.
- `/metrics` for Prometheus, and an optional Prometheus + Grafana setup in Docker Compose.

## Screenshots

| Log explorer (filtered, row expanded) | Alert rules |
| --- | --- |
| ![Logs](docs/screenshots/logs.png) | ![Alerts](docs/screenshots/alerts.png) |

| Editing a rule | Mobile |
| --- | --- |
| ![Rule form](docs/screenshots/alert-rule-form.png) | <img src="docs/screenshots/mobile.png" alt="Mobile dashboard" width="300"> |

## Quick start

You just need Docker (with Compose v2).

```bash
git clone https://github.com/m2ebadian/LogFlareX.git
cd LogFlareX
cp .env.example .env        # optional, everything has a default
docker compose up --build
```

Then open:

| | |
| --- | --- |
| Dashboard | http://localhost:3000 |
| API docs (Swagger) | http://localhost:8000/docs |

The dashboard looks pretty empty at first, so there's a script that fills it with fake data. It generates a day of logs from 5 made-up services, with a few error spikes, and adds some alert rules:

```bash
pip install httpx
python scripts/seed_demo.py           # add --live to keep sending new logs
```

## Sending logs

With curl:

```bash
curl -X POST http://localhost:8000/logs \
  -H "Content-Type: application/json" \
  -d '{"level": "error", "message": "Payment failed for order #1042", "source": "checkout", "context": {"order_id": 1042}}'
```

Or from Python:

```python
import httpx

httpx.post("http://localhost:8000/logs", json={
    "level": "INFO",
    "message": "Nightly backup finished",
    "source": "backup-job",
})
```

The level can be `DEBUG`, `INFO`, `WARNING` (`WARN` works too), `ERROR` or `CRITICAL`, and casing doesn't matter. If you leave out `timestamp`, the server uses the time it received the log. If you set `API_KEY`, you also need to send an `X-API-Key` header.

## API

| Method | Path | What it does |
| --- | --- | --- |
| `POST` | `/logs` | Add one log |
| `POST` | `/logs/batch` | Add up to 1,000 logs: `{"logs": [...]}` |
| `GET` | `/logs` | List logs. Filters: `level` (comma separated), `source`, `q`, `start`, `end`, `limit`, `offset` |
| `GET` | `/logs/{id}` | Get one log |
| `GET` | `/logs/export` | Same filters as `/logs`, but downloads a CSV (max 10,000 rows) |
| `GET` | `/sources` | All sources and how many logs each one has |
| `GET` | `/stats?hours=24` | Numbers for the dashboard (totals, error rate, timeline, etc.) |
| `GET` `POST` | `/alerts/rules` | List or create alert rules |
| `GET` `PUT` `DELETE` | `/alerts/rules/{id}` | Get, update or delete a rule |
| `POST` | `/alerts/check` | Run the alert check right now |
| `GET` | `/alerts/events` | Alert history (can filter by `rule_id`) |
| `GET` | `/health` | Checks that the API and the database are up |
| `GET` | `/metrics` | Prometheus metrics |

The full request/response schemas are in the Swagger docs at `/docs`.

### How alert rules work

A rule fires when at least `threshold` logs matching its `level` and `source` show up within the last `window_minutes`. If you leave `level` or `source` empty, it matches everything. Once a rule fires, it won't fire again until `cooldown_minutes` have passed.

Each time a rule fires, it gets saved to the history. If the rule has a `webhook_url`, the app also sends a POST like this:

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

Slack reads the `text` field and Discord reads `content`, which is why the message is in there twice.

## Configuration

These go in `.env` when using Docker, or as environment variables when running the API by itself.

| Variable | Default | Description |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./logflarex.db` | Database connection. Docker Compose points this at Postgres |
| `API_KEY` | *(empty)* | If set, sending logs requires the `X-API-Key` header |
| `RETENTION_DAYS` | `30` | Logs older than this get deleted. `0` keeps everything |
| `ALERT_CHECK_INTERVAL` | `30` | How often (in seconds) alert rules get checked |
| `ENABLE_WORKER` | `1` | Set to `0` to turn off the background job |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `logflarex` | Postgres login (Docker only) |

## Project stats

| | |
| --- | --- |
| Backend tests | 31 tests, 96% coverage, run on both SQLite and PostgreSQL in CI |
| Backend code | ~820 lines of Python, plus ~360 lines of tests |
| Frontend code | ~2,150 lines of TypeScript/CSS, split by page (84 kB gzipped on first load) |
| API endpoints | 16 |

### Benchmarks

I measured these with `scripts/benchmark.py` on a 2 vCPU Linux VM: one Uvicorn worker, PostgreSQL 16, about 100k logs in the table. They're just to give a rough idea, and your numbers will be different.

| Test | Result |
| --- | --- |
| Batch insert (`/logs/batch`, 1,000 per request) | ~13,900 logs/sec |
| Single insert (`/logs`, one client) | ~170 requests/sec, median 5.6 ms |
| `GET /logs` (latest 50) | median 12 ms |
| `GET /logs?level=ERROR&source=api` | median 21 ms |
| `GET /logs?q=...` (text search) | median 78 ms |
| `GET /stats?hours=24` | median 64 ms |

## Local development

Backend:

```bash
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload          # uses SQLite unless you set DATABASE_URL
```

Frontend:

```bash
cd frontend
npm install
npm run dev                            # http://localhost:5173, forwards /api to localhost:8000
```

Tests and linting:

```bash
cd backend
pytest --cov=app                       # SQLite
TEST_DATABASE_URL=postgresql://user:pass@localhost/logflarex_test pytest   # Postgres
ruff check . ../scripts && ruff format --check . ../scripts

cd ../frontend
npm run lint && npm run build
```

GitHub Actions runs all of this on every push and PR, and also builds the Docker images.

## Monitoring

If you want Prometheus (http://localhost:9090) and Grafana (http://localhost:3001, login `admin` / `admin`) too:

```bash
docker compose --profile monitoring up
```

Grafana is already connected to Prometheus. Besides the normal request metrics, the app tracks `logflarex_logs_ingested_total{level=...}` and `logflarex_alerts_triggered_total`.

## Project structure

```
backend/
  app/
    main.py          app setup, background job, health check
    config.py        settings from env variables
    database.py      database connection and sessions
    models.py        database tables (logs, alert rules, alert events)
    schemas.py       request/response models and validation
    alerting.py      checking rules, sending webhooks, deleting old logs
    auth.py          API key check
    metrics.py       Prometheus counters
    routes/          logs, alerts and stats endpoints
  tests/
frontend/
  src/
    pages/           Dashboard, Logs, Alerts
    components/      sidebar, level badge, time range picker, rule form
    hooks/           usePolling
    api.ts           API client
monitoring/          Prometheus and Grafana config
scripts/             demo data script and benchmark
```

## If you ran the old version

The `logs` table changed: there's a new `context` column, and timestamps now store a timezone. The app creates tables on startup but doesn't migrate existing ones, so if you ran the first version, wipe the database with `docker compose down -v` before starting this one.

## Things I want to add

- Proper database migrations with Alembic
- A login for the dashboard (right now only sending logs can be locked down)
- Saved searches

## License

MIT, see [LICENSE](LICENSE).
