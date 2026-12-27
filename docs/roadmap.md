# Roadmap and current status

Single entry point for anyone (person or agent session) picking up GymHub work.
Read this first, then the detailed spec linked from each phase. Open work is listed in
[`TODO.md`](TODO.md), one issue per item. Update the **Status** column and the **Log** after each merged PR.

Last updated: 2026-12-27 (v1.4.0 released in the three services).

## Where we are

- Production runs **v1.4.0** in `gymhub-backend` (`6a2c5cd`), `gymhub-ai` (`b49942b`) and
  `gymhub-frontend` (`60bf38f`), deployed on 2026-12-27, with `HEALTH_PROVIDER=google`; see below.
  Earlier releases (2026-12-24): v1.3.2 added the language
  registry and Turkish; v1.3.3 the owner-driven Analytics redesign and two calendar fixes. v1.3.1 followed v1.3.0 the same day: it
  restored the exercise catalog after an incident (see the log) and brought performance work, the
  flatter restyle, localized API messages and the forearms, adductors and abductors muscle groups.
  The catalog had 722 exercises at the v1.4.0 release.
- Phase 8 (exercise catalog and set model) is **done and deployed**: global catalog with English
  canonical names and Spanish translations, aliases, the vendored free-exercise-db library (713
  entries, pinned to commit `a304abf2`), set model by tracking type, catalog search, exercise detail
  screen with the body figure, admin panel review (manual catalog CRUD removed; the old endpoints
  answer with a `Deprecation` header).
