# Refactor plan and backlog features (i18n, catalog decoupling, exercise library)

Planning document. It changes no code. Audit date: 2026-12-20, read at `origin/main` of each repository:
`gymhub-backend` `026905c`, `gymhub-frontend` `4e22e27`, `gymhub-ai` `9015035`.
Paths below are relative to the repository named in the section; `path:line` evidence was taken from those commits.
Overall project status lives in [`docs/roadmap.md`](../roadmap.md).

## 1. Summary and ground rules

Three goals, planned as one schedule so they do not collide:

1. **Refactor** toward clean/hexagonal and screaming architecture (backend, AI), feature slices plus container/presentational and atomic design (frontend), with the mandatory 4-state lifecycle in every data component.
2. **Backlog features** as their own phases: i18n ES/EN (phase 3), catalog decoupled from the owner's Google Calendar (phase 4), larger exercise library (phase 5).
3. **Fix the known defects** first, because they are small and some are security issues (phase 0).

### Freezes (hard scheduling constraints)

| Area | Why | Freed when | What this plan does |
|---|---|---|---|
| **Backend health**: `app/health/*`, `app/routers/fitbit_sync.py`, `app/routers/fitbit_health.py`, `app/fitbit_utils.py`, the Fitbit endpoints of `app/routers/auth_routes.py`, Fitbit columns of `app/models.py` | Google Health migration, units 2-5 and 8 in [`migration-google-health-api.md`](migration-google-health-api.md) | Units 3, 4 and 5 merged (see gates G2/G3) | Nothing in phases 0-2 touches them. Units that need them are gated. |
| **gymhub-ai MCP tools**: `gymhub-mcp/read_tools.py`, `write_tools.py`, `server.py`, `gymhub-mcp/backend_client.py` | gymhub-ai PRs #10 (read tools) and #11 (`request_exercise`) are **open** today, and health unit 6 later renames/rewrites the same files | #10 and #11 merged (G1), then health unit 6 merged | `ai-server/` is **not** frozen. MCP-tool units are gated. |

Gates used below:

- **G1** = gymhub-ai#10 and #11 merged.
- **G2** = health unit 3 (models and DB migration) merged. `app/models.py` and `app/main.py` are shared hotspots with that unit.
- **G3** = health units 4 and 5 merged (`auth_routes.py`, `fitbit_sync.py`, `fitbit_health.py` free).
- **G4** = health unit 6 (MCP tool rename) merged.
- **G5** = health unit 7 (frontend connect flow) merged. Frontend health files (`FitbitHealth.tsx`, `services/fitbit.ts`, `components/health/*`) wait for it.

### Rules for every unit

- One work unit = one PR = one repository, at most about 400 changed lines (additions plus deletions, generated files excluded). Pure file moves are listed as "move" and reviewed with `git diff -M`.
- Tests and docs ship in the same PR as the behavior. Behavior changes go test-first when a runnable test exists.
- Two units never edit the same file at the same time. The "Conflicts" column and section 7 say which units are serialized.
- Hotspot files, one owner at a time: `app/models.py`, `app/schemas.py`, `app/main.py`, `app/routers/workouts.py`, `app/routers/exercises.py`, `app/routers/auth_routes.py`, `ai-server/chat.py`, `src/pages/Settings.tsx`, `package.json`.
- Conventional commit titles, trunk on `main`, PR required with check `ci-ok`.
- Size estimates are rough. A unit that grows past about 400 lines is split, not stretched.

## 2. Findings

Severity: **H** correctness, security or data-loss; **M** real drift or defect; **L** hygiene. Full sweeps with more rows are kept in the session notes; this section keeps what drives the plan.

### 2.1 gymhub-backend

**Security and data scope (H)**

- `app/routers/exercises.py:102-116` `GET /muscles` has no auth dependency and writes: `_migrate_abdomen(db)` (`:109`, writes at `:88-99`), seeds muscles (`:112-114`), `db.commit()` (`:115`). *(Known issue.)* `GET /exercises/{id}/media` also writes and calls external APIs (`:407,415,420`).
- `app/auth.py:20` refresh tokens fall back to `SECRET_KEY` when `REFRESH_SECRET_KEY` is unset; `get_current_user` (`app/auth.py:126-131`) never checks the `type` claim, so a refresh token authenticates API calls.
- `app/routers/exercises.py:429-489` `POST /exercises/standardize` needs only a logged-in user, yet re-points other users' sets (`:462-466`) and pushes their workouts to the caller's calendar (`:477-487`).
- `app/routers/exercises.py:313-344` `reset-all` (root only) deletes the global `Exercise` and `Muscle` tables (`:333-334`); `ON DELETE CASCADE` then removes every user's sets. `cleanup-unused` (`:296-310`) and `reset-and-resync` (`:347-388`) let any user delete global catalog rows.
- `app/routers/workouts.py:562` debug route `GET /workouts/test-parse` is exposed. `app/routers/auth_routes.py:70` returns the raw Google error body.

**Correctness (known issues, verified)**

- `app/routers/workouts.py:226-227` `end_date` filters `Workout.end_time <= end_date`; `start_date` correctly uses `start_time` (`:225`). *(Known issue 1.)*
- `app/routers/analytics.py:478-496` `exercise-history/{id}` has no `days`/`limit`, unbounded query, `response_model=List[dict]`. *(Known issue 2.)*
- `app/routers/analytics.py:16` `SETS_PER_EXERCISE = 4`; `:192-205` `_grouped_volume` (mean x 4); `:390-398` `volume-trend`. It disagrees with `muscle-balance`, which sums raw values (`:436`). *(Known issue 4.)*
- `app/routers/` has no routines or records router. README and `CLAUDE.md:14` still promise routines. *(Known issue 5.)*

**Architecture drift (H)**

- No domain/ports/adapters. Layout is by technical type: `app/routers/`, one-module `app/services/`, flat `models.py` (262 lines) and `schemas.py` (432 lines). Only `app/health/` follows a ports-and-adapters shape (`HealthProvider`, DTOs, factory), and it is the model to copy.
- Routers hold business logic and DB access. `.query(` call counts: `exercises.py` 57, `workouts.py` 56, `fitbit_sync.py` 39, `exercise_requests.py` 23, `assistant.py` 17 (145 in `app/`).
- God files: `fitbit_sync.py` 1183 lines, `workouts.py` 1154, `fitbit_utils.py` 623. God functions: `fitbit_sync.py:310` `sync_fitbit_bulk` 447 lines, `workouts.py:632` `sync_all_from_calendar` 397, `fitbit_sync.py:770` 194, `workouts.py:368` `update_workout` 147.
- Blocking I/O inside `async def` routes (blocks the event loop): `workouts.py:632` (Calendar `execute()` loop), `workouts.py:419` (Fitbit HTTP), `auth_routes.py:60,74,194`.
- Layering inversion: `services/google_calendar.py:8` imports `calendar_utils` (description text); `exercises.py:480` imports `update_google_calendar_event` from the `workouts` router instead of the service.

**Duplication and inconsistency (M/H)**

- Cardio-set creation triplicated: `workouts.py:461-504`, `fitbit_sync.py:865-910`, `:1042-1087`.
- Muscle list defined three times: `exercises.py:81-84`, `calendar_utils.py:14-19`, `calendar_utils.py:7`. Activity-name literals scattered (`"walk"`, `"weights"`) across five files.
- Error messages mix Spanish (`auth.py:56,59,62`, `auth_routes.py:126,131,148`) and English (`auth.py:117,122,146`, `exercises.py:127,130,138`, `exercise_requests.py:21,27,29`).
- Broad `except Exception` (`workouts.py:503-504,550,986`, `services/google_calendar.py:35,131-133`); 11 raises without `from` (ruff B904).
- 30 `os.getenv` calls in `app/` against the "env only through `app/config.py`" rule (`auth.py:16,20,142`, `exercises.py:17,48`, `database.py:12`, `main.py:110,156`).
- Weak typing: `response_model=dict`/`List[dict]` at `exercises.py:268`, `analytics.py:478`, `workouts.py:136,562,1031`; `Dict[str, Any] = Body(...)` at `exercises.py:431`; about 75 route/helper functions without return annotations.
- Outdated: 34 `datetime.utcnow` sites (`models.py:186-262` defaults, `analytics.py`, `auth.py`); 145 legacy `.query(`; `database.py:3` deprecated `declarative_base`; startup `ALTER TABLE` at `main.py:27-69` instead of Alembic.
- **Pydantic v1 leftovers: none** (`schemas.py:23,44,68` use `ConfigDict(from_attributes=True)`; no `orm_mode`, `.dict(`, `@validator`).

