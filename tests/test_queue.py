import json

import fakeredis
import pytest
from fastapi.testclient import TestClient

import main
import worker


@pytest.fixture
def r(monkeypatch):
    fake = fakeredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr(main, "r", fake)
    return fake


@pytest.fixture
def client(r):
    return TestClient(main.app)


def test_create_job_goes_to_its_priority_queue(client, r):
    res = client.post("/jobs?priority=high", json={"task": "email"})
    assert res.status_code == 200
    job_id = res.json()["job_id"]
    assert r.llen("job_queue_high") == 1
    assert client.get(f"/jobs/{job_id}").json()["status"] == "pending"


def test_invalid_priority_is_rejected(client, r):
    assert client.post("/jobs?priority=urgent", json={}).status_code == 422
    assert r.keys("job_queue_*") == []


def test_unknown_job_returns_404(client):
    assert client.get("/jobs/does-not-exist").status_code == 404


def test_stats_counts_queues(client):
    client.post("/jobs?priority=low", json={})
    client.post("/jobs?priority=low", json={})
    assert client.get("/stats").json() == {"queues": {"high": 0, "normal": 0, "low": 2}, "dead_letter": 0}


def test_dashboard_is_served(client):
    res = client.get("/dashboard")
    assert res.status_code == 200
    assert "Job Queue Dashboard" in res.text


def test_success_marks_job_completed(r):
    job = {"id": "1", "status": "pending", "payload": {}, "retries": 0, "priority": "normal"}
    assert worker.process_job(r, job, failed=False) == "completed"
    assert json.loads(r.get("job:1"))["status"] == "completed"


def test_retry_keeps_original_priority(r):
    job = {"id": "2", "status": "pending", "payload": {}, "retries": 0, "priority": "high"}
    assert worker.process_job(r, job, failed=True) == "retrying"
    assert r.llen("job_queue_high") == 1
    assert r.llen("job_queue_normal") == 0


def test_third_failure_goes_to_dead_letter(r):
    job = {"id": "3", "status": "retrying", "payload": {}, "retries": 2, "priority": "low"}
    assert worker.process_job(r, job, failed=True) == "dead"
    assert r.llen("dead_letter_queue") == 1
    assert json.loads(r.get("job:3"))["status"] == "dead"
