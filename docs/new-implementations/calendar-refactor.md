# Calendar refactor: audit and 14-PR plan

**Status:** in progress. PRs 1-6, 9 and 13 are merged, and PR 12 except removing the debug route
([backend#110](https://github.com/gymhub-org/gymhub-backend/issues/110)). The rest is tracked in
[frontend#98](https://github.com/gymhub-org/gymhub-frontend/issues/98).
**Proposed release:** v1.4.0 (minor: PRs 6, 7 and 12 are a significant refactor under the versioning rule).
**Needs the owner's OK:** removing the debug route `GET /workouts/test-parse` (PR 12).

Audit made on 2026-12-24, read-only, from `origin/main` (frontend `a164766`, backend `413c944`). Line
references point to those commits and may have moved since. Scheduled after the v1.3.1 catalog recovery,
the performance work and the localized-names fixes.

## 1. Must-fix first

These are bugs the owner can see today. They open the plan (PRs 1 to 5):

1. **Strength sessions are shown as cardio.** `isCardioWorkout` in frontend `src/components/calendar/helpers.ts`
   (lines 43-50) treats anything except `"weights"` or `"walk"` as cardio. The backend stores `"Unknown"` for
   weights workouts (`calendar_import/health.py:32,41`) and Google Health names come from `displayName` or a
   title-cased `exerciseType` (`health/google_health.py:130`), for example "Strength Training". Result: a
   lightning bolt in the grid (`WorkoutIndicator.tsx:18`), `CardioBody` in the detail
   (`DayDetailModal.tsx:243`) and no edit pencil (`DayDetailModal.tsx:168`). **Fix: the backend exposes a
   `kind`** (`strength | cardio | planned`) and the frontend stops guessing from the name.
2. **Silent errors when saving or editing times.** `handleUpdateTime` (`Calendar.tsx:118-133`) has no
   try/catch and `useTimeEdit.save` only has `finally`: a rejection gives no toast and an unhandled promise.
   There is no check that the end is after the start, nothing for sessions that cross midnight, and the
   update resends every set just to change two timestamps. `enterEditMode` (`useWorkoutEdit.ts:75-79`) has no
   error handling either: if `getExercises` fails, edit mode never opens and nothing is said.
3. **The edit draft is padded with the whole muscle catalog.** `useWorkoutEdit.ts:97-113` adds an empty row for
   every catalog exercise of each muscle in the workout. That fit the old per-user list; with the global
   catalog a muscle has dozens of exercises and the list floods.
4. **Sync toasts show backend text.** The create-missing message is hardcoded in Spanish
   (`routers/workout_health_sync.py:394-397`), `useCalendarSync.ts:122-133` toasts the backend `message` as is,
   and the sync-all message is English only (`routers/workouts.py:567-573`). The toast must be built on the
   client from counts (`synced`, `created`, `not_found`) with i18n keys.
5. **Weekly titles in English against canonical muscle names.** `buildWeeklyEvents`
   (`eventBuilders.ts:103-109`) uses the translated label, so English produces "Back - Biceps", while the
   import matches canonical (Spanish, lowercase) muscle names (`calendar_utils.py:59-66`). Events are created
   with `exercise_sets: []` (`Calendar.tsx:104`), so the planned muscles survive only in the title.
   **To verify** that English weekly titles really fail to re-import.

Other findings, lower in the order:

- **A deleted workout may come back:** `routers/workouts.py:356-379` deletes the DB row even when deleting
  the Google event fails, so the next full sync could import it again. To verify against
  `calendar_import/prune.py` and `event.py`.
- **The whole history loads on every month change** (`useCalendarWorkouts.ts:17`, `Calendar.tsx:81-83`),
  although `GET /workouts` already takes `start_date` and `end_date`.

## 2. Code findings

- **God files (lines).** Frontend: `DayDetailModal.tsx` 404, `WorkoutBodies.tsx` 333, `CreateEventModal.tsx`
  249 (10 pieces of form state), `EditBody.tsx` 206, `Calendar.tsx` 195, `useCalendarSync.ts` 174 (with
  `console.log` calls). Backend: `routers/workouts.py` 718 (Google delete inline, reformat loop and sync
  orchestration in the router), `workout_health_sync.py` 580, `calendar_utils.py` 427.
- **Duplicated logic.** `daysFromNow` and the default event time exist twice (`helpers.ts` and
  `eventBuilders.ts`); the "workouts of a day" filter is done in `Calendar.tsx` and `CalendarGrid.tsx`; the
  mode-switcher and footer button styles are copy-pasted; delete confirmation is custom while the rest of the
  app uses `ui/ConfirmButton`. Backend: three `joinedload` chains copied and the `UserTokens` lookup repeated
  in about six handlers.
- **Logic that belongs in hooks or domain utilities:** the grid days (`buildMonthGrid`), one
  `classifyWorkout(w)` instead of `isFuture`/`isCardioWorkout`/`hasSets` spread over three components, one
  `toBackendIso(date, "HH:mm")`, and a `useWorkoutMutations` for CRUD and toasts.
- **Still on the old model.** `groupWorkoutSets` defaults `t` to `translateEs` and groups by display name
  (two catalog exercises with the same localized name would merge; it should key on `exercise_id` and
  `muscle.id`); it skips sets without `exercise.name`. `FutureBody` shows only the first set. Planned events
  carry no muscle ids. `CardioBody` shows the raw provider `activity_name` and hardcodes "kcal", "bpm" and
  "km". Times are formatted without the locale. The week is hardcoded Monday-first. The weekly split is
  hardcoded muscle combinations with no forearms, adductors or abductors. The backend keeps `fitbit_data`,
  `fitbit_log_id` and `[Fitbit]` markers.
- **Dead or debug code:** `GET /workouts/test-parse` (`routers/workouts.py:386-450`), the `muscleExercises`
  export of `useWorkoutEdit`, `useCalendarModals`, the pass-through `refreshAll`, the unused second argument
  of `onDayClick`, and a `GET /sync-all` that changes state (should be a POST).
- **Missing tests:** `groupWorkoutSets` and the classification (the bug above), `useTimeEdit` (end before
  start, midnight, failure), time-save and delete failure toasts, `buildMonthGrid`, `WorkoutIndicator`,
  `useCardioSync` (a sync error shows the load error), mixed tracking types in `EditBody`, the month range
  fetch and the backend weekly-title round trip.

## 3. UI/UX findings

**Must-fix**

- Strength sessions appear as cardio and cannot be edited (finding 1).
- Unreadable sizes and contrast: weekday header 7 px, day number 10 px, legend 9 px, footer and badges 8 px
  on near-black (below WCAG AA), days outside the month at `opacity-10`.
- A day cell shows only anonymous dots: no title, muscle or count even on desktop; mobile cells are about
  30 px high, under the 44 px touch target.
- Empty days are dead: you cannot tap a day to plan a session, and the create flow defaults to tomorrow.
- Several workouts on one day share one header; pencil, clock and trash are repeated with no hint of which
  workout each acts on, and the title shows only the first workout.
- Keyboard and screen readers: `WheelPicker` has no role, ARIA or key handlers (time editing is impossible by
  keyboard); the upload button has no `aria-label`; muscle toggles and the mode switch have no
  `aria-pressed` or radio semantics; the date picker's label hides the chosen date.
- Errors are silent in time save and edit-mode load.

**Should-fix**

- Day detail: opening a future day auto-enters time edit, cancelling closes the modal and saving closes it
  too; planned sessions cannot get exercises (the pencil is hidden); delete uses a custom footer.
- Create flow: sessions are a fixed 1 h, the weekly split ignores end times, presets are not editable, no
  preview of the week and no warning for days that already have workouts; the muscle list loads as plain
  text.
- Sync feedback: the phase line is 9 px and hidden in the header, toasts use backend text, partial success
  shows only the primary diagnostic, no "last synced", no hint of what is connected.
- Empty and loading states: 42 skeletons instead of the real layout, no hint on an empty month, no
  `aria-busy`.
- A "DB" source badge is always shown and means nothing to users; three modal shells with different radii,
  backdrops and paddings.

**Nice to have:** a week or agenda view on mobile, a toggleable legend, `weekStartsOn` from the locale, swipe
between months, health data (kcal, heart rate) as a small badge in desktop cells, `prefers-reduced-motion`
for the hover scale.

## 4. Target structure

```
src/features/calendar/
  CalendarPage.tsx             container: wires hooks to views (route re-export kept)
  domain/
    monthGrid.ts               buildMonthGrid, groupByDay
    classifyWorkout.ts         planned | strength | cardio, from the backend `kind`
    groupSets.ts               grouping keyed by ids
    eventPlan.ts               single/weekly builders, split presets with muscle ids
    time.ts                    toBackendIso, validateRange, daysFromNow (dedupe)
  api/
    useMonthWorkouts.ts        range fetch, stale-response guard, locale refetch
    useWorkoutMutations.ts     create / update time / delete / save sets + toasts + error paths
    useCalendarSync.ts         orchestration only; message built from counts via i18n
    useCardioUpload.ts
  components/
    header/    CalendarToolbar, SyncStatus
    grid/      MonthGrid, DayCell, SessionChip, CalendarLegend
    day/       DayDetailModal (shell + list), SessionCard, views/{Strength,Cardio,Planned}View,
               health/{HealthStats,ZonesBar,RouteMap}, edit/{SetsEditor,DraftSetRow},
               time/{TimeRangeEditor,TimeWheel}
    create/    CreateSessionModal, SingleSessionForm, WeeklySplitForm, MuscleChips, DateField
    cardio/    CardioUploadModal, CardioPendingList
```

`helpers.ts` is split into `domain/*`; `WorkoutBodies.tsx` into `views/*` and `health/*`;
`DayDetailModal.tsx` into the shell, `SessionCard`, `time/*` and `edit/*`. `useCalendarModals`,
`useDeleteConfirmation` (replaced by `ConfirmButton`) and `ModalFooter` (replaced by a shared
`ui/ModalActions`) are deleted.

Backend: a new `app/calendar_sync/` use case (the sync-all body out of the router), Google delete in
`services/google_calendar.delete_event`, reformat in `services/calendar_rewrite.py`, and `fitbit_data`
renamed to `health_data` at the ORM attribute level, keeping the column names.

## 5. PR plan

Fourteen small PRs, in this order, each with tests written first.

| # | PR | Scope |
|---|---|---|
| 1 | `fix(calendar): strength sessions misclassified as cardio` | Backend adds `kind` to `schemas.Workout` (computed from sets and health) with a test; frontend `classifyWorkout.ts` replaces `isCardioWorkout`, tested for "Unknown", "Strength Training", planned and no-health cases. |
| 2 | `fix(calendar): error paths for time save and edit load` | Frontend only. try/catch with toasts, end after start validation; tests for the time-save rejection (modal stays open) and the `getExercises` failure. |
| 3 | `perf(calendar): fetch the visible grid range only` | Frontend only (the API exists). `useMonthWorkouts(gridStart, gridEnd)`, `buildMonthGrid`, `groupByDay`; tests for the params per month and for dropping a stale response. |
| 4 | `fix(calendar): localized sync summary` | Backend returns counts only (no fixed text); frontend builds the toast with i18n keys; drop the `console.log`s. Tests on both sides. |
| 5 | `fix(calendar): edit draft shows only the workout's exercises` | Frontend only. Remove the catalog padding (adding goes through `ExerciseSearch`), drop `muscleExercises`; test: the draft equals the stored sets. |
| 6 | `refactor(calendar): domain extraction and dedupe` | Frontend only. `domain/{groupSets,time,eventPlan}.ts`, no duplicated `daysFromNow` or default times, grouping by ids, no `translateEs` default, files move under `features/calendar`. |
| 7 | `refactor(calendar): split DayDetailModal into SessionCard and views` | Frontend only. Per-workout header and actions, `ConfirmButton` for delete, no auto time-edit on open, no "DB" badge; multi-workout test. |
| 8 | `feat(calendar): accessible time range editor` | Frontend only. Native `<input type="time">` or a wheel with `role="spinbutton"` and arrow keys; tests for keyboard changes, validation and midnight spans. |
| 9 | `feat(calendar): PATCH time-only update` | Backend adds `PATCH /workouts/{id}` for start and end with Google write-back; the frontend switches to it. |
| 10 | `style(calendar): readable grid and day cells` | Frontend only. 11-12 px minimum text, AA contrast, visible outside-month days, 44 px mobile targets, title and kind chip in desktop cells, empty days open the create flow prefilled. |
| 11 | `feat(calendar): weekly split with muscle ids` | Backend and frontend. Presets reference muscle ids and include forearms, adductors and abductors; canonical titles (or attach the planned muscles so import does not depend on the title); a user-set end time; weekly-title round-trip test. |
| 12 | `refactor(backend): split routers/workouts.py` | Backend only. Sync-all into `app/calendar_sync`, Google delete into `google_calendar.py` (resolves the "deleted workout comes back" question), reformat into `calendar_rewrite.py`; **remove `/test-parse` (needs the owner's OK)**; sync-all becomes a POST with a matching frontend PR. |
| 13 | `refactor(backend): rename fitbit_data to health_data` | Backend only. ORM attribute and `fitbit_log_id` to `provider_log_id` via a column alias, no data migration; keep reading `[Fitbit]` markers, write `[Health]`; the parser accepts both. |
| 14 | `style(calendar): unified modal shells, sync status, empty and loading states` | Frontend only. Shared `ui/ModalActions`, "last synced" line, empty-month call to action, `aria-busy`. |

PRs 6, 7 and 12 are the significant refactor that makes this a minor version (v1.4.0).

## 6. Open decisions for the owner

1. **Go:** start the plan? (Nothing starts without it.)
2. **Version:** v1.4.0, as the refactor is large.
3. **`GET /workouts/test-parse`:** OK to remove it in PR 12?
