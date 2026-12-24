# Roadmap and current status

Single entry point for anyone (person or agent session) picking up GymHub work.
Read this first, then the detailed spec linked from each phase.
Update the **Status** column and the **Log** at the end of every merged PR.

Last updated: 2026-12-23 (v1.2.0 released; exercise catalog phase 1 in progress).

## Where we are

- Production runs **v1.2.0** in `gymhub-backend`, `gymhub-ai` and `gymhub-frontend` (tagged and
  deployed on 2026-12-23), with `HEALTH_PROVIDER=google`. Fitbit is fully removed, including the API
  contract (neutral `health_*` names; database tables keep their Fitbit names for now).
- Phase 2 (Fitbit → Google Health) is **done**. Test audit phases 1 and 2 are merged in the three
  repositories (`docs/test-audit.md` in each).
- Phase 8 (exercise catalog and set model): phase 1 (1a-1h), phase 2 (2a, 2b tool, 2c), phase 3
  (3a-3c), 6a and 6b merged on 2026-12-24; nothing of it deployed yet. The phase 1 migrations were
  rehearsed on PostgreSQL 18, and the 2b mapping on a restored copy of production. See
  [Next steps](#next-steps).
- **Owner decision (2026-12-24): no backward compatibility.** The old data is normalized to the
  standard (English names, merged duplicates, set model) and the past Google Calendar events are
  rewritten to the standard notation, with extreme care (backup, dry run with verification, owner
  review, batched apply, restore). The legacy-compat code is removed afterwards.
- The monorepo `IvanSevill/GymHub` is frozen as history. Production runs on Dokploy; the public
  domain is `gymhub.ivansevill.com`.

## Next steps

Handoff updated on 2026-12-24 (PostgreSQL rehearsal and production pre-flight done). In this order:

1. **In progress:** 4a (import the vendored free-exercise-db snapshot, commit `a304abf2`, raw
   SHA-256 `92bc8e1d…`), 6c (exercise detail screen with the body figure), frontend create-calendar
   in Settings and the i18n base.
2. Then 4b (translations), 4c (catalog search), phase 5 (admin panel review).
3. **Release** (owner decides the tag), then in production, each step approved by the owner: run
   `scripts/map_owner_history.py` after a `pg_dump` (dry run first), then the Calendar rewrite
   (`scripts/rewrite_calendar_events.py`: backup, dry run, review, batched apply). The first sync
   after the rewrite drops the 0 kg placeholder sets, which cannot be printed.
4. **Remove the legacy-compat code** (old Calendar formats, legacy write-back, later the
   `value`/`measurement` columns) once the rewrite is applied.
5. **GPS**: the safe frontend fix is merged (map only with `has_gps`, clear empty state). Still to do:
   test with a real GPS run, then decide fix or remove.
6. **Refactor pass** once the catalog, the set model and cardio are implemented, starting from
   [`new-implementations/refactor-plan.md`](new-implementations/refactor-plan.md) re-audited against
   the code.

Smaller pending items: remove `FITBIT_*` variables from Dokploy and from the `.env.example` files;
rename the Fitbit database tables and columns with a real migration; atomic chat rate-limit count in
the backend; product decision on workouts with an empty title or no sets; test phase 3 (pair-wise
Calendar sync, remaining 4-state components, E2E smoke).

### Local development stack

A local stack can run the three services against a throwaway SQLite database, never production:
backend on `localhost:8000` (`DATABASE_URL=sqlite:///...`, `ENVIRONMENT=development`), AI server on
`localhost:8001`, frontend on `localhost:5173`. URLs are passed at start, overriding the `.env` files;
each repository's `.env` only holds secrets and Google client IDs (the frontend needs
`VITE_GOOGLE_CLIENT_ID`; `GOOGLE_CLIENT_ID` without prefix is only read by the Docker entrypoint).
The Google OAuth clients need `http://localhost:5173` as a JavaScript origin and
`http://localhost:8000/auth/health/callback` as a redirect URI. Saving a workout locally still writes
to the real Google Calendar.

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
| 2 | Fitbit Web API → Google Health API migration | Done (v1.1.0 on 2026-12-20; Fitbit removed in v1.2.0 on 2026-12-23) | [`new-implementations/migration-google-health-api.md`](new-implementations/migration-google-health-api.md) |
| 3 | Public launch on `gymhub.ivansevill.com` | Pending | Homepage and privacy policy on the domain, OAuth redirect URIs, CORS, `VITE_API_URL` |
| 4 | Split the monorepo into the `gymhub-org` GitHub organization | Done (2026-12-13) | See [Repository split](#repository-split) |
| 5 | Dockerfile and CI/CD per repository | Pending | See [CI/CD and branching](#cicd-and-branching) |
| 6 | Docs and ADR (monorepo vs organization) | Pending | |
| 7 | Later: cross-repository end-to-end tests | Postponed | |
| 8 | Exercise catalog: global catalog, aliases, open library, set model by tracking type | In progress: phases 1-3, 6a and 6b merged, not deployed; 4a, 6c in progress; 4b, 4c, 5 pending (see [Next steps](#next-steps)) | [`new-implementations/exercise-catalog.md`](new-implementations/exercise-catalog.md); reconciled with Q1, Q3 and Q4 of the [refactor plan](new-implementations/refactor-plan.md) |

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
| 2026-12-23 | Exercise catalog goals agreed (global catalog, Calendar history kept through aliases, open library as standard, tracking-type set model, admin panel review, i18n-ready names). Decisions 1-22 taken (English canonical names, names as DB translations, per-user language, no rewrite of old events, free-exercise-db data, custom entries for unmatched owner exercises, request flow kept, pending-mapping list, translation files, per-unit validation, RESTRICT cascades, secondary muscles, exercise detail screen with body figure, library fully local and offline); principle: modular, simple, scalable. |
| 2026-12-23 | Set model redesign (decisions 23-26): `reps` is a count, not a unit; one `exercise_sets` row per set with `set_number`, `reps`, `weight_kg`, `duration_s`, `distance_m`; sets per muscle is the common volume metric, load/time/reps per exercise type, seconds never added to kg; legacy rows keep the old formula; cardio becomes its own category outside muscle balance. Supersedes per-unit validation (decision 11). |
| 2026-12-23 | v1.2.0 tagged for the three services together, although the contract rename is breaking: all consumers are in-house and released at once. |

## Log

| Date | PR | Change |
|---|---|---|
| 2026-12-13 | #72 | Pre-split cleanup: removed Render/Vercel/Supabase leftovers and dead `gymhub-mcp` database code, pinned `gymhub-mcp` dependencies, synced `develop` with `main`. |
| 2026-12-13 | #73 | Migration unit 1: `backend/app/health/` with the `HealthProvider` interface and the `LegacyFitbitProvider` adapter. |
| 2026-12-13 | split | Phase 4 done: monorepo (`develop` at `2bd652a`) split into `gymhub-org/gymhub-backend`, `gymhub-org/gymhub-frontend`, `gymhub-org/gymhub-ai`, private `gymhub-org/gymhub-tfg` and `gymhub-org/.github`. History kept, one adaptation commit per code repo. Done before finishing the Fitbit migration. |
| 2026-12-23 | backend #25-#30, ai #15-#19, frontend #16-#19 | Fitbit removal, neutral health contract, root-only catalog writes, media retry window (14 days), test audit phases 1 and 2. Released as v1.2.0. |
| 2026-12-23 | .github #10, #11 | Exercise catalog spec and set model redesign. |
| 2026-12-23 | backend #31, #33 | Catalog phase 1a (`app/catalog/` package, names, resolvers, migration) and 1b (catalog API, `/exercises/resolve`, user locale). Not deployed. |
| 2026-12-24 | backend #34-#38, ai #20-#21, frontend #20 | Catalog phase 1c-1h: MCP resolves names through the API; set model (one row per set, `tracking_type`, legacy backfill), validation per tracking type, analytics per unit without `SETS_PER_EXERCISE`, cardio as one service outside `abdomen`, `tracking_type` exposed in exercise responses; set form and card by tracking type; MCP tools on the set model. Not deployed. |
| 2026-12-24 | backend #39-#47, frontend #21-#23 | Catalog 2a (Calendar names through the catalog, any language), 2c (set notation `40x10, 45x10`, `3x20s`, cardio distance), standardize as `catalog.merge`, 2b owner mapping tool (rehearsed on a production copy: 2353 -> 2320 sets, the 33 removed are duplicated curl logs), Calendar rewrite tool, 3a (sync creates pending exercises only), 3c (`ON DELETE RESTRICT`, rehearsed on PostgreSQL 18), 6a (exercise detail endpoint); frontend GPS map only with a route, 6b `MuscleFigure`, 3b (Calendar optional, language selector, pending list). Not deployed. |

## Known issues

- Pre-existing test failures (inherited from the monorepo `develop`) (not caused by recent work):
  - `gymhub-backend`: `tests/test_weight.py::test_log_weight_upserts_same_date`
  - `gymhub-ai`: 7 tests in `gymhub-mcp/tests/test_read_tools_batch2.py` and `test_read_tools_rest.py`, which still
    expect old backend endpoints (for example `/workouts/fitbit-pending`).
- `ai-server` and `gymhub-mcp` pin `pydantic==2.11.10`, which has no Python 3.14 wheels: test them on
  Python 3.11, the version in `ai-server/Dockerfile` (`gymhub-ai`). The backend uses Python 3.14.
- The Vercel GitHub integration still runs preview checks on PRs; it should be disconnected.
