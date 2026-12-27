# CI/CD: reusable workflows

The shared CI/CD logic of GymHub lives in this repository as
[reusable workflows](https://docs.github.com/en/actions/sharing-automations/reusing-workflows)
(`on: workflow_call`). `gymhub-backend`, `gymhub-frontend` and `gymhub-ai` call them
instead of duplicating the steps.

Everything that is specific to one repository stays in the caller:

- the **`changes` job** (path filters that decide what to run),
- the **`ci-ok` aggregator** (the single required status check for branch protection),
- the **triggers** and **`concurrency`** settings.

Callers pin the workflows to a commit SHA of this repository
(`gymhub-org/.github/.github/workflows/<file>@<sha>`); Dependabot proposes the bumps.

## Flow

Every trigger has one responsibility, so the same code is never tested or built twice:

| Trigger | What runs |
|---|---|
| Pull request to `main` | Conventional Commits, lint + tests and Trivy fs (skipped for documentation-only changes), Docker build + report-only Trivy image scan (only when the Dockerfile, dependencies or `docker/**` change), `ci-ok` |
| Push (merge) to `main` | Nothing |
| Tag `vX.Y.Z` on `main` | Native multi-arch build, blocking Trivy scan, publish to GHCR, GitHub Release, Dokploy deploy |

What makes skipping CI on `main` safe is the **branch rule on `main`** of every caller:

- pull request required,
- required status check `ci-ok`,
- **"Require branches to be up to date before merging"**.

GitHub blocks the merge of a pull request that does not contain the latest `main` and offers
"Update branch"; CI then runs again on the combined code. So `main` only ever contains code whose `ci-ok`
passed on top of the previous `main`, also when several pull requests are merged without a tag in between,
and the release does not re-run the tests.

## Permissions

A reusable workflow can only keep or reduce the permissions of the calling job; it can never
raise them. The caller job that has `uses:` must therefore grant what the workflow needs
(table below). Each reusable workflow already narrows permissions per inner job.

| Workflow | Caller job must grant |
|---|---|
| `reusable-conventional-commits.yml` | `contents: read` |
| `reusable-python-checks.yml` | `contents: read` |
| `reusable-trivy-fs.yml` | `contents: read`, `security-events: write` |
| `reusable-docker-ci.yml` | `contents: read` |
| `reusable-release-image.yml` | `contents: write`, `packages: write` |
| `reusable-sonarqube.yml` | `contents: read` |

## Workflows

### `reusable-conventional-commits.yml`

Checks that every non-merge commit of a pull request follows Conventional Commits. Types:
`feat|fix|docs|style|refactor|test|chore|perf|build|ci|revert`; scope `[a-z0-9._/-]+`; optional `!`.
Outside `pull_request` events it does nothing. No inputs.

### `reusable-python-checks.yml`

Installs dependencies with [uv](https://docs.astral.sh/uv/) (cached through `astral-sh/setup-uv`), then
runs `ruff check` and `pytest`.

| Input | Default | Meaning |
|---|---|---|
| `working-directory` | `.` | Package directory |
| `python-version` | `''` | Version such as `3.11`; wins over the file |
| `python-version-file` | `.python-version` | Version file, relative to `working-directory` |
| `requirements` | `requirements.txt requirements-dev.txt` | Space-separated files, relative to `working-directory` |
| `ruff-args` | `.` | Arguments for `ruff check` |
| `pytest-args` | `-q` | Arguments for pytest |

`ruff` and `pytest` must come from the requirements files.

### `reusable-trivy-fs.yml`

Trivy filesystem scan (vulnerabilities, secrets, misconfigurations), **report only**. Results go to
code scanning as SARIF; the upload is non-blocking (private repositories need GitHub Advanced Security).

| Input | Default |
|---|---|
| `scan-ref` | `.` |
| `severity` | `CRITICAL,HIGH` |

### `reusable-docker-ci.yml`

Builds the image for `linux/amd64` (`load: true`, no push) and runs a report-only Trivy image scan.
The GHA cache scope is `<image-name>-amd64`. Pull request caches are only visible to that pull request,
so a tag build does not reuse them; release builds rely on their own per-platform cache.

| Input | Default | Meaning |
|---|---|---|
| `image-name` | required | Short name, e.g. `gymhub-backend` |
| `context` | `.` | Build context |
| `dockerfile` | `Dockerfile` | Dockerfile path from the repository root |

### `reusable-release-image.yml`

Run it from a workflow triggered by a `vX.Y.Z` tag push. Jobs, in order:

1. **validate**: strict SemVer `vX.Y.Z` (no leading zeros, no suffix) and the tagged commit is on `origin/main`.
   Tests are not repeated: the branch rule on `main` already guarantees the commit passed `ci-ok` (see Flow).
2. **build**: matrix on native runners (`ubuntu-24.04` for amd64, `ubuntu-24.04-arm` for arm64; no QEMU).
   Each platform is built with `APP_VERSION` and `GIT_COMMIT` build args and OCI labels, scanned with a
   **blocking** Trivy scan (CRITICAL/HIGH with a fix), and only then pushed to GHCR by digest.
3. **merge**: `docker buildx imagetools create` publishes `:X.Y.Z` and `:latest` as one multi-arch manifest.
4. **github-release**: `gh release create --generate-notes --verify-tag`.
5. **deploy**: environment `production`; calls the Dokploy webhook with a GitHub-style payload. Skipped with a
   warning when the secret is empty.

| Input | Default | Meaning |
|---|---|---|
| `image` | required | Full name, e.g. `ghcr.io/gymhub-org/gymhub-backend` |
| `context` | `.` | Build context |
| `dockerfile` | `Dockerfile` | Dockerfile path from the repository root |
| `title` | repository name | `org.opencontainers.image.title` |
| `description` | omitted | `org.opencontainers.image.description` |

| Secret | Required | Meaning |
|---|---|---|
| `DOKPLOY_WEBHOOK_URL` | no | Dokploy deploy webhook. Pass it as a repository (or organization) secret |

Requirements on the caller:

- `main` must have the branch rule described in Flow (`ci-ok` required, branches up to date).
- The Dockerfile should accept the `APP_VERSION` and `GIT_COMMIT` build args.
- The repository needs a `production` environment (can be empty) for the `deploy` job.

### `reusable-sonarqube.yml`

[SonarQube Cloud](https://docs.sonarsource.com/sonarqube-cloud/) analysis of duplication, complexity,
security hotspots and coverage. **Not enabled yet:** no service calls it, and without `SONAR_TOKEN` it
only prints a notice. Dependabot and fork pull requests get no secrets, so they are skipped too.

| Input | Default | Meaning |
|---|---|---|
| `organization` | required | SonarQube Cloud organization key |
| `project-key` | required | SonarQube Cloud project key |
| `args` | `''` | Extra `-D` properties: sources, tests, report paths |
| `python-version` | `''` | Install uv and this Python first |
| `node-version-file` | `''` | Install Node from this file first |
| `coverage-command` | `''` | Command that writes the coverage report |

#### Quality gate

It applies the built-in **Sonar way** gate, which judges **new code only**:

| Condition on new code | Threshold |
|---|---|
| Reliability rating (no new bugs) | A |
| Security rating (no new vulnerabilities) | A |
| Maintainability rating (limited new technical debt) | A |
| Security hotspots reviewed | 100% |
| Coverage | at least 80% |
| Duplicated lines | at most 3% |

With the default organization setting, coverage and duplication are ignored below 20 new lines.

The gate is **informative**: the workflow does not wait for it and its check is not required. Once the
results are trusted, add `-Dsonar.qualitygate.wait=true` to `args` and make the job part of `ci-ok`.

#### Turning it on (owner)

1. Sign in to [SonarQube Cloud](https://sonarcloud.io) with GitHub, create an organization linked to
   `gymhub-org` on the free plan for public projects, and import the three services.
2. In each project, turn **Automatic Analysis** off; it cannot run together with this workflow.
3. Create a token and store it as the organization secret `SONAR_TOKEN`, limited to the three services.
4. In each service, add the job below to `ci.yml`, with the real keys and this repository's commit SHA.
5. Run it once on `main` (the services' CI only runs on pull requests, so add `workflow_dispatch` to
   the triggers) to have a baseline, then save a screenshot of the dashboard for the project report.

```yaml
  sonarqube:
    needs: changes
    if: needs.changes.outputs.code == 'true'
    uses: gymhub-org/.github/.github/workflows/reusable-sonarqube.yml@<sha>
    with:
      organization: <organization-key>
      project-key: <project-key>
      # gymhub-backend
      python-version: '3.14'
      coverage-command: |
        uv venv
        uv pip install -r requirements.txt -r requirements-dev.txt pytest-cov
        uv run --no-sync python -m pytest --cov=app --cov-report=xml
      args: -Dsonar.sources=app -Dsonar.tests=tests -Dsonar.python.coverage.reportPaths=coverage.xml
    secrets:
      SONAR_TOKEN: ${{ secrets.SONAR_TOKEN }}
    permissions:
      contents: read
```

For `gymhub-frontend`, use `node-version-file: .nvmrc`,
`coverage-command: npm ci && npm run coverage -- --coverage.reporter=lcov` and
`args: -Dsonar.sources=src -Dsonar.javascript.lcov.reportPaths=coverage/lcov.info`. `gymhub-ai` has two
Python packages: use `python-version: '3.11'`, run pytest with coverage in `ai-server` and `gymhub-mcp`,
and list both reports, separated by a comma.

## Caller examples

Replace `@main` with the pinned SHA. The `changes` and `ci-ok` jobs below are a sketch: keep the version each
repository already has.

### Backend `ci.yml`

```yaml
name: CI

on:
  pull_request:
    branches: [main]

permissions:
  contents: read

concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true

jobs:
  changes:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
      pull-requests: read
    outputs:
      code: ${{ steps.filter.outputs.code }}
      docker: ${{ steps.filter.outputs.docker }}
    steps:
      - id: filter
        uses: dorny/paths-filter@v4   # pin to a SHA in the real file
        with:
          predicate-quantifier: every
          filters: |
            code:
              - '**'
              - '!docs/**'
              - '!**/*.md'
            docker:
              - '{Dockerfile,.dockerignore,requirements*.txt,docker/**,.github/workflows/**}'

  commits:
    if: github.event_name == 'pull_request'
    uses: gymhub-org/.github/.github/workflows/reusable-conventional-commits.yml@main
    permissions:
      contents: read

  test:
    needs: changes
    if: needs.changes.outputs.code == 'true'
    uses: gymhub-org/.github/.github/workflows/reusable-python-checks.yml@main
    permissions:
      contents: read

  trivy-fs:
    needs: changes
    if: needs.changes.outputs.code == 'true'
    uses: gymhub-org/.github/.github/workflows/reusable-trivy-fs.yml@main
    permissions:
      contents: read
      security-events: write

  docker:
    needs: changes
    if: needs.changes.outputs.docker == 'true'
    uses: gymhub-org/.github/.github/workflows/reusable-docker-ci.yml@main
    with:
      image-name: gymhub-backend
    permissions:
      contents: read

  ci-ok:
    name: ci-ok
    if: always()
    needs: [changes, commits, test, trivy-fs, docker]
    runs-on: ubuntu-24.04
    steps:
      - name: Fail if any required job failed or was cancelled
        env:
          RESULTS: ${{ toJSON(needs.*.result) }}
        run: |
          echo "$RESULTS"
          if echo "$RESULTS" | grep -Eq '"(failure|cancelled)"'; then exit 1; fi
```

### Frontend `ci.yml`

Same skeleton as the backend. The frontend has no Python, so it keeps its own Node job (lint, typecheck, test,
build) and calls the other three workflows:

```yaml
  build:
    needs: changes
    if: needs.changes.outputs.code == 'true'
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v5
      # setup-node, npm ci, lint, tsc, test, build (unchanged)

  docker:
    needs: changes
    if: needs.changes.outputs.docker == 'true'   # Dockerfile, package*.json, docker/**, workflows
    uses: gymhub-org/.github/.github/workflows/reusable-docker-ci.yml@main
    with:
      image-name: gymhub-frontend
    permissions:
      contents: read
```

### AI `ci.yml`

Two Python packages, one image built from `ai-server/Dockerfile` with context `.`. Call the Python checks once per
package with a matrix:

```yaml
  test:
    needs: changes
    if: needs.changes.outputs.code == 'true'
    strategy:
      fail-fast: false
      matrix:
        package: [ai-server, gymhub-mcp]
    uses: gymhub-org/.github/.github/workflows/reusable-python-checks.yml@main
    with:
      working-directory: ${{ matrix.package }}
      python-version: '3.11'
      requirements: requirements-dev.txt
    permissions:
      contents: read

  docker:
    needs: changes
    if: needs.changes.outputs.docker == 'true'   # ai-server/Dockerfile, requirements, workflows
    uses: gymhub-org/.github/.github/workflows/reusable-docker-ci.yml@main
    with:
      image-name: gymhub-ai
      context: .
      dockerfile: ai-server/Dockerfile
    permissions:
      contents: read
```

### `release.yml` (all repositories)

```yaml
name: Release

on:
  push:
    tags: ['v*.*.*']

permissions:
  contents: read

concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: false

jobs:
  release:
    uses: gymhub-org/.github/.github/workflows/reusable-release-image.yml@main
    with:
      image: ghcr.io/gymhub-org/gymhub-backend   # gymhub-frontend / gymhub-ai
      # gymhub-ai: dockerfile: ai-server/Dockerfile
      title: GymHub Backend
      description: GymHub REST API
    secrets:
      DOKPLOY_WEBHOOK_URL: ${{ secrets.DOKPLOY_WEBHOOK_URL }}
    permissions:
      contents: write
      packages: write
```

## Maintaining these workflows

- Every third-party action is pinned to a commit SHA with a `# vX.Y.Z` comment; Dependabot
  (`.github/dependabot.yml`) opens weekly updates.
- `lint.yml` runs [actionlint](https://github.com/rhysd/actionlint) on every change under `.github/`.
- Callers pin a SHA, so a change here reaches a caller only when its pin is bumped. Test non-trivial changes
  from a caller branch by pointing `uses:` at this repository's branch (`@my-branch`) first.
- The release workflow can only be fully exercised by pushing a real `vX.Y.Z` tag in a caller.
