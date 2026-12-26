# Pending work

The work still to do on GymHub, grouped by area. Remove an item from this file once it is done.

## Blocking: Fitbit sync is broken

- [ ] **Migrate the Fitbit integration to the Google Health API.** Google turned off the legacy
  Fitbit Web API and its OAuth endpoints on 2026-11-02 ([Google Health API](https://developers.google.com/health)).
  Since then, the Fitbit sync in `gymhub-backend` (`app/fitbit_utils.py`) and the `/auth/fitbit` routes no
  longer work.
  - In progress, per repository since the split. Plan, decisions and per-unit status:
    [`new-implementations/migration-google-health-api.md`](new-implementations/migration-google-health-api.md).
  - Also a topic for the TFG report (see below).

## Deployment follow-ups

GymHub now runs on a VPS with Dokploy, replacing Render, Vercel and Supabase:

| Service | URL |
|---|---|
| Frontend | `https://gymhub.ivansevill.com` |
| Backend | `https://gymhub-api.ivansevill.com` |
| AI server | `https://gymhub-ai.ivansevill.com` |
| Database | Postgres 18 on the same Dokploy project |

- [ ] **Document the Dokploy deployment** in `docs/deployment/` of this repository:
  - the apps, their domains, ports and watch paths;
  - the environment variable names each app needs;
  - the deploy flow: push to `main`, then the GitHub App webhook, then the Cloudflare Tunnel, then the
    Dokploy build, then Traefik;
  - the data migration from Supabase (`pg_dump`/`pg_restore`, all 18 tables verified row by row).
- [ ] **Rotate every secret** (deferred: they will be set again in Dokploy) that was exposed during the migration:
  - the Google OAuth client secret;
  - the Fitbit client secret;
  - `SECRET_KEY`, shared by the backend and the AI server, so all users will have to log in again;
  - the Pexels and YouTube API keys;
  - the Supabase database password.
- [ ] **Shut down the old deployments** once the new one is confirmed: the Render services, the
  Vercel project and the Supabase project (keep a final `pg_dump` first). The Vercel GitHub
  integration still runs preview checks on every PR.
- [x] **Off-site database backups:** Dokploy's native Postgres backups to Backblaze B2 (S3
  compatible). B2 gives 10 GB free and the account has no card, so going over the free tier blocks
  requests instead of billing: a hard zero-cost limit, which Oracle's pay-as-you-go Object Storage
  cannot give (budgets there only alert). Daily at 04:30, keeping the latest 14; the first run
  succeeded on 2026-12-16. Details in `propuestas/2026-12-16-copias-de-seguridad-bd.md` of `gymhub-tfg`.
  - [x] Restore test into a new, throwaway database on 2026-12-16: all 18 tables and row counts match.
- [ ] **Public launch on `gymhub.ivansevill.com`**: homepage and privacy policy on the domain (Google
  requires them for the OAuth consent screen), OAuth redirect URIs, CORS and the frontend API URL.

## Analytics screen

- [ ] **Audit every chart of the Analytics screen** (the first screen after login). The owner says what
  the charts show does not make sense: per chart, record the endpoint, what it renders and what is
  wrong (untranslated or canonical names, items without data, mixed units), then fix it.
- [ ] **Pickers list only what has sessions in the selected period.** Today the weight-progress exercise
  dropdown comes from `GET /analytics/max-lifts`, which looks at the whole history and ignores the
  period, so it offers exercises with no sessions in the chosen range and their chart is empty.
  Backend: `max-lifts` (and any endpoint feeding a picker) accepts `days` and returns only items with
  sets in that range, with localized muscle names. Frontend: each chart passes its period and reloads
  its options when the period changes.
- [ ] **Searchable picker.** One reusable, accessible combobox with a search box (accent-insensitive),
  used by every chart that selects an exercise or a muscle.
- [ ] **Activity distribution chart breaks on long periods** (`ActivityDistributionChart.tsx`, Health
  section). With "Half year" it draws one stacked bar per day (~180 thin bars), and the y axis reads
  101% because each intensity is rounded on its own and the four can sum above 100. Group the bars by
  week for half year and by month for year/all, and round so each bar sums to exactly 100. Also check
  the data: from about October the sedentary share disappears and the days look almost all light or
  intense activity, which may mean the source stopped sending sedentary minutes (possibly since the
  Google Health migration). Confirm with the stored rows before changing the chart.

## CI/CD (planned for the Christmas break)

- [ ] **Pin every dependency.** The backend, the AI server and `gymhub-mcp` are done. Still to do,
  in `gymhub-frontend`: `package.json` (28 `^`/`~` ranges; the lockfile already locks the installed versions).
  An unpinned `mcp>=1.9.0` already broke the AI server at startup once.
- [ ] **Give every service its own Dockerfile and image:** backend, frontend and AI server.
- [ ] **Build the images in CI** and push them to a registry such as GHCR. Dokploy should deploy those
  images instead of building on the VPS.
- [ ] **Replicate EvalHub's pipeline**, from `.github/workflows` in the EvalHub repository:
  commit-message lint, lint, unit tests, end-to-end tests, load tests, a Trivy scan of the images,
  and a CD deploy. Trunk-based on `main`; build on merge, deploy only on a semver tag (details in
  `docs/roadmap.md`).
- [ ] **Keep a single production environment.** No staging environment.
- [x] **Split the services into the `gymhub-org` GitHub organization** — done 2026-12-13
  (`gymhub-backend`, `gymhub-frontend`, `gymhub-ai`, `gymhub-tfg` private, plus this `.github`
  repository). Still pending: the same CI in each repository.
- [ ] **Repoint Dokploy** (frontend, backend and AI apps) from `IvanSevill/GymHub` to the new
  repositories, and archive the old monorepo once the new deploys are confirmed.

## TFG report

- [ ] **New deployment model vs the previous one.** Compare self-hosted Dokploy on a VPS behind a
  Cloudflare Tunnel against Render, Vercel and Supabase. The VPS is an Oracle Cloud server granted
  free of charge after an application process: the free tiers were used before only because there was
  no own server, so the zero-cost philosophy stays and control increases. Compare on:
  - cost;
  - control;
  - cold starts;
  - autodeploy;
  - observability;
  - vendor lock-in;
  - data ownership;
  - backups: with Supabase they were in the provider's hands; now they are off-site copies on
    Backblaze B2 under a hard zero-cost limit.
- [ ] **The shift to AI-first development**, including how the working method evolved from SDD
  (spec-driven development) to TDD and then to ODD (organic driven development), and why each step.
- [ ] **The agent harness used:** Gentleman Programming's Gentle AI, covering:
  - the orchestrator and the delegated workers;
  - receipt-driven review;
  - Engram persistent memory;
  - skills.
- [ ] **Adapting to an external platform change:** the migration from the Fitbit Web API to the
  Google Health API.
