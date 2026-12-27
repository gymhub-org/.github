# Migration: Fitbit Web API → Google Health API

> **Done.** Units 0-8 shipped in v1.1.0 and the legacy Fitbit code was removed in v1.2.0. This spec
> is kept as a historical record; unit 9 remains an optional idea.

Google turned off the legacy Fitbit Web API and its OAuth endpoints on 2026-11-02, so the Fitbit sync
no longer works. This spec replaces it with the Google Health API behind a provider-neutral interface.
For the TFG it is presented as **adaptive maintenance** forced by an external platform change.

Overall project status lives in [`docs/roadmap.md`](../roadmap.md).

## Status by work unit

One branch and one PR into `develop` per unit. Update this table when a unit is merged.

| # | Unit | Size | Risk | Status |
|---|---|---|---|---|
| 0 | Spike closure: confirm the open gaps below with one real call using a test user, and record the responses as test fixtures. Needs the project owner to authorize the account. | S | Med | Done |
| 1 | `HealthProvider` interface, neutral DTOs and errors; current Fitbit code wrapped as the `legacy` adapter; `HEALTH_PROVIDER` factory | M | Low | Done (PR #73) |
| 2 | Google client: token refresh, `identity`, `exercise`, `sleep`, daily roll-ups, TCX export; neutral error mapping; unit tests with mocked HTTP and the unit 0 fixtures | L | High | Done |
| 3 | Models and database migration: `health_*` columns, `provider` column, refresh-token encryption | M | Med | Done |
| 4 | Auth routes `/auth/health`: authorize, callback with a **signed `state`**, disconnect, scope upgrade for existing Google users | M | Med | Done |
| 5 | Routers `fitbit_sync.py` and `fitbit_health.py` moved to the provider interface; catch `HealthProviderError` instead of `FitbitSyncFailure`; route aliases for backward compatibility | L | High | Done |
| 6 | MCP tools (`gymhub-mcp/read_tools.py`, `write_tools.py`, `server.py`): neutral names and descriptions, same outputs | S | Low | Done |
| 7 | Frontend: connect flow, "Google Health" copy, reconnect banner for legacy users, `services/fitbit.ts`, `FitbitHealth.tsx`; handle `ACCOUNT_NOT_LINKED` and a missing location scope | M | Low | Done |
| 8 | Tests, `docs/environment.md`, `docs/architecture.md`, privacy policy and terms (mention Google Health), Google Cloud consent screen setup | M | Low | Done |
| 9 | Optional, later: webhooks as a sync trigger; HRV, VO2max, SpO2; active zone minutes per workout; backfill UX | M each | Med | Later |

Rollout: units 1–8 ship behind `HEALTH_PROVIDER=google`. The legacy API is already dead, so the flag
only protects rollback.

## Decisions (accepted 2026-12-13)

1. **OAuth client**: a **new** OAuth client in the same Google Cloud project. The existing
   `GOOGLE_CLIENT_ID` is for login and Calendar; a separate client keeps health scopes, consent screen
   and quotas apart. Its redirect URIs use the public domain `gymhub.ivansevill.com`.
2. **Publishing mode**: **Production, unverified**. Accepted: the "unverified app" warning screen and
   the 100-user cap. Testing mode is not used because its refresh tokens expire after 7 days.
3. **Legacy data**: keep everything already synced, marked `provider='fitbit_legacy'`. Do not run the
   `DELETE /auth/fitbit` cleanup during the migration (it deletes `FitbitData`). Deduplicate by matching
   the workout time window, not by id (legacy and new ids differ).
4. **Naming**: provider-neutral now, in one migration: `health_*` columns and a `provider` column.
   Table names stay to limit churn.
5. **Sync model**: polling first (keep today's sync button and incremental sync). Webhooks and extra
   metrics are unit 9.
6. **Diagnostics from `c45c16e`**: already in `develop` through `d1e2d33`; unit 1 added the neutral
   error layer on top. Nothing left to port.
7. **Missing equivalents**: if a Fitbit feature has no direct Google Health equivalent, investigate
   alternatives before dropping it.

## Endpoint mapping

Base URL: `https://health.googleapis.com/v4/users/me/dataTypes/{type}/dataPoints`
(plus `:reconcile`, `:rollUp`, `:dailyRollUp`). int64 values come as strings; times are RFC 3339 with a
UTC offset; page size is at most 25 for `exercise` and `sleep`.

| GymHub today (Fitbit) | Google Health | Status |
|---|---|---|
| Activity list (`fitbit_utils.py`) | `exercise` data points, filtered by time | Equivalent; smaller pages, field names to confirm |
| Calories, average HR, distance, elevation, duration per activity | `exercise.metricsSummary` | Equivalent; distance in **millimeters** |
| Active zone minutes per activity | `active-zone-minutes` or `time-in-heart-rate-zone` | Equivalent, but an extra query per workout window |
| GPS route (TCX) | `exercise/dataPoints/{id}:exportExerciseTcx?alt=media` | **Equivalent**; needs the `location.readonly` scope. Without it, summaries still work and `has_gps=false` |
| Sleep list and sleep by date | `sleep` data points | Partial: stages are available; `efficiency` and `minutesToFallAsleep` to confirm |
| Steps, floors, distance per day | `steps`, `floors`, `distance` via `dailyRollUp` | Equivalent; distance mm → km |
| Calories out per day | `total-calories` via roll-up | Equivalent |
| Sedentary minutes | No direct type; derived | Partial |
| Lightly / fairly / very active minutes | `activity-level` / `active-minutes` | Partial; history not fully comparable |
| Resting heart rate | `daily-resting-heart-rate` | Equivalent |
| Daily summary (one call) | None; compose several `dailyRollUp` calls | Partial: about 6 calls per day (limit 300 requests/min per user) |
| Token refresh | `https://oauth2.googleapis.com/token` | Equivalent |
| Fitbit user id | `GET /v4/users/me/identity` → `healthUserId`, `legacyUserId` | Changed format |

Not available: a single daily summary endpoint, BMI/BMR (compute them), Fitbit Ace accounts.

## Auth

- Scopes (prefix `https://www.googleapis.com/auth/googlehealth.`): `activity_and_fitness.readonly`,
  `sleep.readonly`, `health_metrics_and_measurements.readonly`, `location.readonly`.
- Incremental consent: send the full scope list with `access_type=offline` and `prompt=consent` when
  scopes change.
- Legacy Fitbit tokens cannot be migrated: users must reconnect. Clear the old `fitbit_*` token
  columns; revoking them is best effort because the legacy API is already off.
- Store `healthUserId`; keep `legacyUserId` to relate old data.
- `ACCOUNT_NOT_LINKED` (400) means the Google account has no Google Health/Fitbit profile: show a clear
  error in the UI.
- Security fix included in unit 4: today the Fitbit OAuth `state` is the raw user id
  (`auth_routes.py`), which can be spoofed. Use a signed `state`.

## Data model impact

- `UserTokens`: add `health_user_id`, `health_legacy_user_id`, `health_access_token`,
  `health_refresh_token` (encrypted at rest with a Fernet key from the environment),
  `health_token_expires_at`, `health_scopes`. Drop the old `fitbit_*` columns after the deploy window.
- `SleepLog`, `FitbitData`, `DailyHealth`: add `provider` and a neutral `external_id`.
- Backfill: after reconnecting, run one full sync, respecting 300 requests/min per user.
- Unit conversions: distance mm → km, numeric strings → ints, UTC offsets for `date` fields.

## Open gaps (resolve in unit 0)

- Exact `exercise.metricsSummary` field names.
- `exportExerciseTcx` parameters and whether the TCX parser in `fitbit_utils.py` works unchanged.
- Sleep fields `efficiency` and `minutesToFallAsleep`.
- Whether the health scopes are *sensitive* or *restricted* (decides whether verification is ever
  feasible).
- History depth available for backfill.
- Mapping of "minutes fairly active".
- Webhook notification payload (only for unit 9).

## Sources

- [Google Health API](https://developers.google.com/health) ·
  [Migration guide](https://developers.google.com/health/migration) ·
  [API specifications](https://developers.google.com/health/migration/api-specifications)
- [Data types](https://developers.google.com/health/data-types.md.txt) ·
  [Scopes](https://developers.google.com/health/scopes.md.txt) ·
  [Rate limits](https://developers.google.com/health/rate-limits.md.txt) ·
  [Webhooks](https://developers.google.com/health/webhooks.md.txt)