**Tests**: no coverage tooling (`pytest.ini`, `requirements-dev.txt`); helpers never named in tests: `analytics.py:192,208,177,292`, `exercises.py:86`, `auth.py:42,51,139`; known failing test `tests/test_weight.py:26`. Calendar import is covered by `tests/test_workouts_calendar.py` (1452 lines).

**HEALTH-FREEZE findings (not scheduled before the gates)**: `app/health/factory.py:40` and `legacy_fitbit.py:148` read env directly; `legacy_fitbit.py:173` is a 51-line function; `dto.py:96` returns `dict`.

### 2.2 gymhub-frontend

- **Architecture (H)**: `src/` is layered by type (`components/ pages/ services/ context/ utils/ constants/`), not feature slices; pages are flat in `src/pages/` (12 files). There is no atomic structure: `src/components/ui/` has 4 files and no atoms/molecules/organisms.
- **Fetch mixed with render (H)**: 62 runtime service calls inside `src/components` and `src/pages`, worst `components/settings/ExerciseLibrary.tsx:72-232` (8 calls, 716 lines). Raw `fetch` in components bypasses the axios 401 refresh: `components/chat/ChatPanel.tsx:179`, `components/Layout.tsx:33`, `components/BackendWakeup.tsx:23`. Three independent health pollers (`Layout.tsx:16`, `ChatPanel.tsx:32`, `BackendWakeup.tsx:5`).
- **God files**: `ChatPanel.tsx` 828, `settings/ExerciseLibrary.tsx` 716, `calendar/CreateEventModal.tsx` 574, `settings/AdminPanel.tsx` 479, `health/WeightSection.tsx` 465, `pages/Settings.tsx` 436, `pages/CalendarSetup.tsx` 423, `pages/Calendar.tsx:147-288` (`handleSync`, 142 lines in a page).
- **Duplication (H/M)**: the muscle catalog is fetched independently in 7 places (`CreateEventModal.tsx:390`, `exercises/RequestExerciseCTA.tsx:22`, `settings/AdminPanel.tsx:203`, `settings/ExerciseLibrary.tsx:72`, `settings/ExerciseRequestSection.tsx:110`, `pages/Workouts.tsx:77`, `settings/ExerciseManager.tsx:31`) and the exercise list in 5. Calendar selection logic is duplicated in `App.tsx:51-56` and `pages/Settings.tsx:42-66`. `fmtMin` has conflicting units (`health/SleepLastEntry.tsx:19` minutes, `health/chartUtils.ts:21` milliseconds). Two `KpiCard`, two `SectionHeader`, two `MuscleDropdown`, hand-rolled `fixed inset-0` modals in 8 files.
- **Dead code (H, about 1,022 lines)**: `pages/Dashboard.tsx`, `components/analytics/FitbitSection.tsx`, `pages/Records.tsx`, `components/settings/ExerciseManager.tsx`, `components/health/ActivityTable.tsx`, `SleepTable.tsx`; 27 unused exports; `services/workout.ts:290` `resetExercisesAndResync`. Unused dependencies: `@google/generative-ai` (`package.json:25`, a browser AI SDK), `react-leaflet` (`:39`); `@tanstack/react-query` (`:29`) is installed and documented as the server-state layer (`docs/architecture.md:52`) but never imported.
- **Typing (H)**: `tsconfig.json` has no `"strict": true`; about 22 `any` (14 in catch clauses, e.g. `settings/ExerciseLibrary.tsx:146,180,214,238`); untyped casts of API responses `services/chat.ts:50,92`.
- **4-state lifecycle (H)**: `services/chat.ts:42-52` `getHistory` and `:84-94` `getMemories` return `[]` on error, so an error looks like "empty", which `CLAUDE.md` forbids; `deleteMemoryItem` (`chat.ts:98-104`) never checks `res.ok`; `pages/FitbitHealth.tsx:91-130` has no empty branch; `calendar/hooks/useCalendarWorkouts.ts`, `pages/Settings.tsx`, `pages/CalendarSetup.tsx` have no empty branch for lists; `useAnalyticsData.ts:63-72` treats partial failure as success; `exercises/hooks/useExerciseData.ts:33` reports errors only as a toast. 10 silent `.catch(() => {})` (`App.tsx:54`, `pages/Workouts.tsx:79`, `settings/AdminPanel.tsx:205,396`, ...). `components/ui/ChartStateWrapper.tsx`, specified by the docs, does not exist.
- **Convention violation (H)**: `components/ExerciseModal.tsx:139,146` render `media.image_url` without `safeImageUrl` (required by `CLAUDE.md`; used correctly in `Layout.tsx:75`).
- **Tests (H)**: 4 test files only. No tests for `services/api.ts` (401 refresh queue `:26-60`), `services/chat.ts` (SSE parser `:170-200`), `utils/url.ts`, `services/workout.ts:78,93` validators, `AuthContext`, 7 data hooks.
- **Outdated/drift (M)**: Tailwind v4 (`src/index.css:1`) with a v3-style `tailwind.config.js` and two PostCSS pipelines (`postcss.config.js` plus `vite.config.ts`); `docs/architecture.md:17` says the JWT is in `localStorage` (it is in memory, `services/tokenStore.ts:1`); `pages/CalendarSetup.tsx:184` still clears a `localStorage` token key; `pages/Settings.tsx:27` imports a constant from `App.tsx:28` (page depends on root).
- **Pydantic v1**: not applicable. **i18n readiness**: no i18n library or locale files. Heuristic counts: about 54 JSX text nodes, 44 translatable attributes, 59 `addToast` calls, about 200 source lines with Spanish text. Copy lives in the service layer (`services/chat.ts:153`, `services/syncDiagnostics.ts`); `date-fns` `es` locale is hardwired (`analytics/hooks/useAnalyticsData.ts:3`, `useWeightProgress.ts:3`); Spanish labels in constants (`constants/measurements.ts`, `components/calendar/types.ts` `WEEKDAYS`, `CreateEventModal.tsx:26` `SPLITS`); `pages/Settings.tsx:61` is the only English fallback.

### 2.3 gymhub-ai

- **No technical write confirmation (H)**. The only control is a prompt line, `ai-server/chat.py:195` ("confirm first only if there is ambiguity"), which lets the model skip it. Tool calls run immediately at `chat.py:324` (`session.call_tool`) inside the loop `chat.py:311-335`, with no check on the tool name. Write tools: `gymhub-mcp/server.py:182` create_workout, `:208` add_set_to_workout, `:234` sync_pending_cardio (uploads to Google Calendar), `:244` sync_fitbit_to_workout, `:254` save_memory, `:277` log_weight, `:291` delete_weight_log. `chat.py:197-198` also tells the model to call `save_memory` on its own.
- **Secret exposure (H)**: `ai-server/chat.py:236-237` passes `**dict(os.environ)` to the MCP subprocess, including `SECRET_KEY` (can mint JWTs for any user) and `GEMINI_API_KEY`. The MCP server needs `GYMHUB_USER_ID`, `GYMHUB_TOKEN`, `BACKEND_URL`, `AI_URL` only.
- **God function (H)**: `chat.py:227-383` `_generate`, about 157 lines, mixes streaming, Gemini calls, MCP lifecycle, tool dispatch, prompt building and persistence; no test covers it (tool loop `:311-335`, `MAX_TOOL_ITERATIONS` `:281`, fallback `:342-373`, error event `:381`).
- **Robustness (M)**: `chat.py:375-381` `except BaseException` does not re-raise `GeneratorExit` (`:378`); `chat.py:381` sends raw exception text to the client; `chat.py:323` logs tool arguments (health data) at INFO; the rate limit is check-then-act (`chat.py:461-474`); a new MCP subprocess per message (`chat.py:250-254`); full history sent every turn (`:100-105`).
- **MCP-FREEZE findings (gated by G1 and G4)**: `gymhub-mcp/write_tools.py:208-212` `delete_weight_log` deletes `entries[0]` without checking its date (`:211`); `write_tools.py:66,95,145` interpolate an LLM-supplied `workout_id` into the path unvalidated; `read_tools.py:514-535,616-633` ignore backend errors (an outage reads as "risk bajo"); `read_tools.py:21-27` sums reps/seconds as kg; `:95` assumes newest-first while `:515` assumes oldest-last; `:478-490` OLS on session index, not date; `read_tools.py` (688 lines) mixes HTTP with analytics; `server.py:25-372` 27 boilerplate wrappers, 56 Spanish docstrings against the English-docstring rule; tool args have no bounds (`server.py:26,36,...`). No test imports `server.py`.
- **Duplication (M)**: `ai-server/backend_client.py` and `gymhub-mcp/backend_client.py` are near-identical (`:46-57` vs `:41-50`); exercise lookup duplicated at `write_tools.py:10-19` and `read_tools.py:30-39`; `write_tools.py:167,183` call ai-server `/chat/memory` from inside the MCP process spawned by ai-server (call cycle).
- **Docs drift (M)**: `docs/architecture.md:44-71` lists four tools that do not exist (`get_goal_progress`, `set_goal`, `log_nutrition`, `log_mood_and_energy`); README/AGENTS/CLAUDE say "7 known failures" while `gymhub-mcp` ran 62 passed, 0 failed; port defaults disagree (8000 vs 8001 in docs, `chat.py:240`, `write_tools.py:160`).
- **Pydantic v1: none found.** `ai-server/chat.py:397` takes `data: dict` for `POST /chat/memory` (should be a model). Unused `class ChatMessage` at `chat.py:214-216`.
- **i18n**: the system prompt is Spanish (`chat.py:171-204`), `%A`/`%B` date format at `chat.py:167` depends on container locale; errors mix Spanish and English (`chat.py:459` vs `auth.py:32-46`).
- **Missing backend routes the AI would need**: routines (CRUD, start), record writes, exercise name search, set append, delete weight by date, confirmation store. Goals, nutrition and mood are documented but nonexistent; they are out of scope here.

