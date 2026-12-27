# End-to-end and load tests

A throwaway copy of the three services, checked together. Nothing here reaches production, Google or
Gemini: the Docker network has no way out, the database lives in memory and every credential is fake.

## What runs

| Container | What it is |
|---|---|
| `db` | PostgreSQL, discarded with the container |
| `backend`, `ai`, `frontend` | Built from the three service checkouts, unchanged |
| `fakes` | Fake Google sign-in, Calendar and Gemini ([`fakes/google.py`](fakes/google.py)) |
| `runner` | Runs the tests from inside the network |

The services call Google by its real host names. [`shim/sitecustomize.py`](shim/sitecustomize.py), loaded
through `PYTHONPATH`, sends those calls to `fakes`.

The backend needs a token encryption key to start; `compose.yml` carries a fixed fake one. Its image
migrates the database before serving, so every run also exercises the migrations on an empty database.

## Smoke test

[`tests/smoke.py`](tests/smoke.py) checks:

- the frontend serves the app and points at the backend;
- sign-in, then the separate Calendar connection and calendar selection;
- the assistant is refused (`403 consent_required`) until the user consents;
- Calendar sync in both directions. Direction, language, number of sets and operation are combined
  **pair-wise**: every pair of values appears in one of six cases;
- a chat question answered through the AI server, the MCP tool and the backend, and stored.

It does not drive a browser, and Google Health is not covered.

## Run it

With `gymhub-backend`, `gymhub-ai` and `gymhub-frontend` cloned next to this repository (or set
`BACKEND_DIR`, `AI_DIR` and `FRONTEND_DIR`):

```bash
cd e2e && docker compose up -d --build --wait && docker compose run --rm runner python /e2e/tests/smoke.py
```

```bash
cd e2e && docker compose --profile test down -v
```

Start from an empty stack each time: the test expects a new database.

In CI, the [`End-to-end`](../.github/workflows/e2e.yml) workflow tests the `main` branch of the three
services every day, on demand and on pull requests that change these tests. The service repositories
do not call it on their own pull requests.

## Load tests

On demand only. On a running stack:

```bash
cd e2e && docker compose run --rm runner python /e2e/load/load.py
```

`LOAD_USERS` (default 10) and `LOAD_SECONDS` (default 20) set the size. In CI, run the workflow by hand
and tick **load**.

### Results

2026-12-27, on a laptop (Intel Core Ultra 7 355, 8 threads) that was busy with other work (load average
about 16), with the whole stack and the load generator on the same machine. `main` of the three services
(backend `24f4830`, frontend `86cd2bb`, AI `5d4a11d`), 10 concurrent users with 60 workouts each, 20 s
per endpoint, two backend workers.

| Endpoint | Requests | Requests/s | p50 ms | p95 ms | p99 ms | Errors |
|---|---|---|---|---|---|---|
| `GET /auth/me` | 2225 | 111 | 89 | 119 | 139 | 0 |
| `GET /workouts` | 1531 | 77 | 122 | 217 | 328 | 0 |
| `GET /exercises/search?q=press` | 2593 | 130 | 73 | 119 | 156 | 0 |
| `GET /analytics/summary` | 2840 | 142 | 70 | 91 | 107 | 0 |
| `GET /analytics/max-lifts` | 1439 | 72 | 134 | 195 | 265 | 0 |
| `GET /analytics/volume-trend` | 2375 | 119 | 84 | 110 | 123 | 0 |

Read them as a rough baseline, **not as production capacity**: the hardware differs, the catalog is
nearly empty, rate limits are off and only reads are measured. The machine's other work moves the numbers
a lot: an earlier run the same day, with less load, listed workouts more than twice as fast. Compare runs
only on an idle machine.
