import json
import os
import uuid
from pathlib import Path
from typing import Literal

import redis
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

PRIORITIES = ["high", "normal", "low"]
RECENT_JOBS_KEY = "jobs:recent"
RECENT_JOBS_LIMIT = 50
DASHBOARD_FILE = Path(__file__).parent / "dashboard.html"

app = FastAPI(title="Distributed Job Queue")
r = redis.Redis(
    host=os.getenv("REDIS_HOST", "localhost"),
    port=int(os.getenv("REDIS_PORT", "6379")),
    decode_responses=True,
)


def queue_name(priority: str) -> str:
    return f"job_queue_{priority}"


@app.post("/jobs")
def create_job(payload: dict, priority: Literal["high", "normal", "low"] = "normal"):
    job_id = str(uuid.uuid4())
    job_data = {
        "id": job_id,
        "status": "pending",
        "payload": payload,
        "retries": 0,
        "priority": priority,
    }
    r.set(f"job:{job_id}", json.dumps(job_data))
    r.lpush(queue_name(priority), json.dumps(job_data))
    r.lpush(RECENT_JOBS_KEY, job_id)
    r.ltrim(RECENT_JOBS_KEY, 0, RECENT_JOBS_LIMIT - 1)
    return {"job_id": job_id, "status": "pending", "priority": priority}


@app.get("/jobs/{job_id}")
def get_job(job_id: str):
    data = r.get(f"job:{job_id}")
    if not data:
        raise HTTPException(status_code=404, detail="Job not found")
    return json.loads(data)


@app.get("/jobs")
def list_recent_jobs():
    jobs = []
    for job_id in r.lrange(RECENT_JOBS_KEY, 0, -1):
        data = r.get(f"job:{job_id}")
        if data:
            jobs.append(json.loads(data))
    return jobs


@app.get("/stats")
def stats():
    return {
        "queues": {p: r.llen(queue_name(p)) for p in PRIORITIES},
        "dead_letter": r.llen("dead_letter_queue"),
    }


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard():
    return DASHBOARD_FILE.read_text(encoding="utf-8")
