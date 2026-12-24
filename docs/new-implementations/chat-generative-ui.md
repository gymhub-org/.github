# GymChat generative UI: cards, charts and a weekly plan the user adds with a button

Status: **proposal; waiting for the owner (open questions in section 10)**. Written 2026-12-24.

Goal: a visually nicer chat, charts inside the chat, and weekly plans shown as a card the user adds with a
button, with **no textual confirmation** ("yes, create it") and **no write made by the model**. Guiding
principle, same as the [exercise catalog](exercise-catalog.md): **as modular, simple and scalable as possible**.

This spec is self-contained and shippable **with today's code layout**. Paths are relative to each repository's
root. References point to `origin/main` at the time of writing: `gymhub-ai` `aa1ea79`, `gymhub-frontend`
`326c69b`, `gymhub-backend` `413c944`. Line numbers are those commits.

## 1. Current state

### 1.1 The stream (`gymhub-ai`)

`POST /chat` (`ai-server/chat.py:359`) checks the message, the allowance and counts the message under a per-user
lock, then returns a `text/event-stream` produced by `_generate` (`:119`). Every event is one line
`data: {json}\n\n` with a `type`:

| `type` | When | Payload | Reference |
|---|---|---|---|
| `thinking` | Start of **every** model round (so once per tool round) | none | `chat.py:171` |
| `text` | Each text chunk of the model, as it arrives | `text` | `:191`, `:266` |
| `error` | Exception, empty answer, or no answer after the tool rounds | `message` (Spanish, hardcoded) | `:268`, `:276` |
| `done` | Always last, also after an error | none | `:278` |

There is no event for tools, usage or structured data. The frontend adds a **synthetic** `error` when the
stream ends without `done`/`error` (`src/services/chat.ts`, `streamChat`).

### 1.2 How a tool is called

1. `_generate` starts the MCP server `gymhub-mcp/server.py` as a **stdio subprocess per request**, with the
   user's JWT in its environment (`GYMHUB_TOKEN`), and converts its tool list to Gemini function declarations
   (`mcp_bridge.py`).
2. Loop of at most `MAX_TOOL_ITERATIONS = 50` rounds: stream the model; if it asked for functions, call each
   one with `session.call_tool`, take `content[0].text` (a JSON string) and feed it back as a
   `FunctionResponse` `{"result": <string>}`; otherwise the round is the answer (`chat.py:163-250`).
3. A failing tool becomes `{"error": "..."}` for the model; cancellation still propagates.
4. The tool results are **never shown to the client**: only the model's text is.
5. If the model never answers, one last round without tools asks it to summarise (`:236-272`).

**Persistence.** Only the **final text** is saved, and only for the answer round (`chat_context.save_msg` ->
`POST /assistant/history`, the answer branch of `_generate`): text streamed in earlier rounds is shown live but is **not** in the
history. The backend table is flat: `chat_messages(id, user_id, role, content, created_at)`
(`app/models.py:269`), `content` is `min_length=1, max_length=4000` (`app/schemas.py:611`), `GET
/assistant/history` returns `{role, content}` for the last `CHAT_HISTORY_LIMIT = 10` rows (`app/routers/assistant.py:32-46`,
`app/config.py:49`), and the frontend sends **only the last user message** (`streamChat`); the server rebuilds
the context from its own history (`chat.py:119-160`).

### 1.3 The MCP tools

`gymhub-mcp/server.py` exposes ~38 tools: read (workouts, analytics, health, catalog, profile, insights) and
8 write tools (`create_workout`, `add_set_to_workout`, `sync_pending_cardio`, `sync_health_to_workout`,
`save_memory`, `log_weight`, `delete_weight_log`, `request_exercise`). Every result is a plain dict; the
system prompt says "if the user asks to create or modify data, **confirm first** if there is ambiguity"
(`ai-server/chat_prompt.py:56`), which is the textual confirmation the owner wants gone.

- Chart-shaped data already exists: `get_weight_progress` (`{exercise, metric, unit, data:[{date, max_value}]}`,
  `read_tools.py:160`), `get_volume_trend` (`:363`), `get_muscle_balance` (`:236`), `get_workout_frequency`,
  `get_session_durations`, `get_sleep_logs` (`:211`). The model only **narrates** them.
- `generate_workout_plan` returns **data for the model to compose the plan** (exercises per muscle, PRs,
  balance; `insight_tools.py`). The plan itself exists only as chat text.
- `create_workout` writes `is_completed: True` for every set (`write_tools.py:12-48`): it can log a done
  workout but cannot express a **planned** one.

### 1.4 What the frontend renders (`gymhub-frontend`)

