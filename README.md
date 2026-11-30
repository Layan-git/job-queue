# Distributed Job Queue

![tests](https://github.com/Layan-git/job-queue/actions/workflows/tests.yml/badge.svg)

A production-style job queue built with **FastAPI**, **Redis**, and **Python**. Supports priority queues, automatic retries, a dead-letter queue, and a live dashboard.

## Architecture

```
client ──POST /jobs──► FastAPI (main.py) ──LPUSH──► Redis queues: high / normal / low
                                                         │
                                         worker.py ◄─BRPOP (high first)
                                            │
                     success ──► status "completed"
                     failure ──► retry in the SAME priority queue (up to 3 attempts)
                                 └─► 3rd failure ──► dead_letter_queue, status "dead"
```

- **API** (`main.py`) – submit jobs, check status, list recent jobs, queue stats.
- **Redis** – in-memory queues and job storage.
- **Worker** (`worker.py`) – picks jobs in priority order, simulates work and failures, handles retries.
- **Dashboard** (`dashboard.html`) – submit jobs and watch queues and statuses update live.

## Features

- ✅ Priority queues: `high`, `normal`, `low` (invalid priorities are rejected with `422`)
- ✅ Automatic retries (up to 3 attempts) that **keep the job's original priority**
- ✅ Dead-letter queue for permanently failed jobs
- ✅ Job status: `pending` → `retrying` → `completed` / `dead`
- ✅ Live dashboard at `/dashboard` and interactive API docs at `/docs`
- ✅ Unit tests (pytest + fakeredis), Docker Compose, and GitHub Actions CI

## API

| Method | Path | Description |
|---|---|---|
| `POST` | `/jobs?priority=high` | Submit a job (JSON body = payload) |
| `GET` | `/jobs/{job_id}` | Job status (`404` if unknown) |
| `GET` | `/jobs` | 50 most recent jobs |
| `GET` | `/stats` | Queue lengths and dead-letter count |
| `GET` | `/dashboard` | Live dashboard |

```bash
curl -X POST "http://localhost:8000/jobs?priority=high" -H "Content-Type: application/json" -d '{"task": "send_email"}'
```

## Run with Docker (recommended)

```bash
docker compose up --build
# open http://localhost:8000/dashboard
```

## Run locally

```bash
brew install redis && brew services start redis

python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

uvicorn main:app --reload     # terminal 1: API
python worker.py              # terminal 2: worker
```

Settings (environment variables): `REDIS_HOST`, `REDIS_PORT`, `FAILURE_RATE` (default `0.3`), `WORK_SECONDS` (default `2`).

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

Tests use `fakeredis`, so no Redis server is needed.
