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
- [ ] **Public launch on `gymhub.ivansevill.com`**: homepage and privacy policy on the domain (Google
  requires them for the OAuth consent screen), OAuth redirect URIs, CORS and the frontend API URL.

## Security improvements (not urgent)

- [ ] **Authenticate the AI server as a service when it calls the backend.** Calls go one way only:
  browser → AI server → backend, and the AI server forwards the user's JWT
  (`ai-server/backend_client.py`). The backend authenticates the user, not the caller, so any client
  with a valid token can call the `/assistant/history` and `/assistant/memory` routes directly. The
  impact is limited to the caller's own data: the user can write fake messages into their own chat
  history, but cannot read or change other users' data, and cannot get around the chat rate limit,
  because Gemini is only reachable through the AI server. Options:
  - a shared service secret (for example an `X-Service-Token` header, stored as a Dokploy project
    variable) required on the `/assistant/*` routes the AI server writes to;
  - or exposing those routes only on the internal Docker network.

  Setting the AI server URL in the backend would not help: the backend never calls the AI server.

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
  - data ownership.
- [ ] **The shift to AI-first development**, including how the working method evolved from SDD
  (spec-driven development) to TDD and then to ODD (organic driven development), and why each step.
- [ ] **The agent harness used:** Gentleman Programming's Gentle AI, covering:
  - the orchestrator and the delegated workers;
  - receipt-driven review;
  - Engram persistent memory;
  - skills.
- [ ] **Extra: shared environment variables at the Dokploy project level.** Any variable used by more
  than one service (`FRONTEND_URL`, `BACKEND_URL`, `AI_URL`, `GOOGLE_CLIENT_ID`, `SECRET_KEY`) is
  defined once on the project and referenced with `${{project.NAME}}`. Proposal in `gymhub-tfg`:
  `propuestas/2026-12-14-variables-entorno-proyecto.md`.
- [ ] **Extra: service-to-service authentication** between the AI server and the backend (see
  "Security improvements").
- [ ] **Adapting to an external platform change:** the migration from the Fitbit Web API to the
  Google Health API.
