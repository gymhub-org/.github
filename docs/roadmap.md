# Roadmap and current status

Single entry point for anyone (person or agent session) picking up GymHub work.
Read this first, then the detailed spec linked from each phase.
Update the **Status** column and the **Log** at the end of every merged PR.

Last updated: 2026-12-13 (repository split done).

## Where we are

- Phase 1 (pre-split cleanup) is done.
- Phase 4 (split into the `gymhub-org` organization) is **done** (2026-12-13), **before** finishing
  phase 2. The monorepo `IvanSevill/GymHub` is frozen as history.
- Phase 2 (Fitbit → Google Health API migration) is in progress and continues **per repository**:
  units 2-5 and 8 in `gymhub-backend`, unit 6 in `gymhub-ai`, unit 7 in `gymhub-frontend`. Unit 1
  was merged in the monorepo; unit 0 is being ported to `gymhub-backend`.
- Production runs on Dokploy (see the table in `docs/TODO.md`). The public domain is
  `gymhub.ivansevill.com`.

## Hosting: why a self-managed VPS

GymHub used to run on free tiers of Render (backend), Vercel (frontend) and Supabase (database),
because there was no server of its own. It now runs on a **VPS on Oracle Cloud, granted free of
charge** after an application process, with Dokploy on top.

- **Same zero-cost philosophy**: the project still costs nothing to host.
- **More control**: no cold starts, no vendor limits, full ownership of the data, and one place to
  observe and operate every service.
- This is the context for the TFG comparison of both deployment models (see `docs/TODO.md`).

## Phases, in order