## 3. How the Google Calendar sync works today

This is the dependency feature 2 removes. All paths are `gymhub-backend`.

**Identity of exercises**

- `Exercise.name` and `Muscle.name` are globally unique (`app/models.py:71,81`); muscle names are Spanish (e.g. "pecho"). There is no owner, slug, alias or translation. The "catalog" is whatever rows exist.
- A workout is linked to its calendar event by `Workout.google_event_id` (`app/models.py:58`, no unique index). The user's chosen calendar is `UserTokens.selected_calendar_id` (`app/models.py:35`); the incremental sync token is `UserTokens.google_calendar_sync_token` (`app/models.py:45`, one per user, not per calendar).
- Exercise linkage is **by lowercase name**: `sync_all_from_calendar` builds `muscle_map` and `exercise_map` keyed by `.lower()` (`app/routers/workouts.py:782-783`) and looks lines up with `exercise_map.get(ps["exercise_name"].lower())` (`:874`).

**Inbound (calendar to database)**

1. Login stores Google tokens on `UserTokens` (`app/routers/auth_routes.py:44-116`, `app/models.py:37-39`). Credentials are refreshed on every call inside `services/google_calendar.py:10-40`.
2. `GET /workouts/sync-all` (`workouts.py:632`, a 397-line `async def` doing blocking calls) reads events of `selected_calendar_id` (default `"primary"`, `:699`), incrementally with the sync token (`:703,712`; 410 resets it `:726`), full import over a 730-day window (`:744-745`).
3. An event is kept if its description contains `[GymHub]` or the title has " - " plus a muscle substring (`:803-809`). Cancelled events delete the matching workout (`:790-800`). Description lines are parsed by `calendar_utils.py:147` (`parse_calendar_description`, `_normalise_muscle` `:23`, aliases `:11`); sets are expanded per weight (`workouts.py:99`).
4. **Unknown exercises and muscles are created only for the root user** (`workouts.py:865-885`): `if current_user.is_root == 1` creates `models.Muscle(name=...)` and `models.Exercise(name=..., muscle_id=...)`; otherwise the line is skipped (`"not found, skipping (not root)"`). So the global catalog is literally the owner's calendar vocabulary, and every other user can only log what the owner once wrote in his calendar.
5. A full sync deletes local workouts whose events were not seen (`workouts.py:1002-1010`); the new sync token is stored at `:1013`.

**Outbound (database to calendar)**

- Create/update/delete push: `workouts.py:268` (create), `:510` (update), `:535-557` (delete, which proceeds locally even if the calendar call fails), reformat `:275,319`; Fitbit cardio push `workouts.py:1066-1138`; bulk Fitbit sync pushes at `fitbit_sync.py:515-518,535-566,664-671,1078-1085`; catalog admin flows push or clear calendar fields (`exercises.py:341-342,381,477-487`).
- The description text is generated by `calendar_utils.py:270` (names from `e.name`, PRs `:212`), so the exercise **name is also the serialization format**. Renaming an exercise (`exercises.py:192-210`) breaks the link for lines already written.
- The text format is an implicit contract shared by `calendar_utils.py:127-157,342-352` and `workouts.py:1111-1116`.

**Frontend side**: onboarding forces calendar selection (`src/App.tsx:49-61`; `onSelect` stores the id and runs `syncAllFromCalendar().catch(() => {})`, `:54`); three sync entry points (`App.tsx:54`, `pages/Settings.tsx:128`, `pages/Calendar.tsx:147-288`); exercises are created from calendar events via `components/calendar/CreateEventModal.tsx` and its `SPLITS` (`:26`).

**What breaks if the dependency is cut naively**

- Routes `/create-calendar`, `/calendars`, `/set-calendar`, `/sync-all`, `/sync-cardio-to-calendar`, `/reformat-all`, `/reformat-last/{n}` (`workouts.py:111,136,184,632,1066,275,319`); `/cardio-pending` changes meaning (`google_event_id IS NULL`, `:1042`).
- Bootstrap of exercises and muscles stops (no one can create catalog rows except through calendar sync or admin endpoints), so new users get an empty catalog.
- The owner's history is **not** at risk by itself: workouts and sets live in the database. What would be lost is the ability to resolve future calendar lines, and any rename or merge done without keeping the old names. That is why aliases come first (phase 4).
- Tests: `tests/test_google_calendar_service.py`, `tests/test_calendar_utils.py`, `tests/test_workouts_calendar.py`, calendar parts of `tests/test_fitbit_sync.py`.

## 4. Target architecture

**Backend** (screaming, hexagonal where there is real integration):

```
app/
  auth/ workouts/ catalog/ analytics/ weight/ assistant/ feedback/ health/   # one folder per feature
    router.py        # HTTP only: parse, call service, map errors
    service.py       # use cases
    repository.py    # SQLAlchemy 2.0 select(), no business rules
    schemas.py       # request/response models (typed, no dict)
    domain.py        # pure functions and rules (volume, matching, parsing)
  integrations/google_calendar/   # adapter behind CalendarPort (optional, off by default)
  shared/ (config, clock, errors, i18n)
```

`app/health/` already uses ports and adapters; keep it as the pattern. Extraction is strangler-style: URLs and response shapes do not change inside a refactor PR. New queries use SQLAlchemy 2.0 `select()`; old ones are converted when their feature is extracted, not in a global sweep.

**Frontend**: `src/features/<feature>/{api,hooks,components,pages}` for `exercises`, `calendar`, `analytics`, `health`, `settings`, `chat`, `workouts`, `auth`; `src/shared/{api,ui,hooks,i18n}`. In `shared/ui`: atoms (Button, Input, Spinner, Modal), molecules (KpiCard, SectionHeader, MuscleDropdown, `AsyncBoundary`), organisms stay in features. Containers (hooks + data) are separated from presentational components. Server state goes through TanStack Query (already installed, documented, unused), so each query returns `isPending / isError / data` and `AsyncBoundary` renders the four states (loading, success, empty, error) once.

**gymhub-ai**: `AgentLoop` service with ports `LlmPort`, `ToolPort`, `HistoryPort`, `PendingActionPort`; MCP adapter, Gemini adapter, FastAPI route thin. MCP side: pure `analytics.py` (inputs are lists), thin fetching adapter, shared `backend_client`.

## 5. Phased plan

Phases are ordered, but units inside a phase run in parallel unless the table says otherwise. IDs: **B** backend, **F** frontend, **A** gymhub-ai, **D** this repo. "Est." is changed lines.

### Phase 0 - Safety fixes and cheap wins (start now, nothing frozen)