| Piece | Behaviour | Reference |
|---|---|---|
| `ChatPanel` | Slide-over panel, 591 lines. State: `messages`, `streaming`, `thinking`, `streamingContent`, `errorMessage`, memories, history load. | `src/components/chat/ChatPanel.tsx:111-123` |
| Bubbles | User: plain text. Assistant: `ReactMarkdown` + `remark-gfm` with custom `table/th/td/p/strong/code`; **no HTML** (react-markdown default). Bubble width `max-w-[80%]`. | `:67-109`, `:495-505` |
| States | `ThinkingDots` while `thinking`; streaming bubble with a `▋` cursor; red error bubble; empty state with a Sparkles icon, hint and `EXAMPLE_PROMPT_KEYS` buttons that send the prompt. | `:34`, `:41`, `:462-490` |
| Types | `ChatMessage {role, content}`, `ChatEventType = "text" \| "thinking" \| "done" \| "error"`. Unknown event types are yielded as is and **ignored** by the panel. | `src/services/chat.ts` |
| Charts (Analytics page) | `recharts` 3.8. `VolumeTrendChart`, `MuscleBalanceChart`, `WorkoutFrequencyChart`, `DurationHistogram` are **presentational** (`data`, `loading`). `WeightProgressCard` is **not**: it owns the exercise dropdown, the period selector and the fetch (`useWeightProgress`). Shared styles in `src/constants/chartStyles.ts`. | `src/components/analytics/*` |
| Data types | `WeightProgressPoint`, `VolumeTrendPoint {volume_kind}`, `MuscleBalancePoint`, `SessionDuration`... already match the shape of the MCP results. | `src/services/analytics.ts` |
| Writing a workout | `workoutService.createWorkout(WorkoutCreate)` -> `POST /workouts` with the user's JWT. `ExerciseSetPayload` already carries `reps/weight_kg/duration_s/distance_m` and `is_completed`. | `src/services/workout.ts:170-186,225` |
| Conventions | Every data component has **four states** (loading skeleton, success, empty, error with retry; never swallow errors): `docs/UI/states-principles.md`, `src/components/ui/Skeleton.tsx`, `ErrorState.tsx`. UI text only through the i18n bundles (`src/i18n/es.ts`, `en.ts`), enforced by `noHardcodedText.test.ts`. Colours and contrast: `docs/UI/data-analysis-design-principles.md`. | |

### 1.5 What the backend gives a plan

There is **no plan entity**. The only thing a plan can become is **workouts**:

