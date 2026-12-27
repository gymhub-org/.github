# 1. Split the monorepo into a GitHub organization

- **Status:** accepted and carried out on 2026-12-13. Recorded afterwards, on 2026-12-27.
- **Sources:** the owner, 2026-12-27, for the reasons; the [roadmap](../roadmap.md),
  [CI/CD](../ci-cd.md) and the git history for the rest. What none of them says is listed under
  [unknown](#unknown), not reconstructed.

## Context

GymHub lived in one repository, `IvanSevill/GymHub`, with `backend/`, `frontend-react/`, `ai-server/`
and `gymhub-mcp/`, and a `develop` + `main` flow. At that time the plan also had pending a health
provider migration, a public launch on its own domain, and a Dockerfile and CI/CD per service.

## Reasons

From the owner, 2026-12-27:

1. **Order**, the main reason: an organization keeps the project tidier, with the thesis repository
   (`gymhub-tfg`) as one more private repository in it.
2. **Continuous delivery:** the split made it possible.

Our observation, not one of the owner's reasons: a monorepo can also have continuous delivery. Here the
split made it simpler, with one version, image and pipeline per service.

## Options

| Option | On record |
|---|---|
| Keep the monorepo and finish the migration there first | Planned at first, dropped on 2026-12-13 |
| Split into one repository per deployable service, under an organization | Chosen |

The sources record no other option and no comparison between these two.

## Decision

Create the `gymhub-org` organization and split the code with `git filter-repo`, keeping history:

| Repository | From |
|---|---|
| `gymhub-backend` | `backend/` |
| `gymhub-frontend` | `frontend-react/` |
| `gymhub-ai` | `ai-server/` and `gymhub-mcp/`, together because the MCP server depends on the AI server |
| `gymhub-tfg` (private) | the thesis, imported as one commit |
| `.github` | organization profile, shared docs and reusable workflows |

Split first and finish the health provider migration per repository. Work trunk-based on `main`.

## Consequences

What can be observed since the split:

- Each service has its own CI, image and release version.
- Shared CI logic needs a place of its own: reusable workflows in `.github`, pinned by each caller.
- Specs that cross services live in `.github`, apart from the code they describe.
- A change to the API contract spans repositories: `gymhub-ai` checks a snapshot of the backend schema,
  and coordinated releases are tagged by hand, as with v1.2.0.
- Nothing checks that the services work together until
  [end-to-end tests](https://github.com/gymhub-org/.github/issues/26) exist.
- The old repository is frozen as history.

## Unknown

No source says:

- why the split came before finishing the health provider migration;
- which other alternatives were considered.