| ID | Repo | Unit | Files | Est. | Risk | Test strategy | Depends on | Conflicts |
|---|---|---|---|---|---|---|---|---|
| B-01 | backend | `fix(workouts)`: `end_date` filters `start_time`; remove `/workouts/test-parse`; delete dead `TokenData`, `FitbitAuthRequest` | `app/routers/workouts.py` (226-227, 562), `app/schemas.py` (247, 255), tests | 60 | Low | Test first: workout starting before and ending after `end_date` is included/excluded correctly; test that `/test-parse` is 404 | - | none |
| B-02 | backend | `fix(auth)`: reject tokens with `type: "refresh"` in `get_current_user`; require `REFRESH_SECRET_KEY` distinct from `SECRET_KEY` outside tests; document it in `docs/environment.md` | `app/auth.py`, `app/config.py`, `docs/environment.md`, tests | 90 | Med | Test first: refresh token on `/auth/me` returns 401; access token still works; verify access tokens carry no `type` claim before merging | - | none |
| B-03 | backend | `fix(catalog)`: `GET /muscles` becomes a pure read; seeding and `_migrate_abdomen` move to a startup step; `GET /exercises/{id}/media` stops writing on GET (explicit refresh route) | `app/routers/exercises.py`, `app/main.py`, tests | 150 | Med | Test first: GET leaves DB unchanged (row counts); startup seeds once, idempotent; media route unchanged for clients | - | B-04, B-06 (exercises.py), B-05 not |
| B-04 | backend | `fix(catalog)`: scope destructive endpoints: `standardize`, `cleanup-unused`, `reset-and-resync` become root-only; `reset-all` keeps root-only but refuses when sets exist unless `?force=true`; `standardize` never touches other users' sets or calendars | `app/routers/exercises.py`, tests | 220 | Med | Test first: non-root gets 403; sets of other users unchanged; calendar push not called for other users | B-03 | B-03 |
| B-05 | backend | `feat(analytics)`: `exercise-history` gets `days` (default 365, max 3650) and `limit`, typed `response_model` | `app/routers/analytics.py`, `app/schemas.py`, tests | 130 | Low | Test first: limit and window respected; response model snapshot; MCP/frontend callers keep working with defaults | - | B-06 |
| B-06 | backend | `fix(analytics)`: `volume-trend` computed from real sets, not `SETS_PER_EXERCISE`; same definition as `muscle-balance`; one shared helper | `app/routers/analytics.py`, tests | 220 | Med | Test first with a hand-computed fixture (2 workouts, mixed `measurement`); define volume only over `kg` sets (open question Q1) | B-05 | B-05 |
| F-01 | frontend | `chore`: delete dead pages/components and unused exports; remove `@google/generative-ai`, `react-leaflet`; move `@types/leaflet` to dev deps | the six dead files, `src/services/workout.ts:290`, `package.json`, lockfile | -1100 (deletions) | Low | `tsc`, build, existing tests; confirm no route renders them (`App.tsx:74-125`) | - | package.json owners |
| F-02 | frontend | `fix(exercises)`: `safeImageUrl` in `ExerciseModal.tsx:139,146`; validate YouTube id (`:164-171`); tests for `utils/url.ts` | `src/components/ExerciseModal.tsx`, `src/utils/url.ts`, tests | 90 | Low | Test first for `safeImageUrl` (http, javascript:, data:, relative) | - | none |
| F-03 | frontend | `chore(ui)`: one Tailwind pipeline (drop v3 `tailwind.config.js` and the duplicate PostCSS plugin), pin `vitest` caret, fix stale docs claims (`docs/architecture.md:17,20,52`) | `tailwind.config.js`, `postcss.config.js`, `package.json`, docs | 60 | Low | Build and visual spot check of the two main pages | F-01 (package.json) | F-01 |
| F-04 | frontend | `test`: characterization tests for `services/api.ts` (401 refresh queue, redirect), `services/chat.ts` SSE parser and error mapping, `workout.ts` validators | `src/services/*.test.ts` only | 350 | Low | Tests only; they document current behavior (including the bug that errors collapse to `[]`, marked `todo`) | - | none |
| A-01 | ai | `fix(ai-server)`: MCP subprocess gets an explicit minimal env (no `SECRET_KEY`, no `GEMINI_API_KEY`); re-raise `GeneratorExit`; generic error to the client; log tool names, not arguments, at INFO; model for `POST /chat/memory`; drop unused `ChatMessage` | `ai-server/chat.py`, `ai-server/tests/*` | 180 | Med | Test first: env passed to the MCP params excludes secrets; disconnect does not yield after `GeneratorExit`; 422 on bad memory body. **Check the file lists of #10 and #11 first**; they should not touch `ai-server/chat.py` | - | A-02 (`chat.py`) |
| A-02 | ai | `test(ai-server)`: characterization tests for `_generate` with fake Gemini and fake MCP session (tool loop, iteration cap, no-tools fallback, error event) | `ai-server/tests/test_generate.py` | 320 | Low | Tests only | A-01 | A-01 |
| D-01 | .github | `docs`: link this plan from `docs/roadmap.md`, add its units to the phase table | `docs/roadmap.md` | 30 | Low | Link check | this PR merged | none |

Parallel set for the first wave: **B-01, B-02, B-03, B-05, F-01, F-02, F-04, A-01** touch disjoint files. Serialize B-03 then B-04, B-05 then B-06, F-01 then F-03, A-01 then A-02.

### Phase 1 - Foundations (frontend/backend structure that later phases build on)

| ID | Repo | Unit | Files | Est. | Risk | Test strategy | Depends on | Conflicts |
|---|---|---|---|---|---|---|---|---|
| F-10 | frontend | `refactor(api)`: chat service uses the shared client (or a shared `fetch` wrapper with the same 401 refresh); one `useServiceHealth` hook replaces the three pollers | `services/chat.ts`, `components/Layout.tsx`, `ChatPanel.tsx` (poll part), `BackendWakeup.tsx`, new `shared/hooks/useServiceHealth.ts` | 300 | Med | F-04 tests must stay green; new hook test with fake timers | F-04 | F-12, ChatPanel units |
| F-11 | frontend | `refactor(exercises)`: add `QueryClientProvider`; `useMuscles()` and `useExercises()` with caching; replace the 7 muscle and 5 exercise fetch sites in two PRs (F-11a provider + hooks + 4 sites, F-11b remaining sites) | `main.tsx`, `features/exercises/api/*`, the listed components | 2 x 300 | Med | Hook tests with mocked service; component tests for loading/error/empty | F-01 | god-component units on the same files |
| F-12 | frontend | `feat(ui)`: `AsyncBoundary` (the missing `ChartStateWrapper`); fix 4-state in `chat.ts` (errors typed, `deleteMemoryItem` checks `ok`), `useExerciseData`, Settings/CalendarSetup lists, `useAnalyticsData` partial failure | `shared/ui/AsyncBoundary.tsx`, `services/chat.ts`, hooks | 380 | Med | Test each of the four states per component; remove the 10 silent catches or turn them into surfaced errors | F-04, F-10 | F-10 |
| F-13 | frontend | `refactor(types)`: `noImplicitAny` on; `getApiError(unknown)` helper replaces `catch (err: any)`; type `services/workout.ts:189,210,262`, `exercise.ts:27`, `analytics.ts:84-85` | tsconfig, services, 14 catch sites | 380 | Med | `tsc --noEmit` in CI; helper unit test | F-04 | any unit editing those catch sites |
| F-14 | frontend | `refactor(types)`: full `"strict": true`; runtime validation (zod or hand validators) for chat responses (`chat.ts:50,92`) | tsconfig, services | 350 | Med | `tsc`, validators tested | F-13 | none |
| F-15 | frontend | `refactor(ui)`: `shared/ui` Modal, KpiCard, SectionHeader, MuscleDropdown; unify `fmtMin` (explicit unit in the name), `pctChange`, `fmtDate`, `daysFromNow`, `MEASUREMENT_LABELS` | `shared/ui/*`, `health/chartUtils.ts`, 8 modal files | 400 | Med | Tests for helpers (units!), snapshot or RTL for Modal focus and Escape | F-11 | modal-owning units |
| B-10 | backend | `chore(test)`: add `pytest-cov`, coverage floor in CI, unit tests for pure helpers named in section 2.1 (`_grouped_volume`, `_compute_volume`, `_iso_weeks_in_range`, `get_current_root_user`, `config._env_*`) | `requirements-dev.txt`, `pytest.ini`, `tests/` | 250 | Low | Tests only | B-06 | none |
| B-11 | backend | `refactor(config)`: all `os.getenv` outside health go through `Settings` (`auth.py`, `database.py`, `main.py`, `exercises.py`, `services/google_calendar.py`); single `load_dotenv` | those files, `app/config.py` | 220 | Low | Config test: defaults and required values; app boots with `.env.example` | B-02, B-03 | B-04 on `exercises.py`; `auth_routes.py` part waits for G3 |
| B-12 | backend | `refactor(errors)`: domain exceptions plus one handler; replace broad `except Exception` and add `raise ... from`; no raw upstream bodies to clients | `app/shared/errors.py`, `main.py`, `auth_routes.py` google part (after G3), `workouts.py` (non-sync parts) | 350 | Med | Test per mapped exception; response shape unchanged (`detail`) | B-01 | B-i18n-1 (same handler) |

### Phase 2 - Architecture refactor (feature slices)

Backend extraction is **before** the catalog feature so the catalog work lands in clean code. Frontend feature moves are **before** the i18n string extraction of the same feature.

