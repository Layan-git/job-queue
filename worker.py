import json
import os
import random
import time

import redis

QUEUES = ["job_queue_high", "job_queue_normal", "job_queue_low"]  # checked in this order
MAX_RETRIES = 3
FAILURE_RATE = float(os.getenv("FAILURE_RATE", "0.3"))  # simulated failure chance
WORK_SECONDS = float(os.getenv("WORK_SECONDS", "2"))  # simulated work time


def connect() -> redis.Redis:
    return redis.Redis(
        host=os.getenv("REDIS_HOST", "localhost"),
        port=int(os.getenv("REDIS_PORT", "6379")),
        decode_responses=True,
        socket_timeout=None,
        socket_connect_timeout=5,
    )


def save(r: redis.Redis, job: dict) -> None:
    r.set(f"job:{job['id']}", json.dumps(job))


def process_job(r: redis.Redis, job: dict, failed: bool) -> str:
    """Apply the result of one attempt to a job. Returns the new status."""
    if not failed:
        job["status"] = "completed"
        save(r, job)
        return "completed"

    job["retries"] = job.get("retries", 0) + 1
    if job["retries"] < MAX_RETRIES:
        # Requeue to the job's original priority queue, so a retry keeps its priority.
        job["status"] = "retrying"
        save(r, job)
        r.lpush(f"job_queue_{job.get('priority', 'normal')}", json.dumps(job))
        return "retrying"

    job["status"] = "dead"
    save(r, job)
    r.lpush("dead_letter_queue", json.dumps(job))
    return "dead"


def run_forever(r: redis.Redis) -> None:
    print("Worker started: priority queues + retries + dead letter")
    while True:
        # Blocks until a job is available; brpop checks the queues in priority order.
        queue, job_data = r.brpop(QUEUES, timeout=0)
        job = json.loads(job_data)
        print(f"[{queue}] Job {job['id']} (retry #{job.get('retries', 0)})")

        failed = random.random() < FAILURE_RATE
        if not failed:
            time.sleep(WORK_SECONDS)
        status = process_job(r, job, failed)
        print(f"  -> {status} (retries: {job['retries']}/{MAX_RETRIES})")


if __name__ == "__main__":
    run_forever(connect())
