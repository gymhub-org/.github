"""Load test of the busiest endpoints: concurrent users, one endpoint at a time.

Prints a Markdown table. LOAD_USERS and LOAD_SECONDS set the size of the run.
"""
import os
import statistics
import time
from concurrent.futures import ThreadPoolExecutor

from client import BACKEND, add_event, connect_calendar, new_calendar, sign_in, sync

USERS = int(os.environ["LOAD_USERS"])
SECONDS = int(os.environ["LOAD_SECONDS"])
WORKOUTS_PER_USER = 60

ENDPOINTS = [
    "/auth/me",
    "/workouts",
    "/exercises/search?q=press",
    "/analytics/summary",
    "/analytics/max-lifts",
    "/analytics/volume-trend",
]


def prepare(number):
    email = f"load{number}@example.com"
    session = sign_in(email)
    connect_calendar(session, email)
    calendar_id = new_calendar(session)
    for day in range(1, WORKOUTS_PER_USER + 1):
        add_event(calendar_id, f"Load {day}", ["Pecho - E2E Press 40x10, 45x8, 50x6"], day)
    sync(session)
    return session


def hammer(session, path, stop_at):
    times, errors = [], 0
    while time.monotonic() < stop_at:
        started = time.perf_counter()
        try:
            errors += not session.get(BACKEND + path, timeout=30).ok
        except OSError:
            errors += 1
        times.append((time.perf_counter() - started) * 1000)
    return times, errors


def main():
    sessions = [prepare(n) for n in range(USERS)]
    print(f"{USERS} concurrent users, {WORKOUTS_PER_USER} workouts each, {SECONDS} s per endpoint\n")
    print("| Endpoint | Requests | Requests/s | p50 ms | p95 ms | p99 ms | Errors |")
    print("|---|---|---|---|---|---|---|")
    failed = 0
    with ThreadPoolExecutor(USERS) as pool:
        for path in ENDPOINTS:
            stop_at = time.monotonic() + SECONDS
            results = list(pool.map(lambda s: hammer(s, path, stop_at), sessions))
            times = sorted(t for r in results for t in r[0])
            errors = sum(r[1] for r in results)
            cuts = statistics.quantiles(times, n=100)
            failed += errors
            print(f"| `GET {path}` | {len(times)} | {len(times) / SECONDS:.0f} | {cuts[49]:.0f} | {cuts[94]:.0f} "
                  f"| {cuts[98]:.0f} | {errors} |")
    if failed:
        raise SystemExit(f"{failed} requests failed")


if __name__ == "__main__":
    main()