| ID | Repo | Unit | Files | Est. | Risk | Test strategy | Depends on | Conflicts |
|---|---|---|---|---|---|---|---|---|
| B-20 | backend | `refactor(catalog)`: move `routers/exercises.py` into `app/catalog/{router,service,repository,schemas}`; queries in `select()` style; URLs and responses unchanged | `app/routers/exercises.py` to `app/catalog/*`, `main.py` include | 400 (move) | Med | Existing exercise tests untouched and green; add route-level contract test (OpenAPI diff of `/exercises*` and `/muscles` equals before) | B-04, B-11 | **hotspot**: nothing else edits `exercises.py` meanwhile |
| B-21 | backend | `refactor(analytics)`: `app/analytics/{router,service,domain,schemas}`, pure computation in `domain.py`, typed responses instead of `dict` | `app/routers/analytics.py` | 400 | Low | OpenAPI diff, tests of `domain.py` helpers | B-06, B-10 | none |
| B-22 | backend | `refactor(weight,feedback,assistant)`: slice the three small routers; assistant rate limit made atomic (reserve then insert in one transaction) | `app/routers/{weight,feedback,assistant}.py` | 350 | Med | Concurrency test for the limit (two parallel requests at limit-1) | B-12 | none |
| B-23 | backend | `refactor(workouts)`: CRUD part of `workouts.py` into `app/workouts/*` with repository and filters; keep `update_workout` Fitbit block (`:419,461-504`) and calendar parts untouched | `app/routers/workouts.py` (CRUD region) | 400 | Med | Existing tests plus filter tests (the B-01 regression test stays) | B-20 (same hotspot), G3 for the Fitbit block | **hotspot** `workouts.py` |
| B-24 | backend | `refactor(calendar)` part 1: decompose `sync_all_from_calendar` (397 lines) into `fetch_events`, `parse_event`, `match_entities`, `persist`, `prune`; route becomes a plain `def` (threadpool) so it stops blocking the loop; behavior identical | new `app/integrations/google_calendar/importer.py`, `workouts.py` | 400 | High | Characterize with `tests/test_workouts_calendar.py` first (must pass unchanged); add golden test with fake Calendar client for incremental, full, 410, cancelled, prune | B-23 | **hotspot** `workouts.py`; C-3 depends on it |
| B-25 | backend | `refactor(calendar)` part 2: `CalendarPort` with `GoogleCalendarAdapter` and `NullCalendar`; outbound push in `workouts.py:268,510,535-557` goes through the port; `services/google_calendar.py` credential getter stops committing | `app/integrations/google_calendar/*`, `workouts.py` | 380 | High | Fake port in tests; assert no calls with `NullCalendar` | B-24 | `fitbit_sync.py` pushes stay on the old path until G3 |
| B-26 | backend | `refactor(time)`: `app/shared/clock.utc_now_naive()` replaces `datetime.utcnow` (same stored values, no timezone migration); non-health modules first | `models.py` defaults (after G2), `analytics`, `assistant`, `auth.py` | 300 | Med | Time-frozen tests; DB values unchanged | G2 | `models.py` hotspot |
| B-27 | backend | `refactor(sync)`: one `ensure_cardio_set` helper replaces the three copies; decompose `sync_fitbit_bulk` (447 lines) and `sync_fitbit_create_missing` | `fitbit_sync.py`, `workouts.py` | 2 x 400 | High | Existing Fitbit tests green first | **G3** | health area |
| B-28 | backend | `refactor(health)`: leftover HEALTH-FREEZE items: env through `Settings`, `dto.values() -> dict` typed, `exchange_code` split | `app/health/*` | 200 | Low | Existing health tests | **G3** and unit 8 | health area |
| B-29 | backend | `chore(db)`: Alembic baseline replacing the `ALTER TABLE` blocks at `main.py:27-69`; `create_all` removed from import time | `alembic/`, `main.py`, `database.py` | 350 | High | Run migration from an empty DB and from a snapshot of production; schema diff must be empty | **G2** | `models.py`, `main.py` hotspots; blocks C-1 (see section 6) |
| F-20 | frontend | `refactor(structure)`: create `src/features/` and `src/shared/`; move **exercises** and **auth** slices (`git mv` plus import fixes, no logic change) | file moves | 400 (move) | Low | `tsc`, build, tests | F-11, F-15 | all frontend units on moved files |
| F-21 | frontend | same for **calendar** (components, hooks, `pages/Calendar.tsx`, `CalendarSetup.tsx`); move `CALENDAR_CACHE_KEY` out of `App.tsx` | moves | 400 | Low | as above | F-20 | F-30 |
| F-22 | frontend | same for **analytics**, **workouts** | moves | 350 | Low | as above | F-20 | none |
| F-23 | frontend | same for **settings** and **chat** | moves | 400 | Low | as above | F-20, F-10 | none |
| F-24 | frontend | same for **health** | moves | 300 | Low | as above | **G5** | health files |
| F-25 | frontend | `refactor(chat)`: `ChatPanel.tsx` (828) split into `useChat` (history, usage, SSE), `MemoryPanel`, `MessageList`, `ChatInput`; pure presentational parts | `features/chat/*` | 400 | Med | Tests for `useChat` with a fake SSE stream; RTL for each part | F-23, F-12 | none |
| F-26 | frontend | `refactor(exercises)`: `ExerciseLibrary.tsx` (716) into container hook + `ExerciseTable`, `ExerciseForm`, `DeleteConfirm`; `AdminPanel.tsx` (479) likewise (two PRs) | `features/exercises/*` | 2 x 400 | Med | RTL for list/edit/delete with mocked hooks | F-20, F-11 | F-31 |
| F-27 | frontend | `refactor(calendar)`: `useCalendarSync` hook consolidates the three sync entry points (`App.tsx:54`, `Settings.tsx:128`, `Calendar.tsx:147-288`) with one error policy and no `console.log`; `CreateEventModal.tsx` (574) split into form hook, pickers, panels (two PRs) | `features/calendar/*` | 3 x 380 | High | Extend `Calendar.test.tsx` (315 lines) first; sync outcomes surfaced instead of swallowed | F-21 | F-31 |
| F-28 | frontend | `refactor(settings,health)`: `Settings.tsx` (436) into sections with their own hooks; `WeightSection.tsx` (465) container/presentational split | `features/settings/*`, `features/health/*` (after G5) | 2 x 380 | Med | RTL per section | F-23 / G5 | `Settings.tsx` hotspot |

### Phase 3 - i18n ES/EN (planned with the refactor)

**Design.**

- **Locale resolution** (backend): `users.locale` (`es` or `en`) if set, else `Accept-Language`, else `en`. Frontend: user setting first, then `navigator.language`, stored through the backend so the AI server sees it too.
- **Error messages**: keep `detail` a string (clients read `err.response.data.detail`, `pages/Settings.tsx:60-61`), localized from a message catalogue, and **add a stable `code`** (for example `auth.invalid_token`) through the global exception handler. The frontend translates by `code` in its own catalogue and falls back to `detail`. Both catalogues have a parity test (same keys in `es` and `en`). Tool and log messages stay English.
- **Catalog names**: muscle and exercise get a stable `slug` (identity) and translation tables (phase 4). Today Spanish names are used as identity (`calendar_utils.py:7,14-19`, `exercises.py:81-84`); after this, Spanish names become `es` translations and importer aliases. API returns `name` localized plus `slug`.
- **Frontend**: `i18next` + `react-i18next`, one namespace per feature (`locales/{es,en}/<feature>.json`), typed keys, `Intl`/`date-fns` locale chosen from the active language (removes the hardwired `es` in `useAnalyticsData.ts:3`, `useWeightProgress.ts:3`); copy moves out of the service layer (`chat.ts:153`, `syncDiagnostics.ts`) into UI-layer keys.
- **AI**: system prompt becomes English plus "answer in the user's language" (`chat.py:192` already says it) with the user's locale passed in; fixed `%A/%B` date formatting replaced by a locale-safe formatter; MCP tool docstrings English (already a repo rule).
- **Collision rule**: extract strings from a feature **only after** that feature was moved (F-2x) and its god component split. Never extract and decompose the same file in one PR.

