# Exercise catalog: global catalog, aliases, open library

Status: **approved; 26 decisions taken (2 superseded), no open items (section 4)**. Written 2026-12-23; set model redesigned 2026-12-23 (decisions 23-26).

Decisions 1-26 were taken by the owner on 2026-12-23 (section 4); 23-26 redesign the set model (2.5) and supersede 11 and 14. Guiding principle: **as modular, simple and
scalable as possible**.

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
| `exercise_sets` | `workout_id`, `exercise_id` (FK, cascade), `value` (**one number as text**), `measurement` (**free text**: `kg`, `reps`, `s`, `min`... a rep count is stored as if it were a unit), `is_completed`. | `app/models.py:101-114` |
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

Guiding principle (owner): **as modular, simple and scalable as possible.** Concretely:

1. One self-contained backend package, `app/catalog/`, with a narrow public interface, built like the existing
   `app/health/` provider package. Nothing outside it imports its submodules.
2. **One** name-resolution function, used by the REST API, the Calendar sync and (through REST) the MCP tools.
3. Translations and aliases are **one plain table per entity**, not four.
4. The open library sits behind a `CatalogSource` adapter, so a library can be swapped or added.
5. **Local and offline.** The library is a **vendored snapshot, like a dependency**: no API call at runtime, none
   at import, none in tests, and no hand-written catalog fixtures (2.10).
6. The minimum of new tables and columns. Every item below is needed by a phase in section 3; anything
   that no phase needs is explicitly **out of scope** (2.7).

### 2.0 What stays unchanged

The schema is already mostly decoupled: `exercises` and `muscles` have **no `user_id`** (global), `workouts`
belong to a user, `exercise_sets` link workout + exercise with one value per row. The coupling to the Calendar
is in the **code paths** that create and match exercises (by unique `name`), not in the tables. So the model is
**additive**:

| Table | Change |
|---|---|
| `workouts`, `fitbit_data`, `sleep_logs`, `daily_health`, `weight_logs`, `chat_*`, `user_feedback`, `user_tokens`, `exercise_requests` | **Unchanged** (columns, types, data). The only change near them is the FK rule of `exercise_sets.exercise_id` (Phase 3, 2.6). |
| `exercise_sets` | **Additive set model (2.5)**: `+ set_number`, `+ reps`, `+ weight_kg`, `+ duration_s`, `+ distance_m` (all nullable). Legacy `value` / `measurement` stay (NOT NULL, dual-written) until a later cleanup; legacy rows are backfilled into the new columns, never deleted or altered. FK rule of `exercise_id` changes in Phase 3 (2.6). |
| `muscles` | `name` unchanged; **+ `slug`, `kind`** (`'strength'` default, `'cardio'`; 2.5) |
| `exercises` | `name`, `muscle_id` (stays THE primary muscle), media columns unchanged; **+ `slug`, `source`, `source_id`, `status`, `tracking_type`**, and the library info `level`, `equipment`, `mechanic`, `force`, `category` (nullable codes) |
| `users` | **+ `locale`** |
| New tables | `exercise_names`, `muscle_names`, `exercise_muscles`, `exercise_instructions` (and nothing else) |

### 2.1 Entities

```
users          + locale            'es' | 'en' | ... ; NULL = not chosen yet

muscles        + slug              unique, English kebab-case: chest, shoulders, back, abs, ...
muscle_names   (id, muscle_id, locale, name, normalized, kind)

exercises      + slug              unique; stable identity, never shown
               + source            'legacy' | 'free-exercise-db' | 'custom'
               + source_id         id inside the source (NULL for legacy/custom)
               + status            'active' | 'pending'    (pending = unknown name from a Calendar sync, 2.3)
               + tracking_type     'weight_reps' | 'reps' | 'duration' | 'weight_duration' | 'cardio'   (replaces the old default_unit idea, 2.5)
               name                kept; becomes the canonical ENGLISH name (compatibility copy of the `en` row)
               + level, equipment, mechanic, force, category    library info as short **codes**
                                   (beginner|intermediate|expert, body-only|barbell|..., compound|isolation,
                                   push|pull|static, strength|cardio|...), NULL for legacy/custom
exercise_names (id, exercise_id, locale, name, normalized, kind)
               kind = 'name' (the display name for that locale, at most one per exercise+locale)
                    | 'alias' (any other accepted spelling, plural or synonym)
               UNIQUE(exercise_id, locale, normalized)

exercise_muscles (exercise_id, muscle_id, role)      role = 'primary' | 'secondary'
               UNIQUE(exercise_id, muscle_id)        one role per pair
exercise_instructions (exercise_id, locale, steps)   steps = the instructions, one step per line; `en` from the
               PK(exercise_id, locale)               import, other locales from the translation files
```

- **Muscles with roles.** `exercises.muscle_id` stays **the** primary muscle (the first primary of the library
  entry after mapping), so analytics, the balance chart and every current UI keep working unchanged.
  `exercise_muscles` holds **all** of an exercise's muscles with their role, **including that main primary**
  (one read for the detail screen; invariant, tested: the row of `exercises.muscle_id` exists with role
  `primary`). Extra primaries (for example Barbell Deadlift: glutes, hamstrings, quadriceps) are additional
  `primary` rows. Library muscles that map to the same GymHub group are **deduplicated**
  (`lats` + `middle back` -> one `back`); a group that is already primary is never also stored as secondary.
  The table is created and filled by the Phase 4 import; legacy exercises get one `primary` row each in the same
  migration.
- **Analytics do not change in this work**: they read only `exercises.muscle_id`. A weighted volume (for
  example primary 1.0 and secondary 0.5 through `exercise_muscles`) is a **later option**, not planned here.

- `normalized` = Unicode casefold, accents stripped, punctuation and hyphens turned into spaces, whitespace
  collapsed (`Press  de bánca.` -> `press de banca`). Plurals and synonyms are **stored as aliases**; there is
  no stemming and **no fuzzy auto-match**.
- Different exercises **may** share a normalized text in different locales (that is what collisions are, 2.3).
- "Custom" is `source = 'custom'` (an exercise not in any library). There is no owner column: private
  per-user exercises are a later feature (2.7).
- `exercises.name` keeps its unique constraint (no schema change to it). The library import keeps names unique
  (the filtered library has no duplicate names; a collision with a custom exercise is resolved in the Phase 4a report).
- `exercise_sets` only **gains nullable columns** (2.5); no history row is ever deleted or rewritten, legacy `value` / `measurement` stay as they are.

### 2.2 The package `app/catalog/`

```
app/catalog/
  __init__.py     PUBLIC API only (below)
  models.py       ExerciseName, MuscleName, ExerciseMuscle, ExerciseInstruction (the package owns its tables)
  names.py        normalize(), resolve_exercise(), resolve_muscle(), display_name()
  source.py       CatalogSource (ABC) + CatalogEntry (dataclass), like health/provider.py + dto.py
  sources/free_exercise_db.py   the adapter (muscle and unit mapping live here, nowhere else)
  importer.py     run(db, source, dry_run=True) -> Report: link / create / leave custom
  merge.py        merge(db, from_ids, into_id): repoint sets, keep the old names as aliases, delete the old row
  translations.py load data/translations/<locale>.json into the names tables (idempotent)
  migrations.py   apply_catalog_migrations(conn), called once from app/main.py
  data/           free-exercise-db.json (vendored, filtered, pinned snapshot), translations/es.json, NOTICE
  scripts/refresh_free_exercise_db.py   (repo-level script, not imported at runtime) re-downloads and re-filters
```