- The whole UI is in Spanish and English (per-user language; backend messages and exercise/muscle
  names come localized from the API; legal pages in both languages, English authoritative). Languages
  are a registry since backend #85 / frontend #72 (one folder or file per language), and a
  machine-translated Turkish is released in v1.3.2 (backend #86, frontend #73).
- Production data was normalized on 2026-12-24 after a verified `pg_dump`: the 2b owner mapping
  (60 renamed, 1 merge, 33 duplicated sets removed: 2353 -> 2320) and the library import (634
  created, 46 linked to existing exercises). Both were rehearsed first on a restored copy of that
  same dump with identical results, and a re-run changes nothing. **The Google Calendar events were
  not rewritten**: that waits for the owner's review.
- Two refactor passes are merged in the three repositories (audit and result in
  `docs/refactor-audit-2026-12-24.md` of each).
- **v1.4.0 (2026-12-27):**
  - Production `/health` of the backend and AI services reports 1.4.0. The app loads at 375 px and
    Google sign-in is requested with `openid email profile` and no CSP violation. **No real sign-in
    was done.**
  - The database applied Alembic revisions 0001-0011 at start, with the same user, exercise and set
    counts before and after. Calendar tokens are now encrypted. The unused Fitbit tokens were
    cleared; their columns stay until a later release.
  - Everyone signs in again once. The assistant and health sync wait for the user's consent.
  - Chat cards are on in production (`CHAT_CARDS_ENABLED`, since 15:45 UTC). No card has been seen
    yet with a real account.
  - Before the release: a green [end-to-end run](https://github.com/gymhub-org/.github/actions/runs/52130923396)
    with load tests (0 errors), and an upgrade from v1.3.3 rehearsed with synthetic data on
    PostgreSQL 17 and 18, not on a copy of production.
  - Not in the release: the models split
    ([backend#156](https://github.com/gymhub-org/gymhub-backend/pull/156)).
  - Pending for the owner: a real Google sign-in and Calendar check, a real phone, the neck exercise
    import, the rewrite of past Calendar events and the chat retention period.
- Each service has its own Dockerfile and CI. A version tag builds the image, scans it, publishes it to
  GHCR and deploys it. See [`ci-cd.md`](ci-cd.md).
- **Owner decision (2026-12-24): no backward compatibility.** The old data is normalized to the
  standard; the past Google Calendar events are rewritten to the standard notation only with extreme
  care (backup, dry run with verification, owner review, batched apply, restore). The legacy-compat
  code is removed afterwards.
- The monorepo `IvanSevill/GymHub` is frozen as history. Production runs on Dokploy; the public
  domain is `gymhub.ivansevill.com`.

## Next

Open work is in [`TODO.md`](TODO.md). In progress: the
[privacy and data protection plan](https://github.com/gymhub-org/.github/issues/21), which orders its own
tasks. Decisions that wait for the owner:

- Calendar rewrite review ([backend#113](https://github.com/gymhub-org/gymhub-backend/issues/113)).
- Empty workouts ([backend#115](https://github.com/gymhub-org/gymhub-backend/issues/115)).
- Neck muscle group and a duplicated exercise ([backend#116](https://github.com/gymhub-org/gymhub-backend/issues/116)).
- Turkish case folding is deliberately deferred ([backend#117](https://github.com/gymhub-org/gymhub-backend/issues/117)).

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
- This is the context for the TFG comparison of both deployment models (see [the report topics](https://github.com/gymhub-org/gymhub-tfg/issues/17), private).

## Phases, in order

| # | Phase | Status | Details |
|---|---|---|---|
| 1 | Pre-split cleanup of the monorepo | Done (PR #72) | Legacy hosting files, dead MCP database code, pinned dependencies |
| 2 | Fitbit Web API → Google Health API migration | Done (v1.1.0 on 2026-12-20; Fitbit removed in v1.2.0 on 2026-12-23) | [`new-implementations/migration-google-health-api.md`](new-implementations/migration-google-health-api.md) |
| 3 | Public launch on `gymhub.ivansevill.com` | Live on the domain; OAuth and old-hosting checks pending | [#24](https://github.com/gymhub-org/.github/issues/24) |
| 4 | Split the monorepo into the `gymhub-org` GitHub organization | Done (2026-12-13) | See [Repository split](#repository-split) |
| 5 | Dockerfile and CI/CD per repository | Done | [CI/CD and branching](#cicd-and-branching), [end-to-end and load tests](../e2e/README.md) |
| 6 | Docs and ADR (monorepo vs organization) | Done | [ADR 1](adr/0001-split-the-monorepo.md), [deployment](deployment/README.md) |
| 7 | Later: cross-repository end-to-end tests | Smoke test and load tests in place; no browser tests | [e2e](../e2e/README.md) |
| 8 | Exercise catalog: global catalog, aliases, open library, set model by tracking type | Done (v1.3.0 and v1.3.1 on 2026-12-24); Calendar rewrite pending owner review | [`new-implementations/exercise-catalog.md`](new-implementations/exercise-catalog.md); reconciled with Q1, Q3 and Q4 of the [refactor plan](new-implementations/refactor-plan.md) |
| 9 | Calendar refactor: must-fix bugs, domain extraction, redesign (14 PRs) | In progress: PRs 1-6, 9, 12 and 13 released in v1.4.0 | [`new-implementations/calendar-refactor.md`](new-implementations/calendar-refactor.md), [frontend#98](https://github.com/gymhub-org/gymhub-frontend/issues/98), [backend#110](https://github.com/gymhub-org/gymhub-backend/issues/110) |
| 10 | Chat generative UI: cards, charts, weekly plan with an add button | Released in v1.4.0 and on; not yet seen with a real account | [`new-implementations/chat-generative-ui.md`](new-implementations/chat-generative-ui.md), [frontend#99](https://github.com/gymhub-org/gymhub-frontend/issues/99), [backend#112](https://github.com/gymhub-org/gymhub-backend/issues/112), [ai#38](https://github.com/gymhub-org/gymhub-ai/issues/38) |

Phase 2 was planned to finish in the monorepo before the split; it was decided on 2026-12-13 to split
first and finish it per repository. Phase 3 shares the OAuth work with phase 2
(the new OAuth client is created with the final domain from the start).

## Repository split

- Organization: `gymhub-org` (created by the project owner on GitHub). Split done on 2026-12-13.
- Decision record: [`adr/0001-split-the-monorepo.md`](adr/0001-split-the-monorepo.md).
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
| 2026-12-13 | Some operational follow-ups, including the private thesis backup, are deferred. |
| 2026-12-23 | Exercise catalog goals agreed (global catalog, Calendar history kept through aliases, open library as standard, tracking-type set model, admin panel review, i18n-ready names). Decisions 1-22 taken (English canonical names, names as DB translations, per-user language, no rewrite of old events, free-exercise-db data, custom entries for unmatched owner exercises, request flow kept, pending-mapping list, translation files, per-unit validation, RESTRICT cascades, secondary muscles, exercise detail screen with body figure, library fully local and offline); principle: modular, simple, scalable. |
| 2026-12-23 | Set model redesign (decisions 23-26): `reps` is a count, not a unit; one `exercise_sets` row per set with `set_number`, `reps`, `weight_kg`, `duration_s`, `distance_m`; sets per muscle is the common volume metric, load/time/reps per exercise type, seconds never added to kg; legacy rows keep the old formula; cardio becomes its own category outside muscle balance. Supersedes per-unit validation (decision 11). |
| 2026-12-23 | v1.2.0 tagged for the three services together, although the contract rename is breaking: all consumers are in-house and released at once. |
| 2026-12-24 | No backward compatibility: old data is normalized to the standard. Refactor before deploy. v1.3.0 (minor: significant refactor) for the three services; production data normalized (2b + library), Calendar rewrite left for owner review. |
| 2026-12-24 | v1.3.1 decisions: the catalog cleanup only deletes **pending** exercises with no sets, and is a **dry run by default** (`POST /exercises/cleanup-unused?dry_run=true`; deleting needs `dry_run=false`), so library, legacy, custom and approved exercises are never removed for having no sets. The backend runs **2 uvicorn workers**, with the whole startup sequence under a PostgreSQL advisory lock so they never migrate at once (its key differs from the catalog migration lock). Forearms, adductors and abductors become GymHub muscle groups; the neck stays undecided. |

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
| 2026-12-24 | backend #48-#63, frontend #24-#37, ai #22 | Catalog 4a-4c (library import, Spanish translations, search), phase 5 (admin review, deprecations), 6c (exercise detail screen), create calendar in Settings, full i18n (all pages, legal pages, localized backend messages and names), MCP catalog tools and chat in the profile language. |
| 2026-12-24 | backend #55-#61, #64-#73; frontend #30-#36, #38-#47; ai #23-#29 | Refactor passes 1 and 2: use cases out of the routers (`calendar_import`, `health_sync`, `workouts`, `analytics`, `exercise_media`, `exercise_admin`), `HealthData`, one clock and settings module, narrowed excepts, typed responses; frontend hooks and split components, shared `ConfirmButton`/`CollapsibleSection`/`ErrorState`; AI split of `read_tools` and `chat.py`, settings per process. |
| 2026-12-24 | frontend #48-#59 | Pre-release UX/UI and i18n reviews: shared accessible `Modal` and one z-index scale, Health and analytics loading/error states, keyboard-reachable cards, chat delete confirmation, icon-button labels, one name-casing rule; remaining es strings, locale refetch, `Accept-Language` in chat, locale number/date formats, `<html lang>`. |
| 2026-12-24 | v1.3.0 | Released and deployed; production `pg_dump` verified by restore; 2b mapping and library import applied in production. |
| 2026-12-24 | v1.3.1 | **Incident:** at 10:44 UTC the admin Standardize page called `POST /exercises/cleanup-unused` on mount and deleted 637 catalog exercises without sets. Catalog restored to 723 exercises (708 library + 15 owner), Spanish steps 706/706, 0 orphan sets, idempotent re-runs. Backups taken after the delete and right before the deploy. Rehearsing a 2-worker start on a production copy caught a deadlock (the startup advisory lock used the same key as the catalog migration lock; fixed in backend #84). Released and deployed in the three repositories (backend `main` at `9eeacf1`). |
| 2026-12-24 | backend #74-#84 | Forearms, adductors and abductors muscle groups; six performance PRs (indexes, query shape, parallel media providers, SQL catalog search, health sync throttle, threadpool handlers with 2 uvicorn workers); cleanup deletes only pending exercises, dry run by default; Spanish steps loaded by the library import; localized API messages (i18n audit); startup lock key fix. |
| 2026-12-24 | frontend #60-#71 | Reformat confirmation, no cleanup on mount, localized names everywhere, react-query cache, lazy routes, Analytics per section, Calendar by month, smooth motion, release version in the sidebar, flatter restyle approved by the owner, i18n audit. |
| 2026-12-24 | ai #30 | Localized errors (profile language, no provider details). |
| 2026-12-24 | backend #85-#86, frontend #72-#73 | Dynamic language registry: backend `app/i18n/locales/<code>/` (`locale.json`, `messages.json`, optional `catalog.json`; public `GET /locales`), frontend `src/i18n/locales/<code>.ts` discovered with `import.meta.glob`; adding a language needs no code change. Turkish added as a test, machine translated; `İ`/`ı` case folding deferred by the owner. |
| 2026-12-24 | v1.3.2 | Released and deployed in `gymhub-backend` and `gymhub-frontend` (backend `main` at `1ace5ef`, frontend at `221d436`); production `GET /locales` lists `tr`. Turkish texts are machine translated and not reviewed. |
| 2026-12-24 | backend #87-#88, frontend #74-#76 | Planned workouts list only exercises the user has done (max 8 per muscle, description kept under 8000 chars); future and multi-workout days deletable from the day modal; anti-slop UI principles and per-screen audit (`docs/UI/` in the frontend); Analytics redesigned with the owner (one period, paired KPIs, searchable evolution picker, health cross) and `max-lifts?days=`. |
| 2026-12-24 | v1.3.3 | Released and deployed in `gymhub-backend` (`35c4a40`) and `gymhub-frontend` (`550fae0`); production `/health` reports 1.3.3. Planned workouts created before it keep their old 145 stored sets until re-created or rewritten. |
| 2026-12-16 | ops | Daily off-site database backups; restore tested on a throwaway database. |
| 2026-12-25 | backend #89-#96, frontend #77-#86, ai #31-#32 | Calendar refactor PRs 1-6, 9, 12 (except the debug route) and 13; sedentary minutes fetched again; chat cards stored and streamed, chart tool behind `CHAT_CARDS_ENABLED`; ruff rules and Prettier. Released in v1.4.0. |
| 2026-12-26 | frontend #87 | The app no longer says it is hosted on Render. Released in v1.4.0. |
| 2026-12-27 | backend #97, #119-#123, #127-#128, #132, #134-#155, #157; frontend #101-#106, #108-#110, #116, #118-#123, #125-#126, #131, #134-#136; ai #37, #40-#42, #44-#54 | Privacy and security work (versioned migrations, consents, account export and deletion, encrypted Calendar tokens, server-side sessions, logs without personal data, enforced CSP), separate Calendar connection, chat card tools and weekly plans, session notes, neck muscle group, Calendar and analytics fixes, account and analytics screens, MIT license. |
| 2026-12-27 | .github #27, #30-#34 | One issue per open item, MIT license, ADR 1, deployment docs, end-to-end and load tests, reusable SonarQube Cloud workflow. |
| 2026-12-27 | v1.4.0 | Released and deployed in the three repositories. |

## Known issues

- `ai-server` and `gymhub-mcp` pin `pydantic==2.11.10`, which has no Python 3.14 wheels: test them on
  Python 3.11, the version in `ai-server/Dockerfile` (`gymhub-ai`). The backend uses Python 3.14.