| ID | Repo | Unit | Files | Est. | Risk | Test strategy | Depends on | Conflicts |
|---|---|---|---|---|---|---|---|---|
| B-30 | backend | `feat(i18n)`: `app/shared/i18n` (catalogue `en`/`es`, `t(code, locale, **params)`, locale dependency), error `code` in the global handler, convert `auth.py` messages | new module, `main.py`, `auth.py`, `messages/*.json` | 330 | Med | Parity test; handler test for `detail` + `code`; `Accept-Language` cases | B-02, B-12 | B-12 |
| B-31 | backend | `feat(i18n)`: `users.locale` column + `PATCH /auth/me`; `/auth/me` returns it | `models.py`, `schemas.py`, `auth` router, migration | 150 | Low | Migration test, API test | **G2**, B-29 (or the legacy mechanism) | `models.py` hotspot |
| B-32 | backend | `feat(i18n)`: convert remaining messages feature by feature (catalog, workouts, exercise requests, weight), one PR per two features | routers/services | 2 x 300 | Low | Parity test grows; existing assertions on messages updated | B-30, B-20..B-23 | feature slices |
| F-30 | frontend | `feat(i18n)`: i18next provider, `LanguageSwitcher`, catalogues scaffold, date-locale mapping, parity test script in CI | `shared/i18n/*`, `main.tsx`, small Settings entry | 300 | Low | Parity test; switch changes `document.lang` | F-20 | `Settings.tsx` hotspot (tiny edit) |
| F-31 | frontend | `feat(i18n)`: extract strings per feature, **one PR per slice** after its decomposition: exercises, calendar, analytics, workouts, settings, chat, health (health after G5), shared (toasts, loading texts, `App.tsx:38`) | `features/*` | 7 x about 350 | Med | RTL checks both languages render; no Spanish literals left (lint rule or grep test) | F-30, matching F-2x | decomposition units on the same files |
| F-32 | frontend | `feat(i18n)`: send `Accept-Language`, map error `code` to messages, handle localized catalog names (`name` + `slug`) | `shared/api/*` | 200 | Low | Interceptor tests | B-30, F-30 | none |
| A-30 | ai | `feat(i18n)`: English system prompt with response-language instruction from the user locale; locale-safe date; fixed English codes for tool errors; Spanish strings in `chat.py:171-204,355-357,373,406-473` and `auth.py` converted | `ai-server/chat.py`, `auth.py` | 250 | Low | Prompt snapshot test per locale | A-14, B-31 | `chat.py` hotspot |
| A-31 | ai | MCP docstrings and tool errors to English, response text left to the model (**MCP-FREEZE**) | `gymhub-mcp/server.py`, `read_tools.py`, `write_tools.py` | 380 | Low | Tests assert English error strings | **G1, G4**, A-12 | MCP tools |

### Phase 4 - Decouple the catalog from the owner's Google Calendar

**Target.** A **global catalog** (the same rows for everyone, localized names, aliases) that any user can use. Calendar becomes an optional import/export integration. Nothing in the owner's history is rewritten blindly.

**Data model** (backend, one Alembic migration after B-29):

- `muscle.slug` and `exercise.slug` (stable identity, unique); `exercise.owner_id` nullable (`NULL` = global, set = private custom exercise); `exercise.source` (`seed`, `user`, `import`, `wger`, ...) and `exercise.status` (`active`, `merged`, `needs_review`).
- `exercise_alias(id, exercise_id, alias, alias_normalized, locale NULL, source, UNIQUE(alias_normalized))`. `alias_normalized` = case-folded, accent-stripped, punctuation and whitespace collapsed.
- `exercise_translation(exercise_id, locale, name, description)` and `muscle_translation(muscle_id, locale, name)`.
- `exercise_merge_log(old_exercise_id, new_exercise_id, merged_at, sets_moved)` so every merge is auditable and reversible.
- `Exercise.name` keeps its unique constraint during the transition (it is the `es` display name until readers switch to translations); it is dropped only after the cut.

