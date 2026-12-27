# Production deployment

How GymHub runs in production, how a release gets there and how to undo it. Data: see
[backups, restore and migration](data.md).

This repository is public, so addresses, paths, resource names and configuration values are left out.
Each service lists the settings it needs in its own `docs/environment.md`; the values live only in the
deployment platform.

## Services

One production environment, no staging. Everything runs on one self-managed virtual server with
[Dokploy](https://dokploy.com), which runs the containers behind a Traefik reverse proxy that
terminates TLS.

| Service | Image built from | What it is | Depends on |
|---|---|---|---|
| Frontend | `gymhub-frontend` | Static React app served by nginx; reads its API addresses when the container starts | Backend, AI server |
| Backend | `gymhub-backend` | FastAPI REST API, two worker processes by default | Database, Google |
| AI server | `gymhub-ai` | Chat server; starts the MCP server as a subprocess | Backend, Gemini |
| Database | PostgreSQL | Managed by Dokploy | — |

Each service has a `/health` endpoint. The backend and AI server report the version they run.

## Release flow

Each service is released on its own. The pipeline is described in [CI/CD](../ci-cd.md).

1. Merge pull requests to `main`. Nothing is deployed.
2. Check that the services that depend on each other are compatible. When the API contract changes,
   release them together.
3. Push a `vX.Y.Z` tag on `main`.
4. The release workflow builds the image, scans it (blocking), publishes it as `X.Y.Z` and `latest`,
   creates the GitHub Release and asks Dokploy to deploy `latest`.
5. Check `/health` of the service and use the feature that changed.

The backend container migrates the database once (`python -m app.migrate`), before its workers start,
and does not start if that fails. Take a backup before every release that adds a migration or changes
data. See [database migrations](https://github.com/gymhub-org/gymhub-backend/blob/main/docs/migrations.md).

The backend also needs its token encryption key (`HEALTH_TOKEN_ENCRYPTION_KEY`) at startup: without a
valid one it does not start. Set it before the first release that requires it. See
[token encryption key](https://github.com/gymhub-org/gymhub-backend/blob/main/docs/environment.md#token-encryption-key).

**Everybody has to sign in again** after the first release that follows v1.3.3, because the session
tokens change.

## Rollback

> Not rehearsed. Try it once before relying on it.

First decide what has to go back. Usually the application alone is enough: migrations are meant to be
additive, so the previous release still runs on the newer schema.

1. Find the last good version in the GitHub Releases of the service.
2. If that version predates the encryption of Calendar tokens, first run
   `python -m app.token_migration decrypt` in the running backend container. Without this the old version
   cannot read them.
3. If the schema has to go back too, run `alembic downgrade <revision>` with the image that **contains**
   the migration, before deploying the older one.
4. In Dokploy, point the application at that version's image tag instead of `latest`, and redeploy.
5. Check `/health`.
6. After releasing the fix, point the application back at `latest`. Until then, new releases are not
   picked up.

The first migration (the baseline) cannot be downgraded, because it holds all user data. Going back
past it means [restoring a backup](data.md#restore), which loses what was written afterwards.