| Endpoint | Behaviour | Reference |
|---|---|---|
| `POST /workouts` | Creates one workout with its sets, then, if the user has a selected Google Calendar, writes the event (`update_google_calendar_event`). Body `WorkoutCreate {title, start_time, end_time, exercise_sets[]}`; each set is `reps/weight_kg/duration_s/distance_m` (validated against the exercise's tracking type) or the legacy `value`+`measurement`; `is_completed` defaults to **false**. Exercise ids come from the catalog; a missing or mismatched one is rejected by `build_set_rows`. | `app/routers/workouts.py:192-216`, `app/workouts/service.py:101-115`, `app/schemas.py:138-146,311-330` |
| `PUT /workouts/{id}`, `DELETE` | Edit and delete one workout (and its Calendar event). | `app/routers/workouts.py:309,341` |
| Idempotency | **None.** Two `POST /workouts` with the same body create two workouts and two Calendar events. | `app/workouts/service.py:101` |
| Planned vs done | `exercise_sets.is_completed` (default false) is already the planned/done switch: the Calendar importer reads `✓` as done and the write-back regenerates it (`app/calendar_utils.py:206,377`); some analytics select it (`app/analytics/charts.py:199,243`, `summary.py:43`). **Which analytics ignore planned sets must be checked in PR 1b.** | |

## 2. Target

```
frontend  <-- SSE: text | thinking | status | card | done | error -->  ai-server  <-- MCP tools -->  gymhub-mcp
   |                                                                      |                              |
   | click on a card action: JWT of the user, idempotent                  | persists text + cards         | read-only: builds card DATA
   v                                                                      v                              v
 gymhub-backend  (POST /workouts/plans, GET/POST /assistant/history with cards)  <---- REST, user's JWT ----
```

Five rules, everything else follows:

1. **The model never writes from a card.** It can only *propose* (a tool returns card data); the write happens
   when the **user clicks**, from the browser, with the user's JWT, against the backend. No tool, SSE event or
   server code path turns a card into a write.
2. **A card is data, never UI code.** `{kind, version, data}` validated by a schema on the server and again in
   the browser; the browser owns every pixel and every label.
3. **Cards are produced by tools, not by the model's text.** The model cannot invent a chart or a number: the
   data comes from the backend through a tool. Only the weekly plan is composed by the model, and its tool
   validates every exercise and set against the catalog before the card exists.
4. **A card survives a reload** (stored with the assistant message) and **its state is the server's**
   (a plan already added shows "added" after a reload), so a stale card can never add a plan twice.
5. **Unknown is safe**: an unknown `kind` or a higher `version` renders a neutral fallback and the text of the
   message still reads on its own.

## 3. Protocol

### 3.1 New SSE events

| `type` | Payload | Use |
|---|---|---|
| `card` | `card: {id, kind, version, data}` | One finished card. Emitted when its tool returns, **before** the text that comments it. At most 4 per turn. |
| `status` | `code` (enum, e.g. `reading_data`, `building_chart`, `building_plan`) | Replaces the anonymous dots by a labelled state ("Looking at your last 90 days..."). Sent before each tool call; the frontend maps the code to an i18n string. Optional: unknown codes show the default dots. |

`thinking`, `text`, `error`, `done` do not change. Old clients ignore `card` and `status` (they already ignore
unknown types) and still read the text, so **the server can ship first**.

### 3.2 The envelope

```json
{ "type": "card",
  "card": { "id": "6f1c...-uuid", "kind": "weekly_plan", "version": 1,
            "created_at": "2026-12-24T10:00:00Z", "data": { ... } } }
```

`id` is a UUID generated by the ai-server (never by the model); it is the idempotency key of the card's action.
`version` is per kind; the browser renders `version <= supported`, otherwise the fallback (rule 5).

### 3.3 Kinds in v1

All text fields are plain text (no markdown, no HTML), length-limited (3.4). Dates are ISO 8601; durations in
seconds, distances in metres, loads in kg (the set model of the [exercise catalog](exercise-catalog.md) 2.5).

| `kind` | `data` | Actions |
|---|---|---|
| `chart` | `chart_id` (enum below), `title`, `alt` (a sentence that states the finding, used as the accessible name), `period_days`, `as_of`, `unit?`, `metric?`, `points`/`series` with **the same shape the analytics endpoint returns** for that chart | none in v1 |
| `weekly_plan` | `title`, `notes?`, `days[1..7]`: `{label?, date, start_time, end_time, title, exercises[1..12]: {exercise_id, name, muscle?, sets[1..10]: {reps?, weight_kg?, duration_s?, distance_m?}}}`, `tracking_type` per exercise | **Add to my plan**, **Edit**, **Discard** (3.5) |
| `pr` | `exercise_id`, `name`, `metric`, `value`, `unit`, `achieved_at`, `previous?: {value, achieved_at}` | none |
| `workout_summary` | `workout_id`, `title`, `date`, `duration_min?`, `exercises[]: {name, sets_text, is_pr}`, `volume_kg?` | **Open workout** (navigates, read-only) |
| `quick_replies` | `items[1..4]: {label (<= 40 chars), message (<= 200 chars)}` | click sends `message` as a normal user message |

`chart_id` and its data (each reuses an existing analytics component, 6.3):

| `chart_id` | Source endpoint | Data | Component |
|---|---|---|---|
| `weight_progress` | `GET /analytics/weight-progress` | `WeightProgressPoint[]` (`date, value, metric, unit`) | `WeightProgressChart` (extracted from `WeightProgressCard`) |
| `volume_trend` | `GET /analytics/volume-trend` | `VolumeTrendPoint[]` (`volume_kind` kept) | `VolumeTrendChart` |
| `muscle_balance` | `GET /analytics/muscle-balance` | `MuscleBalancePoint[]` | `MuscleBalanceChart` |
| `workout_frequency` | `GET /analytics/workout-frequency` | `WorkoutFrequencyPoint[]` | `WorkoutFrequencyChart` |
| `session_duration` | `GET /analytics/session-durations` | `SessionDuration[]` | `DurationHistogram` |
| `sleep` | `GET /health/sleep` | `{date, duration_min, efficiency?}[]` | **new** `SleepChart` (the only chart without an existing component) |

Adding a chart later = one enum value, one data schema, one component. No generic "series" format: it would
duplicate the analytics components and lose their chart-specific rules (`volume_kind`, units per metric).

### 3.4 Validation and limits (server **and** browser)

| Rule | Limit |
|---|---|
| Schema | Pydantic discriminated union on `kind` in `ai-server/cards.py` (`extra="forbid"`); TypeScript runtime guard per kind in `src/components/chat/cards/cardSchema.ts` (the project already guards payloads this way, `workout.ts`). |
| Size | Card JSON <= 16 KB; <= 4 cards per turn; chart points <= 400; plan <= 7 days x 12 exercises x 10 sets; strings <= 200 chars (`notes` <= 500). |
| Content | Plain text only, rendered as React text nodes; never `dangerouslySetInnerHTML`, never markdown inside a card, no URLs and no images in card data. Ids must be UUIDs. |
| Failure | A card that fails validation is **dropped** (logged with the tool name, no payload); the tool result the model sees says `card_shown: false` so it answers in text. |

### 3.5 Card actions (rule 1)

Actions run **in the browser**, with the user's JWT, on a click. The model and the ai-server are not involved.

| Action | What it does | Calls |
|---|---|---|
| **Add to my plan** | Creates the plan's workouts in one atomic request, idempotent on the card id. | `POST /workouts/plans` (new, 4.1) on `gymhub-backend` |
| **Edit** | v1: fills the chat input with a prefix ("Change the plan: ") so the model proposes a **new** card; the old one is marked *superseded* in the browser. (Inline editing is a v2 option, question 3.) | none |
| **Discard** | Hides the card's buttons in the browser; nothing is written. Persisting "discarded" is not needed in v1. | none |
| **Open workout** | Navigates to the existing workout screen. | none (read) |

**Lifecycle of the action** (`useCardAction`, one hook for every action): `idle` -> `loading` (button disabled,
spinner, `aria-busy`) -> `success` (card shows "Added: 4 workouts" with the dates and, if the user has a
Calendar, "synced to Google Calendar" or "could not sync, retry from the calendar") or `error` (message from the
backend `detail`, **Retry** keeps the same idempotency key). A second click while `loading` or after `success`
does nothing; across tabs and reloads the backend answers the same result (4.1).

**Which write tools this replaces.** The textual-confirmation flow ("I will create this, do you confirm?")
exists today for the writes below. In v1 only the planning case moves to a card; the rest stay as they are and
become a generic `confirm_action` card in a later phase (not v1):

| Write tool | v1 | Later |
|---|---|---|
| `create_workout` (planning a future workout or a week) | **Replaced by `propose_weekly_plan` + card.** The prompt stops telling the model to ask for confirmation before proposing; it keeps `create_workout` only for "log what I already did". | `workout_draft` card for logging a done workout |
| `add_set_to_workout` | Unchanged | folds into the draft card |
| `log_weight`, `delete_weight_log`, `request_exercise`, `sync_pending_cardio`, `sync_health_to_workout`, `save_memory` | Unchanged (text confirmation where ambiguous) | `confirm_action` card |

## 4. Backend (`gymhub-backend`)

### 4.1 `POST /workouts/plans`

```
POST /workouts/plans         (JWT of the user)
{ "card_id": "uuid", "workouts": [ WorkoutCreate, ... ] }     # 1..14, each is today's WorkoutCreate, is_completed=false
-> 200 { "card_id", "replayed": false, "workouts": [Workout, ...],
         "calendar": { "synced": 4, "failed": 0, "connected": true } }
```

- **Atomic**: every workout and set is validated first (`build_set_rows`, tracking-type checks, as in
  `POST /workouts`); any failure answers 422 naming the workout and set, and **nothing is written**.
- **Idempotent**: new table `plan_applications(card_id PK, user_id FK, workout_ids JSON, created_at)` with a
  unique `(user_id, card_id)`. A repeated `card_id` returns the stored result with `replayed: true` (200), never
  a second set of workouts. `card_id` of another user is simply "not applied" for this one.
- **Calendar**: after the commit, the same `update_google_calendar_event` as `POST /workouts`, per workout; a
  Calendar failure does **not** undo the workouts, it is reported in `calendar.failed` (best effort, as today).
- A user without a selected Calendar still gets the workouts (`calendar.connected: false`), see question 2.
- Why not N calls to `POST /workouts` from the browser: no idempotency and no atomicity, so a lost response or a
  double click duplicates workouts and Calendar events. Rejected.

### 4.2 Cards in the history

- `chat_messages.cards` (JSON, nullable) per **assistant** row, up to 4 cards (<= 16 KB each). `ChatMessageCreate`
  gains `cards: list[dict] | None` (validated by size only: the card schema belongs to the ai-server, which is
  the only writer; the backend must not trust it, so it stores and returns it as opaque data). `content` may be a
  short fallback sentence when the answer has cards but no text (it must keep `min_length=1`).
- `GET /assistant/history` returns `{role, content, cards?}`; for each `weekly_plan` card it adds
  `state: {applied: true, workout_ids, applied_at}` read from `plan_applications` in **one query**. That is the
  stale state of rule 4, computed by the service that owns both tables.
- New column through `_COLUMN_MIGRATIONS` (nullable, no backfill) and a new table through `create_all`, per the
  migration rules of [exercise-catalog.md 3.0](exercise-catalog.md#30-migration-mechanism-every-phase).
- `DELETE /assistant/history` also drops the cards; `plan_applications` is kept (it is the idempotency record,
  not chat content).

## 5. AI server and MCP (`gymhub-ai`)

### 5.1 Tool result -> card event

New tools return a **card envelope** instead of a plain dict:

```json
{ "summary": "Bench press, last 90 days: 12 sessions, from 70 kg to 85 kg (+21%).",
  "card": { "kind": "chart", "version": 1, "data": { ... } } }
```

`chat.py` (via a new `card_events.py`, to keep `_generate` small) does, per tool result:

1. Parse `content[0].text` as JSON; if it is an object with a `card` key -> validate with `cards.validate(card)`.
2. **Valid**: assign `id` (uuid4), append to the turn's `cards`, yield `{"type":"card","card":...}`. The
   `FunctionResponse` the model gets is `{"summary": ..., "card_shown": true, "card_kind": "chart"}`: the
   payload is **not** sent back (saves tokens and the model cannot "improve" the numbers), and the prompt says
   the card is already on screen, so the text must comment it in one or two sentences, not repeat it.
3. **Invalid or oversized**: drop it, log `tool + validation error`, give the model `{"summary", "card_shown": false}`.
4. Before each tool call, yield `{"type":"status","code":...}` from a static map `tool name -> code`.
5. When the answer round is saved (`save_msg`), send `cards` with it, so the stored message is
   `{role:"assistant", content: text, cards:[...]}`. If the model ends without text, `content` = the first
   card's `summary` (never empty).

`summary` is text for the model and for the history fallback; it is **not** rendered in the card.

### 5.2 Tools (v1) in `gymhub-mcp`

New module `card_tools.py` (read-only, no `POST`/`PUT`/`DELETE` anywhere in it), registered in `server.py`. They
reuse the helpers the read tools already use (`resolve_exercise`, `bounded_days`, `backend_client`).

| Tool | Inputs | Output (`card.data`, `summary`) | Calls |
|---|---|---|---|
| `show_chart` | `chart_id` (enum), `exercise_name?` (only `weight_progress`), `days` (1..365, via `bounded_days`) | `chart` card of that `chart_id`; `summary` carries min/max/first/last/trend so the model can comment | the analytics endpoint of the table in 3.3 (`GET`) |
| `propose_weekly_plan` | `title`, `start_date` (Monday, ISO), `days[1..7]: {weekday 0-6, start_time, duration_min, title, exercises[]: {exercise_name, sets[]}}`, `notes?` | `weekly_plan` card with **resolved** `exercise_id`/`name`/`tracking_type`, concrete `date`/`start_time`/`end_time` per day; `summary` lists what the card contains | `GET /exercises/search` (name resolution, as `create_workout` does), **never** a write |
| `show_pr` | `exercise_name` | `pr` card (value, unit, date, previous) | `GET /analytics/max-lifts` |
| `show_workout_summary` | `workout_id` or `last: true` | `workout_summary` card | `GET /workouts/{id}` |
| `suggest_replies` | `items[1..4]: {label, message}` | `quick_replies` card | none |

`propose_weekly_plan` is the only tool whose card content comes from the model, so it is the strict one:
ambiguous or unknown exercise -> `{"error": ..., "candidates": [...]}` and **no card** (the model asks, as
`create_workout` does today); every set goes through the same `build_set` / `check_for_type` as `create_workout`;
past dates, more than 7 days, more than 12 exercises -> error; the model never sends ids. The system prompt gets
three rules: use `propose_weekly_plan` for plans and **do not ask for textual confirmation**; use `show_chart`
instead of describing numbers a chart shows better; offer `suggest_replies` only when a next step is natural.

### 5.3 Rollout switch

`CHAT_CARDS_ENABLED` (ai-server, default off until the frontend ships). Off: the five tools are not listed to the
model and no `card`/`status` event is emitted; the chat behaves as today. This is the rollback of the whole
feature without a redeploy of the frontend or the backend.

## 6. Frontend (`gymhub-frontend`)

### 6.1 Structure

```
src/components/chat/
  cards/
    cardSchema.ts          # runtime guard + types per kind/version (3.4)
    CardRenderer.tsx       # registry kind -> component; unknown kind/version -> CardFallback
    CardShell.tsx          # frame: title, aria group, 4 states, action row
    ChartCard.tsx          # chart_id -> analytics component, lazy-loaded
    WeeklyPlanCard.tsx     # days accordion + actions
    PrCard.tsx  WorkoutSummaryCard.tsx  QuickReplies.tsx  CardFallback.tsx
    useCardAction.ts       # idle/loading/success/error + retry with the same key (3.5)
  ChatPanel.tsx            # shrinks: message list and input move to MessageList.tsx / ChatInput.tsx
```

`ChatMessage` gains `cards?: ChatCard[]`; `ChatEventType` gains `"card" | "status"`; `getHistory` returns the
cards with their `state`; `streamChat` yields `card` events through the same guard (an invalid card is skipped,
never thrown). `workoutService.applyPlan(cardId, workouts)` calls `POST /workouts/plans`.

### 6.2 Components and the four states

| Component | loading | success | empty | error |
|---|---|---|---|---|
| `ChartCard` | skeleton of the chart's final height (while the lazy `recharts` chunk loads) | the analytics component in a compact variant | "No data in this period" (zero points) | chunk failed: message + retry |
| `WeeklyPlanCard` | none (data is in the card) | days list; after the action: added state | n/a (the server never sends a plan without exercises) | action error with retry (3.5) |
| `PrCard`, `WorkoutSummaryCard` | none | content | n/a | n/a |
| `QuickReplies` | none | chips | n/a | n/a |

Card **data** never loads inside the card (rule 2), so the only `loading` of a card is the lazy chunk; the
**action** has its own four states. `recharts` is loaded with `React.lazy` so the chat does not add the chart
library to the main bundle for users who never see a chart.

### 6.3 Reuse of the analytics charts

`VolumeTrendChart`, `MuscleBalanceChart`, `WorkoutFrequencyChart` and `DurationHistogram` already take
`data` and `loading`: they get a `compact` prop (height `CHART_HEIGHTS` smaller, no outer card chrome) and
nothing else. `WeightProgressCard` is split: `WeightProgressChart` (presentational, new) and the existing card
that keeps the dropdown, period selector and fetch. `SleepChart` is the only new chart. The analytics page keeps
working with the same props.

### 6.4 Stale cards (rule 4)

| Card | When it is stale | Behaviour |
|---|---|---|
| `weekly_plan`, already applied | `state.applied` from the history, or the action succeeded in this session | "Added on <date>" with the workouts' dates; buttons gone. |
| `weekly_plan`, dates passed | Any `date` before today when the user opens or clicks | **Add** disabled with "These dates have passed"; the only action is **Edit** (asks the model for a new week). The card is never silently shifted. |
| `weekly_plan`, exercise gone or renamed | The backend answers 422 | Error state with the backend message; the plan is not partially created (4.1). |
| `weekly_plan`, superseded | The user asked for a change and a newer plan card exists | Collapsed to its title with "Replaced by a newer plan". |
| `chart`, `pr`, `workout_summary` | Always a snapshot | Shows `as_of`; no refresh in v1. |
| `quick_replies` | A newer message exists | Not rendered (chips only on the last assistant message). |
| Unknown `kind` / newer `version` | An older client | `CardFallback`: "This content needs an updated app" + the message text. |

### 6.5 i18n, accessibility, mobile

- **i18n**: cards carry data and enum codes; every label ("Add to my plan", "Added", "Retry", day names, status
  lines) comes from `es.ts`/`en.ts` (about 40 keys per language) and must pass `noHardcodedText.test.ts`.
  Dates and numbers go through `useT().number/format`. Exercise and muscle names come in the user's language from
  the backend (`lang`, as the catalog tools do); the text the model writes (`title`, `notes`) is in the user's
  profile locale (already enforced by the system prompt).
- **Accessibility**: each card is `role="group"` with `aria-label` = title; a chart's `alt` is its accessible
  name and a "View as table" toggle shows the same numbers; the SVG is `aria-hidden`; colour is never the only
  channel (series differ also by marker/dash, per `data-analysis-design-principles.md`); action buttons are real
  `<button>`s, `aria-busy` while loading, and the result is announced in an `aria-live="polite"` region; focus
  stays on the card's action after the state change; `prefers-reduced-motion` disables the appear animation;
  contrast checked against the dark background.
- **Mobile**: cards use the full width of the message column (bubbles stay at 80%); targets >= 44 px; the plan
  days collapse to an accordion with the first day open; charts have a fixed height (180 px) and no horizontal
  scroll; the action row sticks to the card bottom, never to the viewport.

### 6.6 Visual refresh of the chat

Independent of cards, shipped first (3a). Same Tailwind tokens and components, no new design system:

| Area | Today | Change |
|---|---|---|
| Bubbles | One style, `max-w-[80%]`, no grouping | Consecutive messages of the same role grouped (tight spacing, one tail), assistant avatar (the existing Sparkles mark) once per group, softer contrast between the two roles. |
| Markdown | Tables, `p`, `strong`, `code` styled | Add lists, headings, blockquote, links (open in a new tab with `rel="noopener noreferrer"`), fenced code with horizontal scroll; still no raw HTML. |
| Thinking | Three dots, same for everything | Labelled by the `status` event ("Reading your last 90 days..."), dots as fallback; the streaming cursor stays. |
| Empty state | Icon, hint, static example prompts | Greeting with the user's name; example prompts reused as chips; a one-line description of what the chat can show (charts, plans). |
| Suggestions | None | `quick_replies` chips under the last assistant message. |
| Errors | Red bubble | Same bubble plus a **Retry** button that resends the last user message (the server already counts it, see question 4). |
| Layout | `ChatPanel.tsx` 591 lines | Split into `MessageList`, `ChatInput`, `ChatHeader`; behaviour tests stay green. |

## 7. Security

- **The model cannot write through a card**: `card_tools.py` has no write call (tested, section 8); the only
  write path is the browser calling the backend with the user's JWT on a click, and the backend re-validates the
  body like any `POST /workouts`.
- **Schema validation at both ends** (3.4); unknown fields rejected; card data treated as untrusted even though
  the ai-server produced it, because part of it (plan names, notes) is model text and part (exercise names) may
  come from user-submitted catalog entries.
- **No HTML from the model**: text nodes only; markdown only in the assistant bubble, as today; no URLs or images
  in card data. A prompt-injected tool result can at most produce a card the user can ignore.
- **Idempotency and isolation**: `(user_id, card_id)` unique; a card id from another user's chat is just
  unknown; replays never create data.
- **Limits** protect the stream and the history (16 KB per card, 4 per turn, 400 points).
- **Logs** never contain card payloads (they hold training and health data), only kind, tool and size.
- **Rate limit** unchanged: every user message, including a quick reply, is counted by the existing mechanism;
  card actions are normal backend calls and are not counted.

## 8. Testing (behaviour first, per layer)

| Layer | Tests, written before the code |
|---|---|
| `gymhub-backend` | `POST /workouts/plans`: creates all workouts and sets; **replay returns the same ids with `replayed: true` and creates nothing**; one bad set rolls back the whole request (422 names workout and set); 14+ workouts rejected; unauthenticated 401; another user's `card_id` does not replay; Calendar failure keeps the workouts and reports `failed`; no-Calendar user still creates. History: card round-trip (stored opaque, returned identical), `state.applied` after an apply, cards dropped on `DELETE /assistant/history`, oversized cards rejected, old rows without `cards` still read. |
| `gymhub-mcp` | Per tool, against the contract-checked `FakeBackend`: `show_chart` shape per `chart_id` matches the endpoint response and the card schema; `propose_weekly_plan` resolves names, returns candidates on ambiguity with **no card**, rejects a set that does not fit the tracking type and past dates, and **makes zero non-GET calls** (asserted on the fake); `suggest_replies` limits. Every tool is in the `server.py` wrapper/arguments AST guard. |
| `ai-server` | Schema tests (valid, wrong kind, extra field, oversize, too many items). Stream tests with a fake MCP: a tool returning a card yields `status` -> `card` -> `text` -> `done` in order; the model's `FunctionResponse` has `card_shown: true` and **no payload**; an invalid card is dropped and the model is told; the assistant message is saved with its cards; no text -> fallback `content`; `CHAT_CARDS_ENABLED=false` lists no card tool and emits no `card`/`status`; the history sent to the model contains text only. |
| `gymhub-frontend` | `streamChat`: parses `card`/`status`, skips an invalid card without throwing, still ends on `done`. `getHistory` returns cards and `state`. Per card (RTL): the four states; a chart renders the right `chart_id` component from fixture data; the plan card shows days, **Add** calls `applyPlan` once with the card id (double click = one request), shows success with Calendar info, shows the error and **Retry reuses the same card id**, shows "Added" from `state.applied` after a reload, disables **Add** when dates passed, collapses when superseded; unknown kind and newer version render the fallback with the message text; quick replies send the message and disappear. Accessibility: roles, names, `aria-live`, keyboard order. i18n: every key in both bundles, `noHardcodedText` green, a locale switch changes the labels. |
| Cross-repo | One manual smoke on staging per phase (checklist in the PR): ask for a progress chart, ask for a week, add it twice (second click and a second tab), reload, open it from an old client build. |

## 9. Phases

Each phase is releasable on its own and leaves the app working if the next never ships. One repository per PR,
**tests first**, about 400 changed lines per PR as a planning heuristic.

| Phase | PR | Repo | Content |
|---|---|---|---|
| **1. Visual refresh** (no protocol) | 1a | frontend | Split `ChatPanel` into `MessageList`, `ChatInput`, `ChatHeader` with the existing tests green; bubbles, markdown additions, empty state, retry button (6.6). |
| **2. Protocol and stored cards** | 2a | backend | `chat_messages.cards`, history read/write with size limits, `DELETE` clears cards (4.2, without `state`). |
| | 2b | ai-server | `cards.py` schemas, `card_events.py`, `card`/`status` events, saving cards with the message, `CHAT_CARDS_ENABLED` (5.1, 5.3). No tool yet. |
| | 2c | frontend | `cardSchema.ts`, `CardRenderer`, `CardShell`, `CardFallback`, `streamChat`/`getHistory` support, `status` labels. Renders only the fallback until a kind exists. |
| **3. Charts** | 3a | frontend | `compact` props, `WeightProgressChart` extraction, `SleepChart`, `ChartCard` lazy (6.2, 6.3). |
| | 3b | gymhub-mcp + ai-server | `card_tools.show_chart` and the prompt rule; turn the switch on in staging. |
| **4. Weekly plan** | 4a | backend | `POST /workouts/plans`, `plan_applications`, `state` in history (4.1, 4.2). Check which analytics ignore planned sets. |
| | 4b | gymhub-mcp + ai-server | `propose_weekly_plan` and the prompt rules (no textual confirmation; `create_workout` only for done workouts). |
| | 4c | frontend | `WeeklyPlanCard`, `useCardAction`, `workoutService.applyPlan`, stale states (3.5, 6.4). |
| **5. Small cards** | 5a | gymhub-mcp + ai-server | `show_pr`, `show_workout_summary`, `suggest_replies`. |
| | 5b | frontend | `PrCard`, `WorkoutSummaryCard`, `QuickReplies`. |

Order constraints: 2a before 2b before the first card reaches production; 2c before the switch is on; 4a before
4c; 4b/4c can merge in either order because the tool stays off until the card exists (the switch). Rollback: the
switch off (5.3) removes the feature at runtime; each phase's frontend redeploy restores the previous UI; the
backend changes are additive (a nullable column, a new table, a new endpoint).

## 10. Open questions for the owner (at most 5)

1. **Is a "plan" just a set of future workouts, or do you want a plan entity** (name, weeks, progress, "week 2
   of 4")? This spec assumes workouts only (planned sets, `is_completed = false`), because that is what the
   Calendar and the app understand today; an entity would add a table and a screen.
2. **What should the button say and do for users without Google Calendar?** The spec says **Add to my plan** and
   creates the workouts in GymHub, syncing to Calendar only if connected. "Add to calendar" would be wrong for
   those users; do you want them to be able to add plans at all?
3. **Edit before adding: chat or inline?** v1 proposes that **Edit** asks the model for a new card ("Change
   Tuesday to legs"). Inline editing (remove an exercise, change a weight, move a day) is better but about a
   third more frontend work.
4. **Do quick replies and the Retry button count against the chat limit?** Today every message does. Counting
   them is simplest and fair; not counting them needs a way to tell them apart on the server.
5. **How long should cards live in the history?** The history keeps the last 10 messages, so cards disappear with
   them (and a cleared chat removes them). Is that enough, or should plans the user has not added yet be kept
   longer than the chat?

## 11. Out of scope for v1

Editing inline, `confirm_action` and `workout_draft` cards (the other write tools), refreshing a chart in
place, images or exercise media in cards, voice, sharing a card, push notifications for a planned workout, a
plan entity (question 1), changing the model or the provider.

## 12. Sources

Code read on `origin/main` (2026-12-24): `gymhub-ai` `ai-server/chat.py`, `chat_context.py`, `chat_prompt.py`,
`mcp_bridge.py`, `gymhub-mcp/server.py`, `read_tools.py`, `insight_tools.py`, `write_tools.py`;
`gymhub-frontend` `src/services/chat.ts`, `src/services/workout.ts`, `src/services/analytics.ts`,
`src/components/chat/ChatPanel.tsx`, `src/components/analytics/*`, `docs/UI/states-principles.md`;
`gymhub-backend` `app/routers/assistant.py`, `app/routers/workouts.py`, `app/workouts/service.py`,
`app/schemas.py`, `app/models.py`, `app/config.py`, `app/main.py`. Related specs:
[exercise-catalog.md](exercise-catalog.md) (set model, migration rules), [feature-ai-chatbot.md](feature-ai-chatbot.md)
(original chat design, historical).