| # | Phase | Status | Details |
|---|---|---|---|
| 1 | Pre-split cleanup of the monorepo | Done (PR #72) | Legacy hosting files, dead MCP database code, pinned dependencies |
| 2 | Fitbit Web API → Google Health API migration | In progress (per repository after the split) | [`new-implementations/migration-google-health-api.md`](new-implementations/migration-google-health-api.md) |
| 3 | Public launch on `gymhub.ivansevill.com` | Pending | Homepage and privacy policy on the domain, OAuth redirect URIs, CORS, `VITE_API_URL` |
| 4 | Split the monorepo into the `gymhub-org` GitHub organization | Done (2026-12-13) | See [Repository split](#repository-split) |
| 5 | Dockerfile and CI/CD per repository | Pending | See [CI/CD and branching](#cicd-and-branching) |
| 6 | Docs and ADR (monorepo vs organization) | Pending | |
| 7 | Later: cross-repository end-to-end tests | Postponed | |
| 8 | Exercise catalog: global catalog, aliases, open library, unit validation | Spec ready; 20 decisions taken, 2 open items | [`new-implementations/exercise-catalog.md`](new-implementations/exercise-catalog.md); reconciled with Q1, Q3 and Q4 of the [refactor plan](new-implementations/refactor-plan.md) |

Phase 2 was planned to finish in the monorepo before the split; it was decided on 2026-12-13 to split
first and finish it per repository. Phase 3 shares the OAuth work with phase 2
(the new OAuth client is created with the final domain from the start).

## Repository split

- Organization: `gymhub-org` (created by the project owner on GitHub). Split done on 2026-12-13.
- Repositories:
  - [`gymhub-backend`](https://github.com/gymhub-org/gymhub-backend): was `backend/`
  - [`gymhub-frontend`](https://github.com/gymhub-org/gymhub-frontend): was `frontend-react/`
  - [`gymhub-ai`](https://github.com/gymhub-org/gymhub-ai): was `ai-server/` and `gymhub-mcp/` (the MCP server depends on the AI server; both folders keep their relative layout)
  - [`gymhub-tfg`](https://github.com/gymhub-org/gymhub-tfg): the thesis, **private**
  - [`.github`](https://github.com/gymhub-org/.github): org profile and project-wide docs (this folder)
- Method: `git filter-repo` per folder from `develop` at `2bd652a`, keeping history. The thesis was
  imported as a single commit (it was never tracked in the monorepo).
- Docs: roadmap, TODO and cross-cutting specs live here; per-service `README.md`, `CLAUDE.md`,
  `docs/architecture.md` and `docs/environment.md` live in each repository; the frontend-only UI
  docs (`docs/UI/`) and the analytics 4-states spec moved to `gymhub-frontend`.
- `gymhub-mcp` reaches data only through the backend REST API; it never talks to the database.

## CI/CD and branching

Applies to the `gymhub-org` repositories. The old monorepo used a `develop` + `main` flow.

- **Trunk-based on `main`**: short-lived branches (`feat/`, `fix/`, ...) → PR → `main`.
- Modeled on the EvalHub pipeline:

| Event | What happens |
|---|---|
| Pull request | Lint, tests, Trivy filesystem scan. No image is published. |
| Merge to `main` | Build the image and push it to GHCR as `:sha-<short>` and `:main`. **No deploy.** |
| Tag `vX.Y.Z` on `main` | Retag that same image as `:X.Y.Z` and `:latest`, scan it with Trivy (blocking), deploy it to production on Dokploy. |

- Production deploys **only** on a semver tag. Rollback = redeploy an earlier tag.
- One production environment, no staging.
- The frontend reads its API URL at runtime (`env.js`), because `VITE_*` variables are build-time.

## Decisions log

| Date | Decision |
|---|---|
| 2026-12-13 | Split into `gymhub-org` with `gymhub-backend`, `gymhub-frontend`, `gymhub-ai` and `gymhub-tfg` (private). |
| 2026-12-13 | Trunk-based on `main`; build on merge, deploy only on semver tag. |
| 2026-12-13 | ~~Fitbit migration before the split, in the monorepo.~~ Superseded: split done first (same day); the migration continues per repository. |
| 2026-12-13 | Public launch on `gymhub.ivansevill.com` **without** Google OAuth verification: Production-unverified mode, 100-user cap and warning screen accepted. |
| 2026-12-13 | Migration decisions (OAuth client, legacy data, naming, webhooks): see the migration spec. |
| 2026-12-13 | Secret rotation and the private thesis backup are deferred; secrets will be set again in Dokploy. |
| 2026-12-23 | Exercise catalog goals agreed (global catalog, Calendar history kept through aliases, open library as standard, per-unit set validation, admin panel review, i18n-ready names). Decisions 1-20 taken (English canonical names, names as DB translations, per-user language, no rewrite of old events, free-exercise-db data, custom entries for unmatched owner exercises, request flow kept, pending-mapping list, translation files, per-unit validation, RESTRICT cascades, secondary muscles, exercise detail screen with body figure, library fully local and offline); principle: modular, simple, scalable. Open items O6-O7 in the exercise catalog spec. |

## Log

| Date | PR | Change |
|---|---|---|
| 2026-12-13 | #72 | Pre-split cleanup: removed Render/Vercel/Supabase leftovers and dead `gymhub-mcp` database code, pinned `gymhub-mcp` dependencies, synced `develop` with `main`. |
| 2026-12-13 | #73 | Migration unit 1: `backend/app/health/` with the `HealthProvider` interface and the `LegacyFitbitProvider` adapter. |
| 2026-12-13 | split | Phase 4 done: monorepo (`develop` at `2bd652a`) split into `gymhub-org/gymhub-backend`, `gymhub-org/gymhub-frontend`, `gymhub-org/gymhub-ai`, private `gymhub-org/gymhub-tfg` and `gymhub-org/.github`. History kept, one adaptation commit per code repo. Done before finishing the Fitbit migration. |

## Known issues

- Pre-existing test failures (inherited from the monorepo `develop`) (not caused by recent work):
  - `gymhub-backend`: `tests/test_weight.py::test_log_weight_upserts_same_date`
  - `gymhub-ai`: 7 tests in `gymhub-mcp/tests/test_read_tools_batch2.py` and `test_read_tools_rest.py`, which still
    expect old backend endpoints (for example `/workouts/fitbit-pending`).
- `ai-server` and `gymhub-mcp` pin `pydantic==2.11.10`, which has no Python 3.14 wheels: test them on
  Python 3.11, the version in `ai-server/Dockerfile` (`gymhub-ai`). The backend uses Python 3.14.
- The Vercel GitHub integration still runs preview checks on PRs; it should be disconnected.