Public API (everything else is private to the package):

```python
resolve_exercise(db, text, *, locale, muscle_id=None) -> Resolution   # matched | ambiguous | unknown
resolve_muscle(db, text) -> Resolution
display_name(db, item, locale) -> str                                  # locale -> en -> exercises.name
merge(db, from_ids, into_id) -> MergeReport
class CatalogSource(ABC): name; entries() -> Iterable[CatalogEntry]   # entry: names, muscles with roles, info codes, instructions
get_exercise_detail(db, exercise_id, locale) -> ExerciseDetail         # muscles with roles + info + instructions (Phase 6)
```

Callers: `app/routers/exercises.py`, `app/routers/workouts.py` (sync), `app/calendar_utils.py` (muscle tokens),
`app/routers/exercise_requests.py`. The MCP tools and the frontend reach it **only through REST**
(`GET /exercises/resolve`, below), so `gymhub-ai` never duplicates matching logic.

### 2.3 Name resolution, languages and the Calendar

**One function.** `resolve_exercise(db, text, locale, muscle_id)`:

1. `n = normalize(text)`; collect exercises that have a name row with `normalized == n`.
2. Look **first in the user's locale**; if exactly one exercise -> `matched`.
3. If several, narrow by `muscle_id` (the muscle of the Calendar line); if one remains -> `matched`.
4. If none in the user's locale, repeat over **all locales** (same narrowing).
5. Still several -> `ambiguous` (never guessed). None -> `unknown`.

