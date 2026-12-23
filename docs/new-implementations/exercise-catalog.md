# Exercise catalog: global catalog, aliases, open library

Status: **proposal, waiting for the owner's decisions (section 4)**. Written 2026-12-23.

Goal: any user can use the same exercise catalog; the catalog stops depending on the owner's Google
Calendar; the owner's past workouts keep working through aliases; an open exercise library becomes the
standard catalog; set values are validated per unit; names are ready for ES/EN.

This spec is self-contained and shippable **with today's code layout** (no Alembic, no feature slices).
It reconciles with the earlier [refactor plan](refactor-plan.md) in [section 5](#5-reconciliation-with-the-refactor-plan).

Paths are relative to each repository's root. References point to `origin/main` at the time of writing:
`gymhub-backend` `a986962`, `gymhub-frontend` `3c6e557`, `gymhub-ai` `27b07de`.

## 1. Current state

### 1.1 Data model (`gymhub-backend`)

| Table | Relevant columns | Reference |
|---|---|---|
| `muscles` | `id`, `name` (unique). Seeded with 10 Spanish names at startup. | `app/models.py:74-82`, `app/routers/exercises.py:91-94,112-122` |
| `exercises` | `id`, `name` **unique, global**, `muscle_id` (FK, `ON DELETE CASCADE`), `video_url_1/2`, `image_url`, `media_fetched_at`. No owner, slug, alias, translation, source or status. | `app/models.py:84-99` |
| `exercise_sets` | `workout_id`, `exercise_id` (FK, cascade), `value` (**one number as text**), `measurement` (**free text**), `is_completed`. | `app/models.py:101-114` |
| `exercise_requests` | `type` (`exercise` or `muscle_with_exercise`), `exercise_name`, `muscle_id`/`muscle_name`, `status`, review fields, `exercise_id` set on approval. | `app/models.py:188-207` |

- The 10 muscles are `pecho, hombro, triceps, biceps, espalda, abdomen, gluteos, femoral, cuadriceps, gemelos`
  (`app/routers/exercises.py:91-94`). The Calendar parser also accepts `pierna`, which expands to
  `gluteos, femoral, cuadriceps, gemelos` (`app/calendar_utils.py:7,16-19,34-62`).
- The catalog is **already global in storage** (no `user_id` on `exercises`), but the only way to fill it
  is the owner's Calendar or root-only endpoints (below). Sets are per user through `workouts.user_id`.
- Identity is the Spanish display name. Nothing is stable under a rename.

### 1.2 How exercises and muscles get created and named

| Path | Behaviour | Reference |
|---|---|---|
| Calendar sync | `GET /workouts/sync-all` reads events of the user's selected calendar and parses description lines `Muscle - exercise 45-50kg`. Lookup is `exercise_map.get(name.lower())` and `muscle_map.get(name.lower())`. **Unknown muscles and exercises are created only when `is_root == 1`**; for everyone else the line is skipped (`skipped_set_lines`). | `app/routers/workouts.py:808-809,888-920,946-960` |
| Line parser | Exercise name = text before the trailing weight, lowercased. Unit = the letters after the number, **any text** (`kg`, `reps`, `s`, `min`, ...). `x4` lines and non-matching lines are dropped. `~`, `+`, `pr 75kg` are stripped. | `app/calendar_utils.py:65-116,151-213` |
| Sync prune | A full sync deletes workouts whose event is gone, but only after Google confirms the event is gone. | `app/routers/workouts.py:1064-1082` |
| Calendar write-back | Descriptions are regenerated with `exercise.name.capitalize()`; so the name is also the serialization format and the round trip depends on `name.lower()` resolving back. | `app/calendar_utils.py:274-340`, `app/services/google_calendar.py:45` |
| `POST /exercises`, `POST /muscles` | Root only. Muscle names are lowercased and trimmed; **exercise names are not normalized**. Duplicate answers 400. | `app/routers/exercises.py:131-152,291-313` |
| `PUT /exercises/{id}` | Root only; rename, optional muscle change; duplicate 400. | `app/routers/exercises.py:231-257` |
| `DELETE` exercise or muscle | Root only; **409 when any user has sets** for it (`_raise_if_sets_use_exercises`). Muscle delete cascades to its exercises. | `app/routers/exercises.py:182-228,260-273` |
| `POST /exercises/standardize` | Root only; repoints the sets of the listed exercises to one standard exercise, **deletes the old exercises**, then rewrites the affected Calendar events. The old names are not kept anywhere. | `app/routers/exercises.py:444-504` |
| `POST /exercises/cleanup-unused`, `/exercises/reset-all` | Root only; delete unused exercises, or wipe the whole catalog **and every set of every user**. | `app/routers/exercises.py:344-398` |
| Exercise requests | Any user creates a request; root approves or rejects. Approval inserts the exercise (409 if `name ==` already exists, case-sensitive). | `app/routers/exercise_requests.py:19-47,154-210` |
| Cardio | `cardio` is auto-created (root only, under muscle `abdomen`) when a health-synced activity is not weights or walk; it is looked up by the literal name `cardio`. | `app/routers/workouts.py:485-520`, `app/routers/workout_health_sync.py:851,1005` |
| Startup | `seed_muscles` merges legacy `abdominales` into `abdomen` and inserts missing muscles. A one-off backfill creates exercises for approved requests without `exercise_id`. | `app/routers/exercises.py:96-122`, `app/main.py:97-146,189-190` |
| Media | `GET /exercises/{id}/media` calls YouTube and Pexels by exercise name and retries at most every 14 days (`MEDIA_RETRY_WINDOW`). | `app/routers/exercises.py:18,26-93,401-441` |

### 1.3 How names are matched today

- **Backend**: Calendar sync matches `name.lower()` only. **No accent stripping, no plural handling, no
  synonyms** for exercises: `press de banca`, `press de bánca` and `press banca` become three exercises
  for the owner. The DB uniqueness on `exercises.name` is case-sensitive on PostgreSQL, so the API can
  also create `Press de banca` and `press de banca` side by side. Only muscle detection in event
  *titles* strips accents (`app/calendar_utils.py:30-62`) and holds a small alias map
  (`abdominales`, `gluteo`, `gemelo`, `buceps`; `:9-14`).
- **AI/MCP** (`gymhub-ai`): `_find_exercise_by_name` and `_resolve_exercise_id` return the **first
  exercise whose name contains the query** (`n in name.lower()`), so `press` resolves to whichever
  "press" comes first (`gymhub-mcp/read_tools.py:43-52`, `gymhub-mcp/write_tools.py:10-19`).
  `request_exercise` checks only an exact lowercase equality before creating a request
  (`gymhub-mcp/write_tools.py:225-262`).
- **Frontend** never matches by name: it uses ids from `GET /exercises` (`src/services/exercise.ts:22-31`).

### 1.4 Who depends on the catalog

| Consumer | What it uses | Reference |
|---|---|---|
| Analytics | `Exercise.name`, `muscle`, per-set `value` and `measurement` (`weight-progress`, `frequency`, `max-lifts`, `exercise-history`, `muscle-balance`, `volume-trend`). All parse `value` as a number and ignore non-numeric text. | `app/routers/analytics.py:32,75,111,481` |
| MCP read tools | `GET /exercises`, `/muscles`, `/exercises/{id}/media`, `/exercise-requests/my`; PRs and history by exercise id; the tool `get_exercise_history` hardcodes `unit: "kg"`. | `gymhub-mcp/read_tools.py:34-52,132-211,265-277,883-932` |
| MCP write tools | `create_workout` and `add_set_to_workout` resolve a name, default `measurement` to `"kg"`; `request_exercise`. | `gymhub-mcp/write_tools.py:22-55,225-262` |
| AI system prompt | Spanish prompt; tells the model to recommend only exercises that exist in the database. | `ai-server/chat.py:229-231` |
| Frontend | Exercise picker, library, analytics, request flow, admin panel (below). | `src/services/exercise.ts`, `src/components/calendar/hooks/useWorkoutEdit.ts:40`, `src/components/exercises/hooks/useExerciseData.ts:35` |
| Frontend admin (Settings, root only) | `AdminPanel` with 5 tabs: `biblioteca` (CRUD), `estandarizar` (merge), `solicitudes` (requests), `datos` (reset and calendar reformat), `feedback`. Non-root users see `ExerciseRequestSection` instead. | `src/components/settings/AdminPanel.tsx:398-485`, `src/pages/Settings.tsx:320-326` |
| Frontend onboarding | `if (!user.has_calendar)` shows `CalendarSetup` and blocks the app: **a user without a Calendar cannot use GymHub**. | `src/App.tsx:48-61` |

### 1.5 Set values and units today

- `value` is text with **one** number per row. `"45-50"` or `"45/40"` is expanded into rows by the shared
  `expand_set_value` (`app/set_values.py:12-43`) in REST create/update (`app/routers/workouts.py:118-124,267-309`)
  and in the Calendar import (`:922-935`). The REST schema validates **only the number**, never the unit
  (`app/schemas.py:56-69`); `measurement` is any string.
- Units in the wild are inconsistent: the model comment says `kg, rep, s` (`app/models.py:110`), the
  frontend uses `kg, reps, s, min` (`src/components/calendar/types.ts:37`,
  `src/constants/measurements.ts:1-6`), cardio writes `min`, the MCP defaults to `kg`, and the Calendar
  parser stores whatever letters follow the number. **The production distribution is unknown**; the
  pre-flight query in Phase 1 measures it.

## 2. Target model

### 2.1 Entities (additive; nothing existing is dropped before Phase 3)

```
muscles            + slug (unique, English kebab-case: chest, shoulders, back, abs, ...)
muscle_translations(muscle_id, locale, name)                       PK(muscle_id, locale)

exercises          + slug (unique)          stable identity, never shown
                   + owner_id (NULL = global, else the user who owns a private exercise)
                   + source ('legacy' | 'seed' | 'wger' | 'user')   + source_id
                   + status ('active' | 'needs_review' | 'merged')  + merged_into_id
                   + default_unit ('kg' | 'reps' | 's' | 'min')
                   + license, license_author, source_url            provenance (Phase 4)
                   name  (kept, unique during transition = legacy Spanish display name)
exercise_translations(exercise_id, locale, name, description)      PK(exercise_id, locale)

exercise_aliases(id, exercise_id, alias, alias_normalized, locale NULL, scope, source, created_at)
                   scope = '' for a global alias, else a user id (a personal alias)
                   UNIQUE(scope, alias_normalized)

exercise_sets      + original_exercise_id (NULL unless a mapping/merge moved the set; enables exact revert)
exercise_merge_log(id, old_exercise_id, new_exercise_id, set_count, actor, created_at, reverted_at NULL)
```

- **Identity** is `slug`. `exercises.name` stays as the legacy Spanish display name until the readers
  switch to translations; its unique constraint is dropped in Phase 4 (the library has duplicate
  Spanish names; 5 in wger today).
- **Aliases** are the bridge from free text to identity. `alias_normalized` = Unicode casefold, accents
  stripped, punctuation and hyphens turned into spaces, whitespace collapsed (`Press  de bánca.` ->
  `press de banca`). Plurals and synonyms are **stored as aliases** (`dominada`, `dominadas`), never
  derived by stemming.
- **Resolver** (`resolve(text, user_id, locale) -> matched | ambiguous | unknown`), pure function:
  1. personal alias of that user, then global alias (exact on `alias_normalized`);
  2. exact normalized translation name in any locale;
  3. otherwise `unknown`; a normalized text that points to two exercises is `ambiguous`.
  **No fuzzy auto-match.** Fuzzy similarity is only used by the import report (Phase 4) to *propose*.
- **Merged rows are kept** (`status = 'merged'`, `merged_into_id`), so a resolver hit on an old name
  follows the pointer. Nothing is deleted by a merge; `standardize` stops deleting.
- **Private vs global**: unknown names from any user become private exercises (`owner_id = user`,
  `status = needs_review`); the user (or root, for promotion) maps them later. Private exercises are
  visible only to their owner in `GET /exercises`.
- **Per-user history mapping**: `exercise_sets.exercise_id` always points at a visible exercise; mapping a
  private exercise onto a catalog exercise repoints that user's sets, stores `original_exercise_id`,
  adds a personal alias, and writes a merge-log row. Revert = set `exercise_id = original_exercise_id`
  for the rows of that log entry.

### 2.2 Set-value validation per unit

Canonical units: `kg`, `reps`, `s`, `min`. They are the units the frontend, cardio and the MCP already
produce (`reps`, not `rep`; see decision D8). Inbound aliases are normalized once in `app/set_values.py`
(`rep`/`rp` -> `reps`, `seg`/`sec` -> `s`, `mins`/`minutes` -> `min`, `kgs` -> `kg`).

| Unit | Each piece (after splitting `45-50`) must be | Limits (proposal) |
|---|---|---|
| `kg` | finite number >= 0, decimal comma or apostrophe accepted (existing rule) | <= 1000 |
| `reps` | **integer** >= 0 (`12.5` is rejected) | <= 1000 |
| `s` | finite number >= 0 | <= 86400 |
| `min` | finite number >= 0 | <= 1440 |

- `0` stays valid for every unit: it is how a completed set without a load is stored today.
- REST (`POST/PUT /workouts`): unknown unit or invalid piece -> **422** (extends the validator at
  `app/schemas.py:62-69`). The Calendar import stays **tolerant**: an invalid piece counts as an
  unrecognised line, never fails the sync, and existing sets are kept (existing behaviour,
  `app/routers/workouts.py:922-935`).
- **Existing rows are not rewritten.** A report script lists rows that would be invalid today; the owner
  decides case by case. Analytics already ignores non-numeric values.
- `exercises.default_unit` lets the UI and the MCP pick the unit instead of hardcoding `"kg"`; it is
  advice, not a restriction.

### 2.3 i18n-ready names

- API contract (additive): every exercise and muscle carries `slug`, `name` (**unchanged**, legacy
  Spanish, for old clients) and `display_name` (localized by `?lang=` or the user's locale, falling back
  `requested -> es -> en -> name`). Locale resolution itself belongs to the i18n phase of the refactor
  plan; until it ships, `lang` defaults to `es`.
- Calendar write-back uses `display_name` in the **owner's** locale and relies on aliases to read it back.
- AI/MCP return `slug` plus `display_name`; the model works with slugs when calling tools.

### 2.4 Muscle taxonomy

Keep the **10 muscles as groups** (analytics, balance chart and the UI are built on them) and map library
muscles onto them. Verified wger muscle list (15, `GET /api/v2/muscle/`, 2026-12-23):

| GymHub muscle | wger muscle id (name) |
|---|---|
| pecho (chest) | 4 Pectoralis major |
| hombro (shoulders) | 2 Anterior deltoid |
| triceps | 5 Triceps brachii |
| biceps | 1 Biceps brachii, 13 Brachialis |
| espalda (back) | 12 Latissimus dorsi, 9 Trapezius |
| abdomen (abs) | 6 Rectus abdominis, 14 Obliquus externus abdominis, 3 Serratus anterior |
| gluteos | 8 Gluteus maximus |
| femoral | 11 Biceps femoris |
| cuadriceps | 10 Quadriceps femoris |
| gemelos (calves) | 7 Gastrocnemius, 15 Soleus |

Every wger primary muscle maps. The gap is **160 of 988 wger exercises with no primary muscle** (mostly
`Legs` 40, `Arms` 39, `Back` 31, `Shoulders` 18, `Cardio` 17): they import as `needs_review`. free-exercise-db
has muscles we do not have (`forearms` 25, `lower back` 26, `adductors` 14, `abductors` 8, `neck` 8; `middle back`
34 maps to espalda): see decision D5.

## 3. Phases

Each phase is a set of PRs, one repository per PR, tests first (the project rule: coverage is not
quality; CRUD read-back and not-allowed operations). Every phase is releasable on its own and leaves the
app working if the next phase never ships.

### Migration mechanism (applies to every phase)

There is **no Alembic**. `app/main.py` runs, on every start of the single `uvicorn` process
(`Dockerfile:34`): `Base.metadata.create_all` (creates **new tables only**, `:25`), then
`_add_column_if_missing` for each hardcoded `(table, column, type)` (`:36-45,62-76`, errors swallowed), then
idempotent backfills (`:97-146`), then `seed_muscles` (`:189-190`). Rules for the catalog migrations:

1. New tables come from the models (`create_all`); new columns are **nullable or have a default** and go
   in `_COLUMN_MIGRATIONS`. No `NOT NULL` without a default; no constraint changes on existing tables
   except the explicit one in Phase 4.
2. Backfills live in one function `apply_catalog_migrations(conn)`, run after the columns exist, each step
   **idempotent** (re-run = same state), in small transactions, logging `before/after` counts.
3. Unique indexes are created **after** the backfill with `CREATE UNIQUE INDEX IF NOT EXISTS` (valid on
   PostgreSQL and SQLite).
4. During a rolling deploy two containers can start together: take a PostgreSQL advisory lock
   (`pg_advisory_lock`) around the catalog migration, skipped on SQLite.
5. The swallowed-exception pattern hides real failures; the catalog migrations log the error and **do not
   continue** to the next step after a failure.
6. Before every migration PR reaches production: `pg_dump` taken and restore-tested; the PR description
   states the exact rollback.
7. If the refactor plan's Alembic unit (B-29) lands first, the same steps become Alembic revisions;
   the SQL does not change.

### Phase 1 - Catalog, aliases and unit validation

| PR | Repo | Content | Tests (first) |
|---|---|---|---|
| 1a | backend | `app/set_values.py`: `UNITS`, `normalize_unit`, `validate_value_for_unit`; `ExerciseSetCreate` validates unit and value together; Calendar import normalizes unit aliases; `scripts/report_invalid_sets.py` (read-only). No migration. | Table-driven per unit (valid, invalid, boundary, `0`, decimal comma, ranges `45-50`, `reps` with `12.5` -> 422, unknown unit -> 422); **CRUD read-back** (POST then GET returns the normalized value and unit; PUT; DELETE); not-allowed (invalid `value` on update keeps the stored sets); Calendar import keeps stored sets when a piece is invalid. |
| 1b | backend | Models and startup migration: columns `slug`, `owner_id`, `source`, `source_id`, `status`, `merged_into_id`, `default_unit` on `exercises`; `slug` on `muscles`; new tables `muscle_translations`, `exercise_translations`, `exercise_aliases`, `exercise_merge_log`; `exercise_sets.original_exercise_id`. Backfill: muscle slugs and ES/EN translations from the static map in 2.4; `slug = slugify(name)` with `-2` suffix on collision; `source = 'legacy'`, `status = 'active'`; ES translation and one global alias per existing exercise; `cardio` guaranteed. Pure `app/catalog/resolver.py` (+ `normalize_alias`). | Migration test starting from the **current** schema (create the old tables with raw DDL, insert fixture rows, run twice): row counts equal, every exercise has slug + ES translation + alias, second run changes nothing, `exercise_sets` untouched. Resolver: accents, case, punctuation, plural-as-alias, ambiguous, personal alias beats global, never fuzzy. |
| 1c | backend | Read API (additive): `slug`, `display_name`, `default_unit` on `GET /exercises` and `/muscles`; `?q=` alias-aware search; `?lang=`. Old fields unchanged. | Contract test: old response fields identical; `?q=dominada` finds the exercise through an alias; localized fallback chain. |
| 1d | ai | `_find_exercise_by_name` and `_resolve_exercise_id` call `GET /exercises?q=`; exact/alias match wins; several candidates -> return the candidate list instead of picking the first; `unit` from `default_unit`/set data instead of the hardcoded `"kg"`. | Existing MCP tests adjusted; new: ambiguity returns candidates, never writes to a guess. |

- **Pre-flight (production, read-only)** before 1a ships: `SELECT measurement, count(*) FROM exercise_sets GROUP BY 1`;
  count of rows whose `value` fails the new rules; `SELECT count(*) FROM exercises`; `\d exercises` (to
  learn the real name of the unique constraint for Phase 4). The numbers go in the PR description.
- **Rollback**: 1a/1c/1d revert the code. 1b: revert the code; the new tables and nullable columns are
  inert (old code ignores them). Nothing is dropped.
- **Risks**: 1a rejects a unit some client still sends (mitigated by the pre-flight and by sending canonical
  units from frontend and MCP first); slug collisions during backfill (test with colliding names); the
  `create_all` + `ALTER` path has no migration history (mitigated by idempotence and the dump).

### Phase 2 - Map the existing Calendar history

The catalog at this point **is the owner's vocabulary** (Phase 1 backfill). This phase makes it clean and
gives every exercise a stable identity, without touching the Calendar.

| PR | Repo | Content | Tests (first) |
|---|---|---|---|
| 2a | backend | Calendar import resolves lines with the resolver (personal alias, global alias, name) instead of `exercise_map.get(lower)`. **Unknown-line behaviour is unchanged in this PR** (root still creates), so it is a pure refactor that makes aliases effective. | Golden Calendar fixture from the owner's real descriptions (anonymized): known name, accent variant, alias, unknown; identical sets before and after. |
| 2b | backend | `catalog/seed/owner.json` (reviewed by the owner): for each existing exercise: `slug`, EN name, aliases (typos, plurals, accent variants), `default_unit`, muscle; duplicate groups to merge. `scripts/map_owner_history.py` with `--dry-run` (default), `--apply`, `--revert`: merges duplicates by repointing sets, filling `original_exercise_id`, adding the old name as alias, writing `exercise_merge_log`, marking the old row `merged`. **No Calendar write.** | Run on a restored production snapshot first. Assert before/after: sets per user; sets per (user, month, muscle); sum of numeric `value` per unit; max per exercise group; number of workouts; `/analytics/max-lifts` and `/frequency` equal after folding merged names. `--revert` restores the exact pre-state. Not-allowed: `--apply` refuses a merge across different muscles unless flagged. |
| 2c | backend | `POST /exercises/standardize` reimplemented on the same merge service: keeps the old row (`merged`), adds the alias, writes the log, still rewrites Calendar events only if the user has one. | Merge then sync of an *old-name* event maps to the merged exercise (today it recreates the deleted exercise); revert endpoint/script restores. |

- **Migration steps**: none in schema; data changes only through the script, after `pg_dump`. Order in
  production: dry-run report -> owner review -> `--apply` -> compare invariants -> keep the script's
  JSON report with the PR.
- **Rollback**: `--revert` (exact, row level); worst case restore the dump.
- **Risks**: a wrong merge hides distinct exercises (the dry-run lists every group; the owner approves;
  cross-muscle merges are blocked); owner events not yet rewritten keep old names (they keep working
  through aliases, so the Calendar is never written here).

### Phase 3 - Remove the Calendar dependency for the catalog

Calendar stays as an **optional workout source and export**; it stops being how the catalog is created.

| PR | Repo | Content | Tests (first) |
|---|---|---|---|
| 3a | backend | Calendar import never creates global exercises or muscles. Unknown line, **for any user including root**: private exercise (`owner_id = user`, `status = needs_review`, personal alias). `cardio` resolved by slug (fixes the root-only creation). Prune guard: a full sync never deletes a workout that has sets and no `google_event_id`. | Non-root user imports a calendar: no set lost, private exercises created; root: no new global row; second sync idempotent; `cardio` sets exist for a non-root user. |
| 3b | backend | `POST /exercises` for any authenticated user creates a **private** exercise (name normalized, duplicate of a visible exercise -> 409 with the existing one); root can create global (`owner_id` null). `GET /exercises` returns global + the caller's private. `POST /exercises/{id}/map` maps a private exercise onto a visible catalog exercise (repoint, personal alias, log) and `.../unmap` reverts. | Ownership: user A cannot read, edit, map or delete user B's private exercise (404); CRUD read-back; delete of a private exercise with sets -> 409; global edit by non-root -> 403. |
| 3c | frontend | Onboarding no longer requires a Calendar (`src/App.tsx:48-61`); Calendar connect becomes an optional Settings section; picker shows global + own private exercises with a "needs review" marker; "unmapped exercises" screen. | RTL: a new user without a Calendar reaches the app and logs a workout; map flow; marker. |
| 3d | ai | MCP lists/creates through the new rules; `request_exercise` becomes "create private exercise" or "propose for the global catalog". | Write tool creates only private exercises; ambiguity handled. |

- **Migration steps**: none new (columns exist from 1b). Feature behaviour is switched by the code release.
- **Rollback**: redeploy the previous tags (backend first, then frontend). Private exercises and aliases
  stay in the DB and are ignored by the old code, but old code would again create **global** rows for root
  from the Calendar; acceptable and visible.
- **Risks**: between Phase 3 and Phase 4 new users see a **thin catalog** (only the owner's vocabulary) and
  rely on private exercises. If Phase 4 can follow quickly, ship 3 and 4 in the same release window.
  Safety checklist before 3a: fresh dump; Phase 2 `--apply` already run in production; a week with
  the `needs_review` list empty or understood.

### Phase 4 - Import the open library

| PR | Repo | Content | Tests (first) |
|---|---|---|---|
| 4a | backend | Provenance and constraint change: `exercises.license`, `license_author`, `source_url`; `equipment` text list per exercise; table `catalog_candidate` (staging); **drop the unique constraint on `exercises.name`** (guarded `ALTER TABLE ... DROP CONSTRAINT IF EXISTS <real name from pre-flight>`, SQLite skipped) and add `UNIQUE(slug)`. | Migration test on the old schema; a second exercise with an existing Spanish name can be inserted; slug stays unique. |
| 4b | backend | `scripts/import_wger.py`: reads the public API (`/api/v2/exerciseinfo/`, 100 per page, 10 pages) into `catalog_candidate`; **never writes to the live catalog**; resumable; stores the raw payload hash. Optional `scripts/import_fedb.py` (English text/equipment cross-check). The reviewed result is committed as `catalog/seed/wger-YYYY-MM.json`; **runtime never calls wger**. | Recorded API fixtures (20 exercises incl. one without Spanish, one without primary muscle, one CC0, one image without author); idempotent re-run. |
| 4c | backend | Matcher and report command (pure functions): auto-link only on exact alias or exact normalized name **plus** same muscle group; propose (never write) at similarity >= 0.90 with same muscle; create `needs_review` otherwise. Apply step writes translations, aliases, `source`, `source_id`, license fields; **attaches to the owner's existing exercises instead of duplicating**. | Golden set = the owner's real exercise list (expected links reviewed by hand); a run linking less than ~60% of it signals a normalization or taxonomy bug. Idempotent apply; auto-link never crosses muscle groups. |
| 4d | backend + frontend | Attribution: `GET /catalog/attribution` and an "Exercise data" page listing source, licence, author and link; exercise detail shows the licence line. Image URL stored only when the licence and author are present (see D2). | Candidate without an image licence imports with `image_url = NULL`; attribution endpoint lists every imported source. |
| 4e | frontend | Library browse and search (paged, `?q=`, muscle filter, ES/EN, alias search). | RTL: pagination, filter, alias search, attribution shown. |

- **Migration steps**: 4a runs at startup (guarded, idempotent); 4b-4c are explicit commands run by the
  owner after a dump: `import` -> `report` -> review -> `apply`.
- **Rollback**: `apply` tags every row it creates with `source = 'wger'`; rollback deletes rows with that
  source that have no sets (and refuses otherwise); links to the owner's exercises are removable by alias
  `source`. The dropped `name` constraint is not restored (it is only a safety net).
- **Risks**: share-alike obligations (D1); ES names are community-written and uneven (50 of 652 ES names
  equal the EN name, i.e. untranslated); 160 exercises without muscle; duplicate Spanish names; the wger
  API shape can change (mitigated by the snapshot).

### Phase 5 - Admin panel review

Decision by area, to confirm with the owner after Phase 4 (D6):

| Admin tab today | After the library | Action |
|---|---|---|
| `biblioteca` (create, rename, delete exercises and muscles) | Global exercises come from the library; renaming a library entry would break provenance | Replace with **catalog moderation**: edit translations and aliases, change `default_unit`, archive, promote a private exercise to global, resolve `needs_review`. Muscle CRUD removed (the 10 are fixed). |
| `estandarizar` (merge duplicates) | Merge keeps the old name as alias and logs it (Phase 2c) | Keep as **merge with undo** (log view and revert). |
| `solicitudes` (exercise requests) | Users can create private exercises themselves | Reduce to a **promotion queue** ("propose for the global catalog"); migrate pending requests; drop the `muscle_with_exercise` type. |
| `datos` (`reset-all`, `reformat-all`, `reformat-last`, `cleanup-unused`) | `reset-all` wipes every user's sets; reformat only serves the Calendar | Remove `reset-all` and the calendar reformat actions; keep `cleanup-unused` only for private/legacy rows with no sets. |
| `feedback` | Not catalog related | Keep, but move out of the catalog admin. |

- **Rollback**: frontend redeploy; backend endpoints are removed only one release after the UI stops using
  them.
- **Risks**: pending requests at the time of the switch (migrate them first); losing the only bulk-cleanup
  tool before the merge UI is proven.

## 4. Decisions the owner must make

Recommendations are mine; none is applied until confirmed.

**D1. Which library, and how much to take (blocks Phase 4).**

| Option | Pros | Cons |
|---|---|---|
| **A. wger as primary (names ES/EN, muscles, equipment, descriptions) + free-exercise-db as English cross-check** | Only source with real Spanish: 988 exercises, **652 with Spanish**; muscles map cleanly (2.4); aliases exist (496 across languages); public API without auth; active project (AGPL code, last push 2026-12-22) | Data is CC-BY-SA **per entry** (830 SA-4.0, 132 SA-3.0, 26 CC0): attribution page and share-alike on the *data*; 160 entries without primary muscle |
| B. free-exercise-db only | Data is Unlicense (no obligations), 897 exercises, 24 without images, richer equipment | English only; **images not cleared** (upstream issue #13); we would keep translating by hand |
| C. Own curated seed only (no library) | No licence obligations | Does not meet the goal of a standard catalog; ongoing manual work |

Recommendation: **A**, importing names, muscles, equipment and descriptions, with per-entry licence and author stored
and shown (Phase 4d); free-exercise-db only to cross-check equipment/level, never its images. This answers
refactor-plan Q3. Share-alike applies to the exercise data we redistribute (our catalog table and
the API), not to GymHub's code; this is my reading, not legal advice, and a CC-BY-SA data notice plus an
export of the imported catalog is the conservative way to comply.

**D2. Images and videos (refactor-plan Q4).** wger has 402 images over 290 exercises; **104 images have no author and 46 are flagged AI-generated**.
Options: (a) store the wger image URL only when licence **and** author are present, otherwise keep the
current YouTube/Pexels lookup; (b) mirror files; (c) no third-party images. Recommendation: **(a)**, hot-link
with attribution, no mirroring, nothing from free-exercise-db images; skip AI-generated and author-less
images. The YouTube/Pexels lookup stays as fallback (its quality and API quota are a separate concern).

**D3. Canonical language: Spanish names or English + translations.** Options: (a) keep Spanish as the
canonical `name`; (b) English `slug` as identity with `es` and `en` as equal translations. Recommendation:
**(b)**: identity is the slug, the owner's Spanish names become the `es` translation and aliases, `name` stays only as the
legacy field for old clients. It costs one column set (Phase 1b) and makes the library import and i18n
trivial; (a) would force a Spanish name for every library entry that lacks one (336 of 988).

**D4. Exercises that do not match the library.** Options: (a) private exercise for the user, `needs_review`,
promotable by root; (b) auto-create a global exercise (today's root behaviour); (c) drop the line.
Recommendation: **(a)**. Nothing in a user's history is lost, the global catalog stays clean, and (b)
is exactly the coupling we are removing. The owner's own unmatched exercises are reviewed once in Phase 2/4
and either aliased to a library entry or promoted to global.

**D5. Muscle taxonomy.** Options: (a) keep the 10 groups and map to them (2.4); (b) add `antebrazo`, `lumbar`,
`aductores`, `abductores`, `cuello` or a two-level fine/group model. Recommendation: **(a) for now**;
wger needs nothing else, and free-exercise-db's extras are 81 of 897 exercises (by primary muscle). Revisit when real users ask.

**D6. What remains of the admin panel.** Proposed in Phase 5. Confirm: catalog moderation + merge-with-undo +
promotion queue + feedback, and **remove `reset-all`**.

**D7. Who can create custom exercises.** Options: (a) only root (today); (b) any user, private to them,
global only through root promotion; (c) any user, global immediately. Recommendation: **(b)**; it is what makes
the catalog usable without the owner and what lets the Calendar import work for non-root users.

**D8. Canonical unit names and limits.** `reps` (matches the UI and existing rows) vs `rep`
(the model comment and the earlier wording). Recommendation: **`reps`**, accept `rep` on input, and the
limits in 2.2 as written; confirm after the pre-flight query shows the real distribution.

**D9. Calendar after the cut.** Options: (a) keep optional import **and** write-back; (b) import only;
(c) remove. Recommendation: **(a)**: the owner uses it, it is already built, and the
write-back works through `display_name` + aliases. Revisit when usage data exists.

**D10. Order of Phases 3 and 4.** The requested order (3 then 4) leaves new users a thin catalog for one release.
Recommendation: keep the order, **release 3 and 4 close together**, or let private exercises carry the gap.

## 5. Reconciliation with the refactor plan

Relation of this spec to [`refactor-plan.md`](refactor-plan.md) (its phases 3-5 and section 9):

| Refactor plan | This spec |
|---|---|
| Phase 4 steps C-1..C-4 (schema, resolver, seed, read API) | Phase 1b-1c (same tables; adds `exercise_sets.original_exercise_id` for an **exact** revert instead of a counter-only merge log) |
| C-5 (import uses resolver; unknown -> private) | 2a (resolver only) and 3a (unknown -> private for everyone) |
| C-6, C-7 (owner mapping tool, review endpoints) | 2b-2c and 3b |
| C-8, F-34, C-9 (cut, frontend cut, cleanup) | 3a-3d; the name-uniqueness drop moves **earlier** to 4a because library names collide |
| Phase 5 L-0..L-6 (library) | Phase 4a-4e |
| i18n Phase 3 (locale resolution, `users.locale`, error codes) | Not duplicated here; this spec only needs `?lang=` and the fallback chain until it ships |
| Alembic (B-29) assumed by C-1/L-1 | Not required: startup migrations (section 3) work today; same SQL becomes revisions if B-29 lands first |
| Feature slices (`catalog/*`, `features/exercises/*`) | Code goes in `app/catalog/` and the existing frontend folders; moving them is the refactor's job |
| **Q1** volume = `kg` sets only | **Unblocked by Phase 1a**: once units are validated and canonical, volume over `kg` sets is well defined; recommend confirming Q1 as proposed |
| **Q3** share-alike | = **D1** |
| **Q4** media policy | = **D2** |
| Q2, Q5, Q6 | Unrelated to the catalog (Q6, `GET /muscles` auth: the library data is public, so keeping `/muscles` public is acceptable; it is the owner's call) |

Corrections to the refactor plan found while researching (verified 2026-12-23 against `origin/main`):

- Its line references are stale (for example the catalog creation block is now `workouts.py:888-920`, not
  `:865-885`). Use the references in this document.
- Its library table marked wger figures as unverified. Verified here from the public API: **988 exercises,
  652 Spanish translations**, licences 830 CC-BY-SA 4.0 / 132 CC-BY-SA 3.0 / 26 CC0, 402 images (104 without
  author, 46 AI-generated), 15 muscles; free-exercise-db: 897 exercises, Unlicense data, images not cleared.
- Merge via `standardize` today deletes the old exercise; with the owner's Calendar still holding old
  names, the next sync recreates it (root). Aliases (Phase 1-2) are what stop that.

## 6. Sources

- wger API and data, queried 2026-12-23 (`/api/v2/exerciseinfo/`, `/muscle/`, `/language/`, `/license/`):
  <https://wger.de/api/v2/>; API docs <https://wger.readthedocs.io/en/latest/api/api.html>
  (public read endpoints are unthrottled).
- wger repository and licence statement (code AGPL-3.0-or-later; exercise data Creative Commons per entry):
  <https://github.com/wger-project/wger>
- Creative Commons licences: <https://creativecommons.org/licenses/by-sa/4.0/>, <https://creativecommons.org/licenses/by-sa/3.0/>
- free-exercise-db (data Unlicense; images not covered, issue #13):
  <https://github.com/yuhonas/free-exercise-db>, data file <https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/dist/exercises.json>
- Other candidates (not recommended as primary): `exercemus/exercises` (MIT code, per-item licences, derived from wger)
  <https://github.com/exercemus/exercises>; `wrkout/exercises.json` (Unlicense, English)
  <https://github.com/wrkout/exercises.json>; ExerciseDB API (proprietary, paid) and MuscleWiki/ExRx.net
  (closed) are excluded, as in the refactor plan.
