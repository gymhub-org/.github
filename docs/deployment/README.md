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

The backend changes the database schema by itself when it starts, one worker at a time. Take a backup
before releasing a version that changes the schema or the data.

## Rollback

> Not rehearsed. Try it once before relying on it.

1. Find the last good version in the GitHub Releases of the service.
2. In Dokploy, point the application at that version's image tag instead of `latest`, and redeploy.
3. Check `/health`.
4. After releasing the fix, point the application back at `latest`. Until then, new releases are not
   picked up.

**The database does not roll back with the image.** There are no downgrade scripts. If the old version
cannot read the newer schema or data, the choice is between fixing forward and
[restoring a backup](data.md#restore), which loses what was written after it.