**Hard ordering (the user's rule)**: **(1) catalog + aliases, (2) import/mapping, (3) only then cut the calendar dependency.** Each step is shippable and reversible on its own.

| ID | Repo | Unit | Files | Est. | Risk | Test strategy | Depends on | Conflicts |
|---|---|---|---|---|---|---|---|---|
| C-1 | backend | **Step 1a, schema**: add slugs, `owner_id`, `source`, `status`, `exercise_alias`, translation tables, merge log; backfill: `slug` from name, `es` translation = current name, one alias per existing exercise (its current name) | migration, `models.py`, `catalog/*` | 380 | Med | Migration test on an empty DB and on a prod snapshot; backfill idempotent; row counts before = after | **G2**, B-29, B-20 | `models.py` hotspot |
| C-2 | backend | **Step 1b, resolver**: pure `ExerciseResolver.resolve(name, locale)`: normalized alias match, then exact normalized name, **never fuzzy auto-match**; returns `matched / ambiguous / unknown`; unit tests with accents, plurals, case, punctuation ("Press banca" vs "press  Banca.") | `catalog/domain.py` | 250 | Low | Table-driven tests; property test: `resolve(alias)` is stable | C-1 | none |
| C-3 | backend | **Step 1c, catalog seed**: global catalog file with `es`/`en` names, aliases, equipment, muscle slugs; first content is the owner's current exercises (so nothing existing becomes orphaned) plus translations; idempotent seed command | `catalog/data/*.json`, `scripts/seed_catalog.py` | 400 (data) | Low | Seed twice = same state; every seeded exercise has `es` and `en` | C-1 | none |
| C-4 | backend | **Step 1d, read API**: `GET /exercises` and `/muscles` return localized `name` + `slug` (+ optional `?q=` alias-aware search, pagination, see L-0); old fields kept for clients | `catalog/*` | 300 | Med | Contract test: old fields unchanged; localized field per locale | C-2, C-3, B-31 | frontend units reading these |
| C-5 | backend | **Step 2a, import uses the resolver**: calendar import resolves lines through aliases; **unknown lines no longer create global rows for root** (`workouts.py:865-885`). They create a **private** exercise (`owner_id = user`, `status = needs_review`), so the owner's *and everyone's* workouts keep their sets and nothing is dropped | `integrations/google_calendar/importer.py` | 350 | High | Golden test from B-24 extended: known alias, unknown name, ambiguous name, non-root user; no set lost | C-2, **B-24** | `workouts.py` hotspot; calendar frontend |
| C-6 | backend | **Step 2b, owner history mapping tool**: `scripts/map_owner_exercises.py` (dry-run default) lists every distinct owner exercise with proposed catalog target and confidence; `--apply` re-points `ExerciseSet.exercise_id`, adds the old name as alias, writes `exercise_merge_log`, marks the old row `merged` (not deleted); `--revert` reverses from the log | `scripts/`, `catalog/service.py` | 400 | High | Run on a prod snapshot first. Invariants asserted before and after: sets per user, sets per (user, month, muscle), total of `value` per measurement; unmapped count must be 0 for the owner before step 3 | C-3, C-5 | none |
| C-7 | backend | **Step 2c, review endpoints**: list `needs_review` exercises for a user, `POST /exercises/{id}/map` (merge into a catalog exercise, adds alias, logs), admin approve-as-new | `catalog/router.py` | 300 | Med | Authorization tests (a user maps only own private exercises; root approves global) | C-6 | F-33 |
| F-33 | frontend | exercise picker and `CreateEventModal` read the localized catalog (`name`, `slug`, alias search); "unmapped exercises" review screen | `features/exercises/*`, `features/calendar/*` | 400 | Med | RTL: search by alias, review/merge flow | C-4, C-7, F-31 (exercises, calendar) | F-26, F-27 |
| C-8 | backend | **Step 3a, cut (backend)**: calendar sync is optional (`CalendarPort` = `NullCalendar` unless connected); remove root-only bootstrap; remove `reset-and-resync` and `reformat-*`; **prune guard**: a full import never deletes workouts that have sets and no event id; `has_calendar` kept for client compatibility | `workouts.py`, `exercises.py`, `integrations/*`, `fitbit_sync.py` pushes via port (after G3) | 400 | High | Gate: C-6 reports zero unmapped owner exercises and invariants hold in production; tests with `NullCalendar` for every former push site | C-5, C-6, B-25, **G3** | health area until G3 |
| F-34 | frontend | **Step 3b, cut (frontend)**: onboarding no longer requires a calendar (`App.tsx:49-61`); calendar connect becomes an optional Settings section; exercises never depend on calendar events | `App.tsx`, `features/calendar/*`, `features/settings/*` | 300 | Med | RTL: new user without calendar reaches the app, can log a workout | C-8, F-27 | `Settings.tsx` hotspot |
| C-9 | backend | **Step 3c, cleanup**: drop `Exercise.name` uniqueness in favor of slug, remove dead calendar routes and tests, drop plaintext token columns no longer needed (`models.py:37-39`) behind a migration | migration, `models.py`, tests | 300 | High | Run only after one release with no calendar traffic (check logs) | F-34, C-8 | `models.py` hotspot |

**Safety checklist before C-8 ships** (written into the PR): fresh backup; C-6 `--apply` already run in production with the invariants printed; a week with `needs_review` empty or understood; rollback = `--revert` plus redeploy of the previous version; calendar calls still available behind the port, off by default.

### Phase 5 - Larger exercise library (wger / free-exercise-db)

**Candidates compared** (research on 2026-12-20; items marked *unverified* could not be confirmed, notably because `wger.de` blocked automated fetching):

| Source | Licence | Size | Muscles / fields | Images | ES / EN names | Verdict |
|---|---|---|---|---|---|---|
| **wger** (`wger-project/wger`, REST `https://wger.de/api/v2/`) | App code AGPL-3.0-or-later. Exercise data is Creative Commons **per entry** (initial data CC BY-SA 3.0 per its docs); author, licence and link must be kept per exercise | 845+ across languages per a third-party scraper (*unverified*); Spanish count *unverified* | Separate `/muscle/` endpoint, primary and secondary muscle ids, equipment; schema details *unverified* | Some from Wikipedia with per-folder `SOURCES`; per-image licence *unverified* | Community translations (Weblate); ES and EN exist, uneven coverage | **Primary** candidate: only option with real ES translations. Share-alike applies to the data, not to GymHub code. |
| **free-exercise-db** (`yuhonas/free-exercise-db`) | Data **Unlicense** (public domain). **Images not covered**; issue #13 reports some come from ExRx.net, still open | 800+ | `primaryMuscles[]`, `secondaryMuscles[]`, `equipment`, `level`, `force`, `mechanic`, `category`, `instructions[]` | Files in repo, licence unresolved: **do not ship** | English only; no Spanish found | **Secondary**: text, muscles and equipment cross-check, own media only |
| exercemus/exercises | Code MIT; per-item licence, derived from wger and wrkout | not stated | wger-style fields with `aliases`, `license_author` | URLs, per-item licence | not stated | Cross-check only |
| wrkout/exercises.json | Unlicense | not stated (*unverified*) | *unverified* | *unverified* | not stated | Cross-check only |
| ExerciseDB (official API) | **Proprietary**, paid, revocable, storage prohibited | 11,000+ | - | commercial | - | **Excluded** |
| MuscleWiki, ExRx.net | Closed / reuse restricted | - | - | - | - | **Excluded** |

**Recommendation.** Use wger as the primary source for names (ES/EN), muscles, equipment and descriptions, storing per-exercise `license`, `license_author`, `source_url`; show attribution in the UI. Use free-exercise-db as a second opinion (equipment, level, instructions) without its images. Before importing: (a) confirm the Spanish count and per-image licences from the wger API directly (`/api/v2/language/`, `/api/v2/exercise/?language=<id>`), (b) get the owner's decision on share-alike (Q3), (c) decide media policy (Q4).

**Muscle taxonomy mapping.** Keep two levels, fine muscle and group. A reviewed `muscle_map.json` maps wger muscle ids and free-exercise-db strings to GymHub `muscle.slug`; unknown values are logged as a gap, never dropped; an exercise with no primary muscle is flagged incomplete.

**Matching and dedup strategy** (never auto-merge on fuzzy evidence):

1. Normalize names (casefold, strip accents, collapse punctuation and whitespace, drop common gym stopwords such as "with", "con").
2. **Auto-link** only on: exact `alias_normalized` match, or exact normalized name in any locale **and** same primary muscle slug. Record the alias and the external id (`source`, `source_id`), so re-imports are idempotent.
3. **Propose** (review queue, no write to the catalog): token-set similarity at or above 0.90 plus same primary muscle, or same equipment and 0.85; show both entries side by side with the score and the reason.
4. **Create new** global exercise only for candidates with no match above 0.60, with `status = needs_review` until a human approves a batch.
5. Cross-source dedup: wger and free-exercise-db candidates matching each other (same rules) are merged into one candidate before comparing with the catalog.
6. Metrics per run: auto-linked, proposed, new, rejected, incomplete (no muscle), missing ES, missing EN. A run that links less than about 60% of the owner's existing exercises is a signal the normalization or the taxonomy map is wrong.

| ID | Repo | Unit | Files | Est. | Risk | Test strategy | Depends on | Conflicts |
|---|---|---|---|---|---|---|---|---|
| L-0 | backend | `feat(catalog)`: pagination, `?q=`, `?muscle=`, `?equipment=` on `GET /exercises` (today it returns everything) | `catalog/*` | 250 | Low | Contract and pagination tests | C-4 | F-35 |
| L-1 | backend | `feat(catalog)`: provenance columns (`source`, `source_id`, `license`, `license_author`, `source_url`) and `equipment` table; migration | migration, `models.py`, `catalog/*` | 250 | Med | Migration test, round trip | C-1, B-29 | `models.py` hotspot |
| L-2 | backend | `feat(import)`: wger importer producing a **staging** table `catalog_candidate` (raw payload hash, normalized fields, muscle mapping), rate-limited and resumable, no writes to the live catalog | `scripts/import_wger.py`, `catalog/staging.py` | 400 | Med | Recorded API fixtures (VCR style); idempotent re-run | L-1 | none |
| L-3 | backend | `feat(import)`: free-exercise-db loader into the same staging table (text only) and `muscle_map.json` | `scripts/import_fedb.py`, data | 300 | Low | Loader tests with a 20-row sample | L-2 | L-2 |
| L-4 | backend | `feat(import)`: matcher (rules 1-6 above) plus report command; pure functions in `catalog/domain.py` | `catalog/matching.py` | 400 | Med | Table-driven with the owner's real exercise list as the golden set (expected links reviewed by hand) | L-2, C-2 | none |
| L-5 | backend | `feat(catalog)`: review queue endpoints (list proposals, approve link, approve new, reject) and apply step that writes aliases, translations, provenance | `catalog/router.py`, service | 380 | Med | Authorization (root only), idempotent apply | L-4, C-7 | C-7 |
| F-35 | frontend | exercise library browse and search (paged, filters muscle/equipment, ES/EN, attribution line per exercise) | `features/exercises/*` | 400 | Low | RTL: pagination, filter, attribution shown | L-0, F-26, F-31 | F-33 |
| F-36 | frontend | admin review UI for candidates (side by side, approve/reject) | `features/exercises/admin/*` | 400 | Med | RTL flows | L-5 | none |
| L-6 | backend | media policy: store image URL plus licence and attribution, serve from source with attribution (or mirror only if licence allows); nothing from free-exercise-db images | `catalog/*` | 200 | Med | Test that candidates without a clear image licence import with `image_url = NULL` | L-1, Q4 | none |

### Phase 6 - Backend gaps and AI safety

| ID | Repo | Unit | Files | Est. | Risk | Test strategy | Depends on | Conflicts |
|---|---|---|---|---|---|---|---|---|
| B-40 | backend | `feat(routines)`: `app/routines/*` CRUD plus `POST /routines/{id}/start` (creates a workout); needs Q2 (data model) | new slice, migration | 400 | Med | CRUD and start tests, ownership tests | Q2, B-29, B-23 | `models.py` hotspot |
| B-41 | backend | `feat(records)`: `GET /records` derived from sets (replaces ad hoc max-lifts for AI) and `POST /records` for manual PR entries | new slice | 300 | Med | Fixture with known PRs | B-21, Q2 | `models.py` |
| B-42 | backend | `feat(assistant)`: `pending_actions` (id, user, tool, args JSON, status, `expires_at`) with create/get/confirm/cancel endpoints; expiry job | `assistant` slice, migration | 350 | Med | Ownership, expiry, double-confirm idempotency | B-22, B-29 | `models.py` |
| A-10 | ai | `docs`: remove the four phantom tools, fix "7 known failures", reconcile ports (8000 vs 8001) | `README.md`, `AGENTS.md`, `CLAUDE.md`, `docs/*` | 120 | Low | Link and number check against a real test run | **G1** | docs of #10/#11 |
| A-11 | ai | `fix(mcp)`: `delete_weight_log` verifies the date (or backend deletes by date); UUID validation of `workout_id`; bounds on numeric tool args; overtraining/recovery propagate backend errors | `gymhub-mcp/write_tools.py`, `read_tools.py`, `server.py` | 380 | Med | Test first for each defect; add the missing tests for `sync_pending_cardio`, `get_memories` | **G1, G4** | MCP tools |
| A-12 | ai | `fix(mcp)`: analytics correctness: one ordering contract, unit-aware volume (`measurement`), OLS on dates, shared exercise lookup | `gymhub-mcp/read_tools.py` | 400 | High | Hand-computed fixtures; golden tests of every analytic | A-11 | MCP tools |
| A-13 | ai | `refactor(mcp)`: pure `analytics.py` plus adapter; shared `backend_client` package or vendored copy with a CI diff check; `server.py` registration helper; a test importing `server.py` | `gymhub-mcp/*` | 400 | Med | Existing 62 tests green; new tool-registration test | A-12 | MCP tools |
| A-14 | ai | `refactor(ai-server)`: extract `AgentLoop` with ports (`LlmPort`, `ToolPort`, `HistoryPort`); route becomes thin; rate-limit policy moved to a use case | `ai-server/*` | 400 | Med | A-02 tests unchanged and green | A-02, A-01 | `chat.py` hotspot |
| A-20 | ai | `feat(ai-server)`: **write confirmation gate**. A static set of write tools (test asserts it equals the registered write tools). A write call is **not executed**: it creates a pending action (B-42), returns `{"status":"pending_confirmation","action_id"}` to the model and emits an SSE event `confirm`. `POST /chat/actions/{id}/confirm` executes the stored call once (fresh MCP session, flag that bypasses the gate); `cancel` discards it. `chat.py:195` rewritten to match; decide `save_memory` (Q5) | `ai-server/*` | 400 | High | Test first: write tool never reaches `call_tool` before confirm; confirm runs exactly once; expired and foreign ids rejected; read tools unaffected | A-14, B-42, **G1** (so `request_exercise` is in the set) | `chat.py` hotspot |
| F-37 | frontend | confirmation card in chat: shows tool, arguments, Confirm and Cancel; handles `confirm` SSE event and expiry | `features/chat/*` | 300 | Med | RTL with a fake SSE stream | A-20 contract, F-25 | none |
| A-21 | ai | MCP tools for routines and records (`list_routines`, `start_routine`, `get_records`, `add_record`), write ones behind the gate | `gymhub-mcp/*` | 350 | Med | Tool tests | B-40, B-41, A-20, **G1, G4** | MCP tools |

## 6. Why this order (collision avoidance)

- **i18n and refactor.** i18n touches every file that contains text. The refactor moves and splits those same files. So per feature: move (F-2x) → decompose (F-25..F-28) → extract strings (F-31). The backend does the same: slice first (B-20..B-23), then convert messages (B-32). Only the infrastructure (B-30, F-30) lands early because it adds files and a few lines.
- **Catalog and refactor.** The catalog rewrites `exercises.py`, `workouts.py` (sync-all) and `models.py`. The refactor decomposes the same hotspots. Therefore B-20 (extract catalog slice) and B-24 (decompose sync-all) precede C-4/C-5, and the migration baseline (B-29) precedes C-1.
- **Catalog and i18n.** Slugs and translation tables are created once (C-1) and serve both features. B-31 (`users.locale`) goes into the same migration window as C-1.
- **Health migration.** Health unit 3 edits `models.py` and `main.py`; B-29, B-31, C-1, L-1, B-40, B-42 wait for **G2** (or, if G2 slips, use the existing `_add_column_if_missing` mechanism at `main.py:43` for the first columns and baseline Alembic later; this is the fallback, not the default). Anything touching `fitbit_sync.py`, `fitbit_health.py`, `fitbit_utils.py`, `auth_routes.py`, `app/health/*` waits for **G3**.
- **MCP.** Everything under `gymhub-mcp/` waits for **G1** (and **G4** when it edits the files health unit 6 edits). `ai-server/` units do not wait, except that A-20 needs #11 merged so the new write tool is classified.

## 7. What can run in parallel

Units in the same row touch disjoint files and different repositories or modules.

| Wave | Starts when | Parallel units | Serialized pairs |
|---|---|---|---|
| W0 | now | B-01, B-02, B-03, B-05, F-01, F-02, F-04, A-01, D-01 | B-03→B-04, B-05→B-06, F-01→F-03, A-01→A-02 |
| W1 | W0 merged | B-10, B-11, B-12, F-10, F-11a, F-13, A-02 | F-10→F-12, F-13→F-14, F-11a→F-11b→F-15 |
| W2 | W1 merged | B-20, B-21, B-22, F-20, F-30, B-30, A-14 | B-20→B-23→B-24→B-25; F-20→F-21/F-22/F-23 |
| W2b | W2 | F-21, F-22, F-23, F-25, F-26, F-27, B-32 | F-27 after F-21; F-26 after F-11 |
| G1 | #10 and #11 merged | A-10 (docs) | then after G4: A-11→A-12→A-13→A-21, A-31 |
| G2 | health unit 3 merged | B-29→C-1, B-31, B-26, L-1 | B-29 before C-1 |
| W3 | C-1 merged | C-2, C-3 in parallel, then C-4, C-5, C-6, C-7; F-31 per slice; F-32; F-33 | C-5 after B-24; C-6 after C-5; C-7 after C-6 |
| G3 | health units 4 and 5 merged | B-27, B-28, B-12 (auth_routes part), B-11 (auth_routes part) | B-27 before C-8 |
| W4 | C-6 verified in prod and G3 | C-8, then F-34, then C-9 | strict order |
| W5 | L-0 and C-4 | L-1→L-2→L-3→L-4→L-5; L-0, L-6, F-35, F-36 | L-2→L-3 same file |
| W6 | B-22, G2 | B-40, B-41, B-42, then A-20, F-37 | A-20 after A-14, B-42, G1 |
| G5 | health unit 7 merged | F-24, F-28 (health part), F-31 health slice | after F-24 |

## 8. Risk register

| Risk | Where | Mitigation |
|---|---|---|
| Losing or splitting the owner's workout history while mapping names | C-3, C-5, C-6, C-8 | Resolver never fuzzy-matches automatically; mapping is dry-run first, old rows marked `merged` not deleted, `exercise_merge_log` plus `--revert`, invariants (sets per user, per month, per muscle, sum per measurement) asserted before and after, run on a prod snapshot before production |
| Calendar import deleting data after the cut | C-8 | Prune guard (never delete workouts that have sets and no event id), calendar behind `NullCalendar`, one release of observation before C-9 |
| Name rename breaking old calendar lines | section 3 | Aliases keep old names resolvable; renames never remove an alias |
| Migration conflicts with the health migration | B-29, C-1, B-31, L-1 | Gate G2; one owner of `models.py` at a time |
| Large mechanical PRs hide behavior changes | F-20..F-23, B-20, B-23 | "Move" PRs contain no logic changes, verified with `git diff -M` and a pre/post OpenAPI diff |
| Strict TypeScript touching many files | F-13, F-14 | Two steps (`noImplicitAny`, then `strict`) and run before the feature moves |
| Pending-action gate adds latency or breaks tool flow | A-20 | Only write tools gated; reads untouched; confirmation expires; feature flag for rollout |
| wger licence share-alike | L-2..L-6 | Per-exercise provenance, attribution UI, owner decision Q3 before importing |
| `datetime` aware/naive mix | B-26 | Helper keeps stored values identical; timezone migration is explicitly out of scope |
| Frozen areas edited by accident | all | Section 1 gates; reviewers check the file list against the freeze table |

## 9. Open questions for the owner

1. **Q1 Volume definition** (B-06, A-12). `ExerciseSet.value` is one number with a `measurement` (`kg`, `rep`, `s`; `app/models.py`). Proposed: volume sums only `kg` sets. Confirm, or provide a reps field.
2. **Q2 Routines and records scope** (B-40, B-41). The README promises routines; the frontend already has hard-coded `SPLITS` (`CreateEventModal.tsx:26`). Is a routine a named list of exercises with target sets, or a weekly plan?
3. **Q3 Share-alike** (L-2). wger data is CC BY-SA per entry. Accept attribution and share-alike for imported exercise text, or limit the import to sources with no obligations (free-exercise-db text only, English only)?
4. **Q4 Media policy** (L-6). Link to wger/Wikipedia images with attribution, mirror them, or ship no images from third parties?
5. **Q5 `save_memory` confirmation** (A-20). Exempt (low risk, it is a persistent write the model decides alone today, `chat.py:197-198`) or gated like other writes?
6. **Q6 `GET /muscles` auth** (B-03). Keep it public (read-only) or require login? The frontend only calls it after login.

## 10. Top units to start with

1. **A-01** MCP subprocess no longer inherits `SECRET_KEY`/`GEMINI_API_KEY` (`ai-server/chat.py:236-237`).
2. **B-02** Refresh tokens stop authenticating API calls (`app/auth.py:20,126-131`).
3. **B-03** `GET /muscles` stops writing from an unauthenticated request (`app/routers/exercises.py:102-116`), then **B-04** for the destructive catalog endpoints.
4. **B-01** `end_date` filter fix (`app/routers/workouts.py:226-227`).
5. **F-01** Remove about 1,100 lines of dead frontend code and two unused dependencies. **F-04** (characterization tests) runs next to it and unlocks the frontend refactor.

All five touch disjoint files and nothing frozen.