`resolve_muscle` is the same over `muscle_names` (this replaces the hardcoded Spanish `_VALID_MUSCLES`,
`MUSCLE_ALIASES` and title detection in `app/calendar_utils.py:7-62`; `pierna`/`legs` stays a small group
alias per locale, declared in that locale's translation file, expanding to the four leg muscles).

**API** (additive): `GET /exercises` and `/muscles` add `slug` and `display_name`; `name` stays (English once
Phase 2 ran). `GET /exercises/resolve?text=&muscle=&lang=` returns `{status, exercise}` or `{status, candidates}`.
Locale for a request: `?lang=` -> `users.locale` -> `Accept-Language` -> `en`.

**User language** (decision 3): chosen in **Settings** (`PUT /users/me/locale`); the initial value is the
**Google account locale** read at first login when the OAuth response includes it (optional), otherwise `NULL`
(requests then use `Accept-Language`, then `en`). The migration sets `locale = 'es'` for existing users,
because every Calendar description already written is Spanish.

**Calendar write-back** (`generate_calendar_description`, `app/calendar_utils.py:274-340`): exercise and
muscle names use the **user's language** (`display_name`). Fixed words stay exactly as today and are **not
localized** because the parser depends on them: the `[GymHub]` tag, the ` - ` separator, completion marks,
the `kg` / `s` unit letters and the `[Fitbit]` block keys (`Calorias`, `FC Media`, `Duracion`, `Actividad`, `AZM ...`).

**Calendar parsing** is language-agnostic through the two resolvers. The event filter that today requires a
Spanish muscle word (`workouts.py:829-830`) uses `resolve_muscle` too.

**Unknown names** (decision 9): a line whose exercise is `unknown` is **not** created as a catalog exercise.
It creates a row with `status = 'pending'`, `source = 'custom'`, the line's muscle, the raw text as its `en`
name and the sets attached to it, so **the sets are kept** and the next write-back still prints the line. The
same text from any user resolves to the same pending row (no duplicates). Pending exercises are **not listed**
in `GET /exercises` pickers; root sees them in the "pending mapping" list and either **approves** (becomes an
active custom exercise) or **merges** them into a library exercise (`merge`, which keeps the raw text as an
alias, so the Calendar line still matches). An unknown **muscle** token is skipped as today.
An `ambiguous` line is skipped and reported, existing sets are kept (existing `keep_existing_sets` rule,
`workouts.py:946-960`).

**Changing language** (decision 4): events already written are **not rewritten**. They keep parsing because
parsing reads any language and alias; they take the new language only when that workout is next edited or
pushed. A mixed-language Calendar is valid. An explicit "rewrite my events in my current language" button is a
later, optional feature (2.7).

### 2.4 Translations (decision 10)

- Source of truth is a **reviewable file in the repo**, one per language: `app/catalog/data/translations/<locale>.json`
  with `exercises: {slug: {name, aliases[], instructions[], reviewed}}`, `muscles: {slug: {name, aliases[]}}` and
  `muscle_groups`. English names and instructions come from the library adapter and need no file.
  `instructions[]` is one string per step, in the same file as the names (decision 19).
- `scripts/generate_translations.py --locale es` fills **only the missing slugs** offline (the owner's
  existing names first, then a one-off machine-generated batch) and writes the file. A human reviews it as a
  normal PR diff. It is run once per language, not at request time.
- `translations.load()` upserts rows into the names tables at startup: it **adds or updates** the rows named in
  the file and **never deletes** rows, so aliases added by `merge` or the pending flow survive.
- Machine names are also registered as aliases, so Calendar lines in that language match before review.
- **A new language = a new file** + one entry in the supported-locales constant + the frontend UI bundle. No
  schema change, no change to the resolver.
- **Size of the instructions batch** (measured on the 713 filtered free-exercise-db entries, 2026-12-23): 711
  have instructions, about **92,700 words / 518,000 characters**, 129 words and 4.6 steps per exercise on average.
  That is roughly **130k input and 155k output tokens per language** (Spanish about 1.2x), a one-off batch of
  about 25 runs of 30 exercises, and a **0.6 MB JSON per language**. Names add only about 2,400 words. Reading
  every translated word is about 6-7 hours, so the review policy (decision 22) is: the owner's exercises, the exercises
  with the most sets and a 5% random sample are reviewed (`reviewed: true`); the rest ships as machine text with
  `reviewed: false` in the file. No DB or API field tracks it.
- **Short enums are not in the DB translations**: `level`, `equipment`, `mechanic`, `force` and `category` are
  stored as codes and translated by the **frontend i18n** bundles (about 35 short labels per language).
- Exercise and muscle **names live in the DB**; **every other text lives in the frontend i18n bundles**.

### 2.5 Set model, tracking types and metrics (decisions 23-26)

**`reps` is a count, not a unit.** One `exercise_sets` row = **one set**:

| Column | Type | Meaning |
|---|---|---|
| `set_number` | int | order of the set inside that exercise in that workout (1, 2, 3...) |
| `reps` | int, optional | repetitions |
| `weight_kg` | float, optional | load in kg |
| `duration_s` | float, optional | time in seconds |
| `distance_m` | float, optional | distance in metres (cardio) |
| `is_completed` | bool | unchanged |
| `value`, `measurement` | text | **legacy**, kept and dual-written (below) |

The number of sets is the row count, so **`SETS_PER_EXERCISE = 4` (`app/routers/analytics.py:19`) goes away**.
Examples: bench 10 @ 40, 10 @ 45, 8 @ 40 = 3 rows; 10 pull-ups = 1 row with only `reps`; weighted pull-ups
8 reps + 10 kg = 1 row with `reps` + `weight_kg`; plank 3 x 20 s = 3 rows with only `duration_s`.

**Tracking type.** Each exercise declares how its sets are logged (`exercises.tracking_type`, replacing
`default_unit`; decision 24). It drives validation and the UI form:

| `tracking_type` | Required | Allowed extra |
|---|---|---|
| `weight_reps` | `reps`, `weight_kg` | - |
| `reps` | `reps` | `weight_kg` (extra load) |
| `duration` | `duration_s` | - |
| `weight_duration` | `weight_kg`, `duration_s` | - |
| `cardio` | `duration_s` and/or `distance_m` (at least one) | - |

Every other field is rejected. Numbers must be finite and >= 0 (`0` stays valid), `reps` an integer; limits
(proposal): `reps` <= 1000, `weight_kg` <= 1000, `duration_s` <= 86400, `distance_m` <= 1,000,000.
Library mapping (inside the adapter, reviewed overrides in a small map): category `cardio` -> `cardio`; force
`static` -> `duration`; equipment `body only` -> `reps`; anything else -> `weight_reps`. Existing exercises:
the tracking type of their most used `measurement` (`kg` -> `weight_reps`, `reps` -> `reps`, `s`/`min` ->
`duration`; fallback `weight_reps`); the owner reviews the exceptions.

**Metrics** (never mix units):

- **Sets per muscle** is the common volume metric (muscle balance, weekly summary): one completed row = one set.
- **Load** = sum(`reps` x `weight_kg`) over weighted sets only. **Time** = sum(`duration_s`) for duration sets.
  **Reps** = sum(`reps`) for bodyweight sets. Seconds are never added to kg. Bodyweight load
  (`reps` x (body weight + extra)) is a later option, not part of this spec.
- A "performed" set is `is_completed` = true (the pre-flight compares `is_completed` with `value > 0`).
- **Legacy rows** (no `reps`) keep the **old formula** (mean weight of the group x 4) so history and charts do
  not jump. This leaves one visible discontinuity at the boundary (old "volume" vs reps x kg differ by roughly
  an order of magnitude), so volume points carry an additive `volume_kind: 'legacy' | 'load'` and the frontend
  annotates the boundary. Muscle balance moves to sets per muscle; `MuscleBalancePoint` gets an additive `sets`
  field and the old `volume` stays for old clients. `max-lifts`, `weight-progress` and `exercise-history`
  become tracking-type aware (metric field + unit); `summary` adds `total_sets`.

**Legacy migration** (additive, idempotent, one guarded step in `app/catalog/migrations.py`; no Alembic):
each existing row is **kept** and its `value` copied into the matching field by `measurement`: `kg` ->
`weight_kg`, `s` -> `duration_s`, `min` -> `duration_s` x 60, `reps` -> `reps`; **`reps` stays empty for
weighted legacy rows** (the real count was never stored). `set_number` is backfilled per (workout, exercise)
in an **arbitrary but stable order** (rows have no `created_at`; ids are UUIDs); analytics never depend on it.
New rows **dual-write** `value` / `measurement` (NOT NULL today) so reverting to old code keeps working, and the
API accepts and returns both shapes during the transition. Rollback = revert the code; the legacy columns
and data are untouched. A later cleanup PR (not scheduled) drops `value` / `measurement`.

**Calendar notation** (Phase 2, row 2c): the parser also accepts `Press banca 40x10, 45x10, 40x8` and
`Plancha 3x20s`. Grammar: tokens are separated by `,` or `;` (decimal comma only between digits, no space).
It **tokenizes the raw text first and interprets it after resolving the exercise's tracking type**:
`weight_reps`: `40x10` = weight x reps (kg implied, `40kgx10` accepted); `reps`: `3x10` = 3 sets of 10 reps,
`10, 8, 8` = reps per set, `10kgx8` = +10 kg x 8 reps; `duration`: `3x20s` = 3 sets of 20 s. Old
`45-50kg` lines keep parsing as legacy rows. The new `AxB` (digit before `x`) must coexist with the existing
rule that drops lines matching `\bx\d+\b` (a legacy set-count suffix like `x4`, `app/calendar_utils.py`
step 6): that rule only fires for an `x` **not** preceded by a number. Write-back (`generate_calendar_description`)
prints the new notation; round-trip tests (generate -> parse = same sets) cover every tracking type.

**Cardio** (decision 26). Today it is a hardcoded fallback that creates an exercise `cardio` under muscle
`abdomen` (`app/routers/workouts.py:~487-526`, duplicated in `app/routers/workout_health_sync.py:~1004-1033`,
root-only creation), stores minutes as `value` with `measurement='min'` and sums them as kg in muscle balance
and volume. Target: `muscles.kind` (`'strength'` default | `'cardio'`, additive) plus a `cardio` muscle row
guaranteed by the migration; muscle balance filters `kind = 'strength'`; **one shared service**
(`app/services/cardio.py`: `record_cardio_set(db, workout, health)`) replaces both copies, needs no
`is_root`, and writes a set with `duration_s` and `distance_m` (`fitbit_data.distance_km` x 1000); calories and
heart rate stay read from `fitbit_data`. Cardio metrics come from duration, distance and calories. The
migration reassigns the existing `cardio` exercise from `abdomen` to the cardio muscle, sets its tracking type
to `cardio` and converts its `min` rows to `duration_s`.

### 2.6 Cascades (decision 12)

Today `Muscle -> Exercise -> ExerciseSet` is `ON DELETE CASCADE` in the database (`app/models.py:91,108`, plus
ORM `cascade="all, delete-orphan"` on `Exercise.sets`) and **only the API** protects it with a 409
(`app/routers/exercises.py:182-228`). Any other deletion path would silently remove **every user's sets**.

**Change it**: `exercises.muscle_id` and `exercise_sets.exercise_id` become `ON DELETE RESTRICT` and the ORM
relationship stops cascading to sets. `exercise_sets.workout_id` and everything under `users` **stay
`CASCADE`** (deleting a workout or an account still removes its sets). The API 409 stays as the friendly first
guard. `reset-all` already deletes sets first and is removed in Phase 5. On PostgreSQL this drops and
re-creates two FK constraints (real names from the pre-flight `\d exercises`, `\d exercise_sets`); SQLite does not
enforce FKs by default, so a dedicated test turns `PRAGMA foreign_keys=ON`.

### 2.7 Out of scope (no phase needs it)

Private per-user exercises and `owner_id`; a merge log and exact-revert columns (rollback is the `pg_dump` plus
the JSON report of the mapping script); a staging table for import candidates; per-entry licence columns; the
"rewrite my events" button; a second library adapter; extra muscles beyond the 10; bodyweight load
(2.5); a body-figure screen for muscles the library has but we do not (forearms, neck). Each can be added later without changing what is built here.

### 2.8 Muscle taxonomy

Keep the **10 muscles as groups** (analytics, balance chart and the UI are built on them). The adapter maps the
library's muscle strings onto them:

| GymHub muscle (slug) | free-exercise-db `primaryMuscles` | wger muscle id (for a future adapter) |
|---|---|---|
| pecho (`chest`) | `chest` | 4 |
| hombro (`shoulders`) | `shoulders` | 2 |
| triceps | `triceps` | 5 |
| biceps | `biceps` | 1, 13 |
| espalda (`back`) | `lats`, `middle back`, `lower back`, `traps` | 12, 9 |
| abdomen (`abs`) | `abdominals` | 6, 14, 3 |
| gluteos (`glutes`) | `glutes` | 8 |
| femoral (`hamstrings`) | `hamstrings` | 11 |
| cuadriceps (`quadriceps`) | `quadriceps` | 10 |
| gemelos (`calves`) | `calves` | 7, 15 |

Unmapped (`forearms`, `adductors`, `abductors`, `neck`): **33 of the 713 filtered exercises have one of them as
primary**; the adapter skips those muscles (as primary or secondary) and lists them in the report (they can be
added once a muscle exists for them). Nothing is silently dropped.

Roles (measured on the 713 filtered entries): **470 (66%) have at least one secondary muscle** in our 10 groups
that differs from the primary group; **2** have primary muscles in more than one group. Secondary muscles come
from `secondaryMuscles`, mapped with the same table.

### 2.9 Library licence and evidence (decision 5, to confirm)

Decision 5 asks for the best English library with a free licence **and images**. Checked 2026-12-23:

| | free-exercise-db | wger |
|---|---|---|
| Data licence | **Unlicense** (public-domain dedication; the `LICENSE` file says "free and unencumbered software released into the public domain") for the JSON data | Creative Commons **per entry**: 830 CC-BY-SA 4.0, 132 CC-BY-SA 3.0, 26 CC0 (API field `license`) |
| Attribution obligation for the data | **None legally**; we still ship `app/catalog/data/NOTICE` crediting the project and its upstream `wrkout/exercises.json` | **Yes**, per entry (author + licence + link), and share-alike on the redistributed data |
| Images | **Not usable**: the README says not to assume they are public domain; open issue #13 has users reporting they resemble ExRx.net images (not FOSS) and the maintainer discussing replacing them with placeholders | 402 images over 290 exercises: licence per image, **104 without author, 46 AI-generated** |
| Size / format | 897 exercises, one 1 MB JSON, no API (our filtered snapshot: 713 entries, 0.7 MB) | 988 exercises, public REST API (about 7 MB with all fields) |
| Taxonomy | 17 muscle strings, maps to our 10 except 33 of 713 filtered entries | 15 muscles with ids, all map |

**Recommendation: adopt free-exercise-db for the data** (rule: the licence of the *data* is clear, no
obligations, local snapshot, trivial adapter) **but not for images**: no library offers images that are both free
**and** safe to redistribute today. Images keep coming from the existing YouTube/Pexels lookup (14-day retry),
unchanged. If images matter later, a second adapter (`WgerSource`) can supply only images that have **both** a
licence and an author, attributed in the UI, without touching anything else. Residual risk to accept: the data is
declared Unlicense and "adapted from `wrkout/exercises.json`" (also Unlicense), but the upstream provenance of
the text is not independently verified; a commenter on issue #13 found no sign of copied descriptions. This is my
reading, not legal advice.

### 2.10 Local and offline library

**Principle: the library is a dependency we vendor, not a service we call.** GymHub works with the network cut
for everything about the catalog.

1. **Snapshot in the repo.** `app/catalog/data/free-exercise-db.json` keeps every field the catalog and Phase 6
   need, not only names: `id`, `name`, `category`, `level`, `mechanic`, `force`, `equipment`, `primaryMuscles`,
   `secondaryMuscles`, `instructions`. Images and image paths are **not** kept (2.9). Measured on the 713
   filtered entries (2026-12-23): **about 709 KB minified, 768 KB indented, 131 KB gzipped**, so it is a normal
   repository file. The `translations/<locale>.json` files add about 0.6 MB each (2.4).
2. **No network at runtime, import or test time.** The adapter reads the file; the importer, the resolver and the
   detail API never open a connection. A test patches the socket layer to fail on any network access during the
   catalog test modules, so a regression is caught.
3. **Tests use the real data.** Catalog tests load the vendored file (all of it, or a slice **selected at test
   time by a rule** such as one entry per category plus every entry with an unmapped muscle or several primary
   muscles). No hand-written copy of library entries exists, so fixtures cannot drift from the data. The only
   hand-made fixture is the small fake `CatalogSource` that proves the importer is source-agnostic.
4. **Pinned and refreshable.** The file records its origin in a header object: upstream repository, **commit
   SHA** (today `a304abf2afcf2d2e89db658431f2a1ae52b5ebf1`, 2026-12-20), retrieval date, the filter rule and a
   SHA-256 of the filtered content. `scripts/refresh_free_exercise_db.py --ref <sha>` downloads
   `dist/exercises.json` at that commit, applies the same filter (categories above, dropping images), writes the
   file and prints a diff summary (added, removed, changed exercises, new enum values, new muscles). Refreshing is a
   deliberate PR that a person reviews; nothing refreshes by itself.
5. **Schema test.** `test_snapshot_schema` fails when the file stops matching the expected shape: required keys
   and types per entry, `id` unique, `level` in {beginner, intermediate, expert}, `mechanic` in {compound,
   isolation}, `force` in {push, pull, static}, `equipment` and `category` in the known sets, every muscle string
   either mapped (2.8) or listed as skipped, at least one primary muscle, header SHA-256 equal to the content.
   A refresh that introduces an unknown value fails the test and forces a mapping decision.
6. **Frontend.** The body figure is a **bundled npm dependency** (`react-muscle-highlighter`) or our own SVG,
   imported at build time; **never loaded from a CDN** or any URL at runtime (checked in 6b by a test that
   scans the figure's source and build output for external URLs).
7. **What stays online** (the only remaining external pieces): the **YouTube and Pexels** media lookups
   (`GET /exercises/{id}/media`, unchanged) and **Google** (login, Calendar, Health). Everything else about the
   catalog, names, aliases, translations, muscles, instructions and the figure, is local.

## 3. Phases

Each phase is a set of PRs, one repository per PR, **tests first** (the project rule: coverage is not quality;
CRUD read-back and not-allowed operations). Every phase is releasable on its own, leaves the app working if the
next phase never ships, and contains **nothing a later phase does not need**.

### 3.0 Migration mechanism (every phase)

There is **no Alembic**. `app/main.py` runs, on every start of the single `uvicorn` process (`Dockerfile:34`):
`Base.metadata.create_all` (creates **new tables only**, `:25`), `_add_column_if_missing` for each hardcoded
`(table, column, type)` (`:36-45,62-76`, errors swallowed), idempotent backfills (`:97-146`), `seed_muscles`
(`:189-190`). Rules:

1. New tables come from the models; new columns are **nullable or defaulted** and are listed in
   `_COLUMN_MIGRATIONS`. No `NOT NULL` without a default.
2. Backfills live in `catalog.migrations.apply_catalog_migrations(conn)`: **idempotent**, small transactions,
   `before/after` counts logged, **stop at the first error** (the existing swallow-everything pattern hides failures).
3. Unique indexes are created **after** the backfill with `CREATE UNIQUE INDEX IF NOT EXISTS`.
4. PostgreSQL advisory lock around the catalog migration (two containers can overlap in a rolling deploy).
5. Before every migration PR reaches production: `pg_dump` taken and restore-tested; the PR states its exact rollback.
6. If the refactor plan's Alembic unit (B-29) lands first, the same steps become revisions; the SQL is identical.

### Phase 1 - Catalog, names and unit validation

| PR | Repo | Content | Tests (first) |
|---|---|---|---|
| 1a | backend | The `app/catalog/` package: models, `names.py` (normalize + resolvers + `display_name`), `migrations.py`. Tables and columns from 2.1 **without `default_unit`**; `users.locale` (existing users `es`); backfill: muscle slugs and `es`/`en` muscle names from a static map; exercise `slug` (collision suffix), `source = 'legacy'`, `status = 'active'`, one `es` name row per existing exercise; muscle aliases replacing the hardcoded map. Reuses the local `feat/catalog-package` work rebased **without** the unit-validation commit. | Migration test from the **current** schema built with raw DDL + fixture rows, run twice: counts equal, every exercise has slug + `es` name, second run is a no-op, `exercise_sets` untouched. Resolver table-driven: accents, case, punctuation, plural-as-alias, user's locale wins, narrowing by muscle, `ambiguous`, `unknown`, never fuzzy. Locale resolution order; unsupported locale falls to `en`. |
| 1b | backend | Catalog API: `slug`, `display_name` on `GET /exercises` and `/muscles`; `GET /exercises/resolve`; `PUT /users/me/locale`; Google locale stored at first login. Reuses `feat/catalog-api` minus the `default_unit` field. | Old response fields identical; `display_name` for `es`, `en`, unsupported locale, item with no translation; locale read-back; invalid locale -> 422; resolve returns candidates for an ambiguous text and writes nothing. |
| 1c | ai | `_find_exercise_by_name` / `_resolve_exercise_id` call `GET /exercises/resolve`; ambiguity returns the candidate list instead of the first substring hit. No unit dependency. | Ambiguity never writes a guess; existing MCP tests adjusted. |
| 1d | backend | **Set model schema + migration** (2.5): `exercise_sets` columns, `exercises.tracking_type`, `muscles.kind`; backfill of legacy rows and of tracking types (most used `measurement`); dual-write helper for `value` / `measurement`. Nothing reads the new columns yet. | Migration test from raw DDL + fixture rows with every legacy `measurement` (`kg`, `reps`, `s`, `min`, odd strings), run twice: every row kept, `weight_kg` / `duration_s` / `reps` filled as in 2.5, `reps` empty for weighted rows, `min` -> seconds, `set_number` unique per (workout, exercise), second run a no-op. |
| 1e | backend | **Tracking-type validation + REST** (replaces the old unit-validation PR; the local `feat/set-unit-validation` is superseded, only the idea of `scripts/report_invalid_sets.py` is reused as a read-only report): `ExerciseSetCreate/Update` accept the new fields and the legacy `value` + `measurement` pair, validate required/allowed fields per tracking type, dual-write legacy columns, return both shapes. | Table-driven per tracking type (valid, missing required, not-allowed field -> 422, boundaries, `0`); **CRUD read-back** (POST then GET returns the same fields; PUT; DELETE); legacy-shape payload still creates a valid row; not-allowed (invalid update leaves stored sets untouched). |
| 1f | backend | **Analytics** (2.5): sets / load / time / reps metrics, `SETS_PER_EXERCISE` removed, legacy formula for rows without `reps`, additive `volume_kind`, `sets` and `total_sets` fields, muscle balance excludes `kind = 'cardio'`, tracking-type-aware `max-lifts`, `weight-progress`, `exercise-history`. | Golden tests on a fixture of legacy + new rows: legacy-only data gives **identical** outputs to today; mixed data matches hand-computed values; cardio never enters muscle balance; seconds never added to kg. |
| 1g | backend | **Cardio** (2.5): shared `record_cardio_set` service, `cardio` muscle + exercise guaranteed by migration, the existing `cardio` exercise reassigned and its `min` rows converted, both hardcoded fallbacks removed (no `is_root`). | Google Health sync and manual cardio create identical sets; migration idempotent; muscle balance before/after identical for strength; existing cardio history preserved. |
| 1h | frontend + ai | Clients: set form and card by tracking type (`EditBody.tsx`, `useWorkoutEdit.ts`, `types.ts`, `WorkoutCardBody.tsx`, services), boundary annotation for `volume_kind`; MCP `create_workout`, `add_set_to_workout`, `get_exercise_history` use the new fields and the tracking type instead of `"kg"`. | Component tests per tracking type; MCP tests for each; an old-shape payload still works until the cleanup. |

- **Pre-flight (production, read-only)**: distribution of `measurement`; count of values failing the new rules;
  exercise and set counts; `is_completed` versus `value > 0`; rows whose `value` is not a number; the `cardio` exercise and its sets; `\d exercises` and `\d exercise_sets` (constraint names for Phase 3). Numbers go in the PR description.
- **Rollback**: revert the code of any PR (1a-1h). New tables and nullable columns are inert and the legacy `value` / `measurement` columns are never touched, so old code keeps working.
- **Order**: 1a -> 1b -> 1c are independent of the set model and can ship first; 1d -> 1e -> 1f -> 1g -> 1h are sequential (1h may start once 1e is merged). The local backend branches must be rebased onto `origin/main` before publishing.
- **Risks**: history discontinuity between the legacy and the new volume formula (marked by `volume_kind`); arbitrary legacy `set_number` order; a wrong inferred tracking type (owner reviews the exceptions); clients that still send the legacy shape (accepted during the transition); slug collisions in the backfill (tested).

### Phase 2 - Map the existing Calendar history

The catalog is still the owner's vocabulary; this phase gives it English identity and makes the Calendar read and
write through the resolver. **Nothing is written to the Calendar by the mapping.**

| PR | Repo | Content | Tests (first) |
|---|---|---|---|
| 2a | backend | Calendar sync uses `catalog.resolve_*` (any-language parsing, muscle and event filter included); write-back prints names in the user's locale, fixed words unchanged. **Unknown-line behaviour is unchanged in this PR** (pure refactor that makes names and aliases effective). | **Language cases**: a Spanish event with locale `en` and an English event with locale `es` import identical sets; write-back in `es` and `en` round-trips (generate -> parse = same sets) for every seeded exercise; a text that exists in both languages resolves to the user's locale; a text mapping to two exercises is narrowed by the line's muscle, else reported and **existing sets kept**; changing `users.locale` then syncing creates no duplicate workout and loses no set; fixed words identical in both locales. |
| 2c | backend + frontend | Calendar notation for the set model (2.5): `Press banca 40x10, 45x10, 40x8`, `Plancha 3x20s`, tokenize-then-interpret by tracking type, legacy `45-50kg` and the `x4` drop rule preserved; write-back in the new notation. | Table-driven grammar per tracking type; legacy lines parse as before; `x4` still dropped; round-trip generate -> parse = same sets for every tracking type; unknown line keeps existing sets. |
| 2b | backend | `catalog/data/owner-exercises.json` (reviewed by the owner: legacy name -> `slug`, English name, aliases, duplicate groups) and `scripts/map_owner_history.py` (`--dry-run` default, `--apply`): sets `exercises.name` to the English name, adds the `en` name and the Spanish name/aliases, merges duplicate groups through `catalog.merge`, writes a JSON report of every moved set id. | Run on a restored production snapshot first. Before/after invariants: sets per user; sets per (user, month, muscle); sum of numeric `value` per unit; max per exercise group; workouts count; `/analytics/max-lifts` and `/frequency` equal after folding merged names. Cross-muscle merge refused unless flagged. |
| 2c | backend | `POST /exercises/standardize` becomes a thin wrapper over `catalog.merge` (keeps the old name as an alias instead of losing it). | Merge, then sync of an event still written with the **old name** maps to the merged exercise (today it recreates the deleted exercise). |

- **Migration steps**: no schema change; data changes only through the script after `pg_dump`: dry-run -> owner review -> `--apply` -> compare invariants -> keep the report with the PR.
- **Rollback**: restore the dump; the JSON report lists every moved set id for a manual revert if only part must be undone.
- **Risks**: a wrong merge hides distinct exercises (dry-run lists every group, owner approves, cross-muscle blocked); old events keep working through aliases.

### Phase 3 - Remove the Calendar dependency for the catalog

Calendar stays as an optional workout source and export; it stops creating catalog rows.

| PR | Repo | Content | Tests (first) |
|---|---|---|---|
| 3a | backend | Sync never creates active exercises or muscles. Unknown line (any user, root included) -> `pending` custom exercise with the sets attached (2.3); `cardio` resolved by slug. Prune guard: a full sync never deletes a workout that has sets and no `google_event_id`. `GET /exercises` hides `pending` rows; `GET /exercises/pending` (root); `POST /exercises/{id}/approve` (pending -> active custom). Merge uses the existing `standardize`. | Non-root user imports a Calendar: no set lost, pending rows created once (second sync idempotent, two users share one row); pending hidden from pickers; approve/merge **CRUD read-back**; not-allowed: non-root cannot list or approve; `ambiguous` keeps existing sets; `cardio` sets exist for a non-root user. |
| 3b | frontend | Onboarding no longer requires a Calendar (`src/App.tsx:48-61`); Calendar connect becomes an optional Settings section; language selector in Settings (initial value = Google locale); "pending mapping" list in the admin panel (approve / merge). | RTL: a new user without a Calendar reaches the app and logs a workout; language change read-back; pending list approve and merge flows. |
| 3c | backend | `ON DELETE RESTRICT` on `exercises.muscle_id` and `exercise_sets.exercise_id`, ORM cascade removed from `Exercise.sets` (2.6); guarded migration with the real constraint names. | With `PRAGMA foreign_keys=ON`: deleting an exercise or muscle that has sets fails in the DB; deleting a workout or a user still removes their sets; the API still answers 409; `reset-all` still works. |

- **Rollback**: redeploy the previous tags (backend first). Pending rows stay inert; old code would again create **active** rows from the Calendar for root (visible, acceptable). 3c: re-create the old FKs with the reverse DDL kept in the PR.
- **Risks**: until Phase 4 new users see only the owner's vocabulary as catalog and create exercises through requests (decision 7); ship 3 and 4 close together. Checklist before 3a: fresh dump; Phase 2 `--apply` already run; the pending list expected to be short.

### Phase 4 - Import the open library

| PR | Repo | Content | Tests (first) |
|---|---|---|---|
| 4a | backend | `CatalogSource` + `FreeExerciseDbSource` (reads the vendored, filtered, pinned snapshot `data/free-exercise-db.json` (713 `strength`, `powerlifting`, `olympic weightlifting`, `strongman`, `cardio` entries with **every field later phases use**: id, name, category, level, mechanic, force, equipment, primary and secondary muscles, instructions; about **0.7 MB**, 130 KB gzipped); muscle and tracking-type mapping inside the adapter) + `importer.run(dry_run=True)` + `NOTICE`. Rules: **link** when the normalized English name (or an alias in any locale) matches **and** the muscle group is the same -> attach `source`/`source_id`; **create** (`source = 'free-exercise-db'`, `tracking_type` from category/equipment (2.5)) when nothing matches; **existing exercises with no match stay custom, nothing is lost**; possible duplicates (token similarity >= 0.90, same muscle) are listed in the report only, for root to merge later. **Nothing reads the network**, at runtime, at import or in tests (2.10). Also creates `exercise_muscles`, `exercise_instructions` and the info columns, fills primary + secondary muscles (mapped, deduplicated, `exercises.muscle_id` = first primary), the info codes and the English instructions, and adds one `primary` row for every legacy exercise. | **The tests load the real vendored snapshot** (the whole file, or a slice selected at test time by a rule such as "first entry per category plus every entry with an unmapped muscle"), never a hand-written sample; golden set = the owner's real list (expected links reviewed by hand; a run linking under ~60% flags a mapping bug); idempotent re-run; auto-link never crosses muscle groups; the only hand-made fixture is a tiny fake `CatalogSource` that proves the importer is source-agnostic; **schema test** (2.10) fails when the file stops matching the expected shape. Invariant: every exercise has exactly one `exercise_muscles` row for `muscle_id` with role `primary`, and no (exercise, muscle) pair twice; Barbell Deadlift-style entry gets three primary rows; `lats` + `middle back` become one `back` row; a muscle that is both primary and secondary is stored once as primary; unmapped muscles are reported, never stored; analytics outputs identical before and after the import; unknown enum values go to the report. |
| 4b | backend | `scripts/generate_translations.py`, `data/translations/es.json` (owner names `reviewed`, the rest machine-generated then reviewed in the PR), `translations.load()` at startup, supported-locales constant, runbook "add a language". `instructions[]` are part of the file and loaded into `exercise_instructions`. | Loader twice = same state; never deletes rows added by `merge`; every library slug has an `en` name; a fixture locale `xx` works with no code change; a Calendar line in a machine alias resolves. Loader never overwrites a different locale's steps; missing locale falls back to `en`; the batch script only generates missing slugs. |
| 4c | frontend | Exercise search/browse over the larger catalog with `display_name` (search through `/exercises/resolve` and the existing filter); no new admin screens. | RTL: search by alias in both languages; fallback to English. |

- **Migration steps**: none beyond Phase 1; 4a is an explicit command run by the owner after a dump: `import --dry-run` -> review report -> `import --apply`.
- **Rollback**: every created row has `source = 'free-exercise-db'`; the rollback command deletes those that have no sets and refuses otherwise (the RESTRICT from 3c also protects them); links to owner exercises are removable by `source_id = NULL`.
- **Risks**: residual provenance of the upstream text (2.9); 33 exercises with a muscle outside our 10; machine translations need review (decision 22).

### Phase 5 - Admin panel review

| Admin tab today | After the library | Action |
|---|---|---|
| `biblioteca` (create/rename/delete exercises, muscle CRUD) | Library is the standard catalog | **Remove** manual create/edit/delete (decision 8) and muscle CRUD; keep a read-only list. |
| `estandarizar` (merge) | `catalog.merge` keeps aliases | **Keep** (decision 8), plus the pending-mapping list from 3b. |
| `solicitudes` (exercise requests) | Creation flow unchanged (decision 7) | **Keep** request approval; approving creates an active `custom` exercise through the same code path as 3a approve. |
| `datos` (`reset-all`, `reformat-all/last`, `cleanup-unused`) | `reset-all` wipes every user's sets | **Remove `reset-all`**; keep `cleanup-unused` (only unused rows) and the reformat actions while Calendar write-back exists. |
| `feedback` | Unrelated | Keep. |

- **Rollback**: frontend redeploy; backend endpoints are removed one release after the UI stops using them.
- **Risks**: pending requests at switch time (approve or reject first).

### Phase 6 - Exercise detail screen

Goal: show **what an exercise is** (primary and secondary muscles on a body figure, level, equipment, mechanic,
force, category, step-by-step instructions) instead of only photos and a video. It **keeps** the existing media
(image and up to two videos from `GET /exercises/{id}/media`, loaded lazily with its own state). It needs
Phase 4 (data) and the i18n bundles of the refactor plan's i18n phase (the enum labels); if those are not
shipped, the labels live in one frontend map shaped as i18n keys so moving them is mechanical.

**Backend** (small read API, one endpoint): `GET /exercises/{id}?lang=` returns

```
{ id, slug, name, display_name, tracking_type,
  muscles: [{ slug, display_name, role: "primary" | "secondary" }],
  info: { level, equipment, mechanic, force, category },          // codes, translated by the frontend
  instructions: ["step 1", ...], instructions_locale: "es" }      // requested locale, else en
```

Media stays on its own endpoint (independent loading and retry). A legacy or custom exercise has `muscles` (one
primary), `info` all null and `instructions: []`.

**Frontend**: one component `ExerciseDetail` (loads the endpoint, owns the four states) rendered inside the
existing `ExerciseModal` (no routing change); it can become a route later without changes. It composes:
`MuscleFigure` (below), an info list (labels from the frontend i18n), the numbered instructions, and the existing
media block.

**The four states** (`docs/UI/states-principles.md` in `gymhub-frontend`): `loading` = skeleton with the final
dimensions (`src/components/ui/Skeleton.tsx`); `success` = full screen; `empty` = the exercise has no info and
no instructions (legacy/custom): show the muscle list and media plus a short message, **not** an error;
`error` = icon, message and retry (`src/components/ui/ErrorState.tsx`), never `.catch(() => setData(...))`.
Media has its own four states as today (`mediaState`).

**Body figure: options**

| Option | Licence | Maintenance (checked 2026-12-23) | Fit | Cost / risk |
|---|---|---|---|---|
| **`react-muscle-highlighter` 1.2.0** | MIT | npm: 3 versions, latest 2026-01-06; repo pushed 2026-01-07; 52 stars; one maintainer | Peer React `^18 \|\| ^19` (we run 19); front and back views; per-part `color`, `intensity` and `styles`; slugs cover all our 10 groups (`chest, deltoids, biceps, triceps, trapezius, upper-back, lower-back, abs, obliques, gluteal, hamstring, quadriceps, calves`); README claims ARIA labels and keyboard support (**not verified by me**) | 385 KB unpacked; young project |
| `react-body-highlighter` 2.0.5 | MIT | npm latest published **2021-07**; repo active (commits to 2026-11, 58 stars) but those changes are **not released** | Peer React `>=16`; `anterior`/`posterior`; regions `chest, front-deltoids, back-deltoids, biceps, triceps, forearm, abs, obliques, trapezius, upper-back, lower-back, gluteal, hamstring, quadriceps, calves, ...`; colour only by **frequency** (primary = listed twice) | 168 KB; we would pin a 2021 build; no accessibility support in its README |
| `@mjcdev/react-body-highlighter` 0.0.4 | MIT | very new | - | 1.5 MB and a `ramda` dependency; not recommended |
| Own SVG | ours | ours | Exactly our 10 groups, full control of accessibility, nothing to fetch | Needs original anatomical artwork for two views (design effort); no dependency |

**Recommendation: `react-muscle-highlighter` behind our own adapter.** It has the most direct model for roles
(colour per slug), explicit React 19 support and an accessibility effort. The maintenance risk (young, one
maintainer) is **contained**: the app only ever imports our `MuscleFigure` (props: `primary: GymHubMuscle[]`,
`secondary: GymHubMuscle[]`, `view`), and the whole library knowledge is one file mapping our 10 groups to its
slugs. Replacing it with `react-body-highlighter` or an own SVG means rewriting that file only. The first PR is a
**spike** that fails the choice if any of these is false: both views render for our 10 groups, the figure is **bundled** (no CDN, no runtime URL, 2.10), bundle delta is
acceptable, the accessibility checks below pass. Fallback order: own SVG, then `react-body-highlighter`.

**Mapping of our 10 groups to the figure** (slugs of `react-muscle-highlighter`; one place in the code):

| GymHub muscle | Figure slugs | View |
|---|---|---|
| chest | `chest` | front |
| shoulders | `deltoids` | front + back |
| biceps | `biceps` | front |
| triceps | `triceps` | back |
| back | `trapezius`, `upper-back`, `lower-back` | back |
| abs | `abs`, `obliques` | front |
| glutes | `gluteal` | back |
| hamstrings | `hamstring` | back |
| quadriceps | `quadriceps` | front |
| calves | `calves` | back (and front if drawn) |

**Accessibility**: colour is never the only channel. (1) A **text list next to the figure** always states
"Primary: chest. Secondary: triceps, shoulders." with the translated muscle names; the wrapper has
`role="img"` and an `aria-label` with the same sentence, and the SVG itself is `aria-hidden` so screen readers do
not walk polygons. (2) Primary and secondary also differ by **fill strength and stroke style** (solid strong fill
versus light fill with outline), and a legend states which is which. (3) Front/back is a button pair with
`aria-pressed` (two figures side by side when there is room). (4) Colours meet contrast against the dark
background (`docs/UI/data-analysis-design-principles.md`). (5) The screen works with the figure removed.

| PR | Repo | Content | Tests (first) |
|---|---|---|---|
| 6a | backend | `GET /exercises/{id}` as above through `catalog.get_exercise_detail`: muscles with roles, info codes, instructions for the locale with `en` fallback; 404 for a missing id; `pending` exercises visible to root only. | **Read-back** after an import: roles, primary row equals `muscle_id`, instructions per locale; fallback to `en`; legacy exercise returns one primary muscle and empty info; 404; non-root cannot read a `pending` exercise; old endpoints unchanged. |
| 6b | frontend | **Spike + adapter** (bundled dependency or own SVG, never a CDN): `MuscleFigure` and `muscleFigureMap.ts` (one file knows the library); the four checks above. Merges only if the spike passes. | RTL: roles render with the right slugs for each of our 10 groups; text list and `aria-label` always present; figure `aria-hidden`; view toggle `aria-pressed`; no secondary rendered for a group that is primary. |
| 6c | frontend | `ExerciseDetail` inside `ExerciseModal`: info list, numbered instructions, figure, existing media block; enum labels in the i18n bundles (about 35 per language). | The four states (loading skeleton, success, empty for a legacy exercise, error with working retry; empty is distinguishable from error); media states unchanged; instructions fall back to English; a locale switch changes the labels. |

- **Migration steps**: none (reads Phase 4 data). **Rollback**: frontend redeploy restores the old modal; the endpoint is additive.
- **Risks**: the figure library (contained by the adapter and the spike); machine-translated instructions
  (decision 22); exercises from before the import show the empty state until mapped.

## 4. Decisions

### Taken (owner, 2026-12-23, principle: modular, simple, scalable)

| # | Decision | Where applied |
|---|---|---|
| 1 | Canonical names in English | 2.1 |
| 2 | Exercise/muscle name translations in the DB; all other UI text in the frontend i18n bundles | 2.1, 2.4 |
| 3 | User language chosen in Settings; initial value from the Google account locale | 2.3, 3b |
| 4 | Old Calendar events are not rewritten on a language change; the parser reads any language and alias; the "rewrite my events" button is a later, optional feature | 2.3, 2.7 |
| 5 | Best English open library with a free licence (and images): free-exercise-db candidate; licence and attribution confirmed in 2.9, **images not usable** | 2.9, 4a |
| 6 | Owner exercises missing from the library stay as custom catalog entries; root can merge them later | 4a |
| 7 | Creating exercises keeps today's flow (user request -> root approval); private per-user exercises later | 2.7, Phase 5 |
| 8 | Admin keeps request approval and merge; manual catalog create/edit removed after the import | Phase 5 |
| 9 | Unknown Calendar names are not auto-created as catalog exercises: they go to a pending-mapping list for root; sets are kept | 2.3, 3a |
| 10 | Spanish translations generated once into a reviewable file in the repo that the import loads; a new language is a new file | 2.4, 4b |
| 11 | ~~Set `value` validated per unit with a default unit per exercise~~ **Superseded by 23-24** | 2.5, 1e |
| 12 | `RESTRICT` between exercise and sets at DB level, matching the API 409 | 2.6, 3c |
| 13 | **(O1)** No library images for now; keep YouTube/Pexels; a later wger images-only adapter stays possible | 2.9 |
| 14 | ~~**(O2)** Canonical unit `reps`~~ **Superseded by 23**: `reps` is a count column, not a unit | 2.5 |
| 15 | **(O3)** Keep the order (Phase 3 then 4) and release them close together | 3 |
| 16 | **(O4)** Keep the 10 muscles; library muscles outside them are skipped and reported | 2.8 |
| 17 | **(O5)** Calendar import and write-back stay optional | 2.3 |
| 18 | **Secondary muscles are in scope**: `exercise_muscles` (role primary/secondary) filled by the import; `exercises.muscle_id` stays the primary; analytics unchanged, weighted volume is a later option | 2.1, 2.8, 4a |
| 19 | **Exercise detail screen**: muscles on a body figure, library info and instructions (translated in the per-locale file; short enums in the frontend i18n), existing media kept | Phase 6 |
| 20 | **Local and offline library**: vendored, pinned snapshot with every needed field; no network at runtime, import or test; tests use the real snapshot; refresh by script plus schema test; body figure bundled, never from a CDN; only YouTube/Pexels and Google stay online | 2.10, 4a, 6b |
| 21 | **(O6)** Body figure: `react-muscle-highlighter` behind our `MuscleFigure` adapter, gated by the spike PR 6b; fallback own SVG, then `react-body-highlighter` | Phase 6 |
| 22 | **(O7)** Instructions translations: review the owner's exercises, the most used ones and a 5% sample; ship the rest as `reviewed: false` machine text | 2.4 |
| 23 | **(owner, 2026-12-23)** `reps` is a count, not a unit: one `exercise_sets` row per set with `set_number`, optional `reps`, `weight_kg`, `duration_s`, `distance_m`; `SETS_PER_EXERCISE` removed; legacy `value` / `measurement` kept and dual-written | 2.5, 1d |
| 24 | **(owner, 2026-12-23)** Each exercise has a `tracking_type` (`weight_reps`, `reps`, `duration`, `weight_duration`, `cardio`) replacing `default_unit`; it drives validation and the set form | 2.5, 1e |
| 25 | **(owner, 2026-12-23)** Metrics: sets per muscle is the common volume; load = sum(reps x kg) on weighted sets only; time and reps separate; legacy rows keep the old formula so history does not jump; Calendar accepts `40x10, 45x10` and `3x20s` and writes the same | 2.5, 1f, 2c |
| 26 | **(owner, 2026-12-23)** Cardio becomes its own kind outside muscle balance (`muscles.kind`), one shared service for Google Health, no `is_root`, existing cardio exercise migrated | 2.5, 1g |

### Still open

None. Every item is decided; what remains is implementation, phase by phase.

## 5. Reconciliation with the refactor plan

Relation to [`refactor-plan.md`](refactor-plan.md) (phases 3-5, section 9):

| Refactor plan | This spec |
|---|---|
| Phase 4 C-1..C-4 (schema, resolver, seed, read API) | Phase 1b-1c, **smaller**: two names tables instead of aliases + translation tables x2, no owner/merge-log/status variants |
| C-5 (import uses resolver; unknown -> private exercise) | 2a (resolver) and 3a (unknown -> **pending**, decision 9; private exercises are out of scope) |
| C-6, C-7 (owner mapping tool, review endpoints) | 2b-2c and 3a/3b (pending list, approve, merge) |
| C-8, F-34, C-9 (cut, frontend cut, cleanup) | 3a-3c; no name-uniqueness drop is needed |
| Phase 5 L-0..L-6 (library, staging, provenance, attribution UI) | Phase 4a-4c with a `CatalogSource` adapter; no staging table, no provenance columns |
| i18n Phase 3 (`users.locale`, error codes, "slug + translation tables") | Same direction. This spec owns catalog names and Calendar language; the refactor's i18n phase owns UI strings and error codes. `users.locale` is shared: the first PR to land creates it |
| Alembic (B-29) assumed by C-1/L-1 | Not required (3.0); same SQL becomes revisions if B-29 lands first |
| Feature slices (`catalog/*`) | `app/catalog/` is that slice, built to the `app/health/` pattern |
| **Q1** volume = `kg` sets only | **Resolved by the set model (2.5)**: sets per muscle is the common metric, load counts weighted sets only (reps x kg), legacy rows keep the old formula |
| **Q3** share-alike | **Resolved by decision 5**: with free-exercise-db data (Unlicense) there is no share-alike obligation |
| **Q4** media policy | = **O1** |
| Q2, Q5, Q6 | Unrelated (Q6, `GET /muscles` auth: the data is public, keeping it public is acceptable) |

Corrections to the refactor plan found while researching (2026-12-23, `origin/main`):

- Its line references are stale (for example the catalog creation block is now `workouts.py:888-920`).
- Its library figures marked unverified are now verified: wger 988 exercises, 652 Spanish, licences above; free-exercise-db 897 exercises.
- `standardize` deletes the old exercise; while the owner's Calendar still holds the old name, the next sync
  recreates it for root. Aliases kept by `catalog.merge` (Phase 2c) stop that.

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
- Body figure libraries (checked 2026-12-23): `react-muscle-highlighter` <https://github.com/soroojshehryar/react-muscle-highlighter>
  (npm <https://www.npmjs.com/package/react-muscle-highlighter>, MIT); `react-body-highlighter`
  <https://github.com/giavinh79/react-body-highlighter> (npm <https://www.npmjs.com/package/react-body-highlighter>, MIT);
  `@mjcdev/react-body-highlighter` <https://www.npmjs.com/package/@mjcdev/react-body-highlighter> (MIT).
- Frontend UI rules: `docs/UI/states-principles.md` and `docs/UI/data-analysis-design-principles.md` in `gymhub-frontend`.
