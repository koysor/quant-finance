# Deploy to EC2 Workflow Explained

This document explains the `deploy-ec2.yml` GitHub Actions workflow.

## Overview

The workflow automates the deployment of four Streamlit applications to an AWS EC2 instance. It follows a CI/CD pipeline pattern:

```
Code Push → Code Quality + Tests → Build Images → Push to GHCR → Start Images → Deploy to EC2 → Health Checks (roll back on failure)
```

**Key design decisions:**
- Images are built on GitHub runners (not EC2) due to EC2 t3.micro resource constraints
- Images are stored in GitHub Container Registry (GHCR) for reliable, fast deployments
- Pull requests only build images (no deployment) to validate changes without affecting production
- Health checks verify deployment success before marking the workflow complete

## Workflow Triggers

```yaml
on:
  push:
    branches: [main]
    paths-ignore: ["notebooks/**", "docs/**", "tests/**", "zensical.toml", "scripts/build_docs.sh", "**.md"]
  pull_request:
    branches: [main]
  workflow_dispatch:
```

A push that changes only ignored files does not run the workflow, because none of them reach the images or the host. Pull requests always run it, and `workflow_dispatch` deploys by hand.

| Trigger | When | What happens |
|---------|------|--------------|
| `push` | Code merged to main | Full pipeline: checks → build → push → deploy |
| `pull_request` | PR opened/updated | Checks + build only (no push, no deploy) |
| `workflow_dispatch` | Manual trigger in GitHub UI | Full pipeline (useful for re-deploys) |

**Best practice:** Separate triggers allow PRs to validate that code compiles and images build successfully without deploying untested code to production.

## Environment Variables

```yaml
env:
  REGISTRY: ghcr.io
  IMAGE_PREFIX: ghcr.io/${{ github.repository }}
```

| Variable | Value | Purpose |
|----------|-------|---------|
| `REGISTRY` | `ghcr.io` | GitHub Container Registry hostname |
| `IMAGE_PREFIX` | `ghcr.io/koysor/quant-finance` | Base path for all images |

**Best practice:** Define shared values as environment variables to avoid repetition and ensure consistency. If you need to change the registry, you only change it in one place.

## Job 1: Code Quality

```yaml
code-quality:
  runs-on: ubuntu-latest
```

This job validates code formatting and linting before any builds occur.

### Key Commands

```bash
uv sync --locked
```
- Installs the tools at the versions pinned in `uv.lock`, so a new Ruff release cannot fail a deploy without a code change

```bash
uv run ruff check .
```
- Runs the Ruff linter to catch common errors, unused imports, and code smells

```bash
uv run ruff format --check --diff .
```
- `--check` — Exit with error if files need reformatting (doesn't modify files)
- `--diff` — Show what would change (useful for debugging failures)
- `.` — Check all Python files in the repository

**Why:** Ensures consistent code style across the team. Running this first (before expensive Docker builds) fails fast on simple issues.

**Best practice:** Code quality checks are the first job because they're fast (~10 seconds) and catch issues early. No point building Docker images if the code has linting errors.

## Job 2: Tests

```yaml
tests:
  uses: ./.github/workflows/tests.yml
```

Runs the pytest suite with coverage. It runs alongside the code quality job, and the build waits for both, so a failing test stops the deploy. The code quality job runs ruff and mypy. The docs build runs in `code-quality.yml`, which does not gate the deploy.

## Job 3: Build

```yaml
build:
  needs: [code-quality, tests]
  runs-on: ubuntu-latest
  permissions:
    contents: read
    packages: write
```

This job builds all five images (the shared base and the four apps) in a single [Buildx bake](https://docs.docker.com/build/bake/) run, defined in `docker/docker-bake.hcl`. The base image holds the Python dependencies and the `src/` package; each app image adds only its thin application layer on top.

### Why one bake run

Each app is built `FROM` the base image **of the same run**: the bake file passes the `base` target to the apps as a named build context (`contexts = { quant-finance-base = "target:base" }`). The apps are never built on a base image pulled from the registry.

Building the apps on `base:latest` from the registry had two flaws:
- **Pull requests tested the wrong base.** Pull requests push nothing, so their apps were built on the base from the last merge to main. A pull request that changed dependencies (for example from Dependabot, which cannot push packages) never built or tested its apps with them.
- **Concurrent builds raced.** Two merges in quick succession could build one commit's apps on the other's base.

BuildKit builds the base once and the four apps in parallel, so one job is no slower than the previous five.

### Permissions

| Permission | Purpose |
|------------|---------|
| `contents: read` | Read repository code |
| `packages: write` | Push images to GHCR |

**Best practice:** Follow the principle of least privilege. Only request the permissions the job actually needs. This limits the blast radius if a workflow is compromised.

### Key Steps

#### GHCR Authentication

```yaml
- uses: docker/login-action@v4
  if: github.event_name != 'pull_request'
  with:
    registry: ${{ env.REGISTRY }}
    username: ${{ github.actor }}
    password: ${{ secrets.GITHUB_TOKEN }}
```

Pull requests push nothing, so they skip the login.

**Best practice:** Use `GITHUB_TOKEN` instead of personal access tokens. It's automatically provided, scoped to the repository, and expires after the workflow completes.

#### Build and Push

```yaml
- uses: docker/bake-action@v7
  env:
    IMAGE_PREFIX: ${{ env.IMAGE_PREFIX }}
    TAG: ${{ github.sha }}
    PUSH_LATEST: ${{ github.ref == 'refs/heads/main' && github.event_name != 'pull_request' }}
    GHA_CACHE: true
  with:
    source: .
    files: docker/docker-bake.hcl
    push: ${{ github.event_name != 'pull_request' }}
```

The environment variables set the bake file's variables:

| Variable | Value | Purpose |
|----------|-------|---------|
| `TAG` | Full commit SHA | Immutable tag naming the exact build; the deploy job uses it |
| `PUSH_LATEST` | `true` on main | Also tag `latest`, for pulling the current version by hand |
| `GHA_CACHE` | `true` | Cache layers in the GitHub Actions cache, one scope per image |

**Key behaviour:** `push: ${{ github.event_name != 'pull_request' }}` means:
- On push to main → push images to GHCR
- On pull request → build only (validates the Dockerfiles and dependencies, doesn't pollute the registry)

**Why caching matters:** Docker layer caching dramatically speeds up builds. If only application code changed (not dependencies), cached layers for dependency installs are reused. A full build might take 5 minutes; a cached build takes 30 seconds.

#### Start each image

A build can succeed and still produce an image that cannot run: the images install without dev dependencies and copy only their own app, which the test suite does not. So the job then starts each of the four images, waits for Docker's health check to pass, and pipes `docker/smoke_pages.py` into the container, which runs every page with Streamlit's `AppTest` and fails on any exception. A pull request loads its images into the runner for this (`load`); on main they are pulled back from GHCR. Deploying needs this job, so a broken image is never deployed.

To build the same images locally (loaded into Docker, nothing pushed):

```bash
docker buildx bake -f docker/docker-bake.hcl --load
```

## Job 4: Deploy

```yaml
deploy:
  needs: build
  runs-on: ubuntu-latest
  if: github.event_name == 'push' || github.event_name == 'workflow_dispatch'
  concurrency:
    group: deploy-ec2
    cancel-in-progress: false
```

### One Deploy at a Time

All deploys share one concurrency group. When a deploy is already running, a newer one waits for it to finish instead of running alongside it. GitHub keeps at most one deploy waiting: a newer one replaces it, so the newest commit is always the one deployed last.

**Why:** Deploys prune, pull and recreate the containers on a single host. Two at once collide (`Conflict. The container name ... is already in use`), which happened when several pull requests were merged in quick succession.

### Pinned to the Commit

The deploy steps receive the commit SHA as `IMAGE_TAG`. On the host the deploy:
1. Checks out that commit (`git reset --hard "$IMAGE_TAG"`), so the compose file and Caddyfile match the images.
2. Pulls the app images tagged with that SHA.
3. Starts them: `docker-compose.prod.yml` uses `${IMAGE_TAG:-latest}` for each app image.

**Why:** `latest` names whatever was pushed most recently, not a particular build. A SHA names exactly one build, so the running version is known.

**Rolling back:** The SHA-tagged images stay in GHCR. To redeploy an earlier version, run `docker-compose -f docker-compose.prod.yml up -d` on the host with `IMAGE_TAG` set to that commit's full SHA, after checking that commit out.

### Conditional Execution

```yaml
if: github.event_name == 'push' || github.event_name == 'workflow_dispatch'
```

**Why:** Only deploy on:
- Push to main (automated deployment)
- Manual trigger (re-deploy or rollback)

Pull requests don't trigger deployment—you don't want untested code in production.

### SSH Deployment

The workflow uses the OpenSSH client that is already installed on the GitHub runner, not a third-party SSH action. A "Set up SSH" step writes the key and an `ec2` host alias to `~/.ssh/config`:

```yaml
- name: Set up SSH
  env:
    EC2_HOST: ${{ secrets.EC2_HOST }}
    EC2_SSH_KEY: ${{ secrets.EC2_SSH_KEY }}
    EC2_HOST_KEY: ${{ vars.EC2_HOST_KEY }}
  run: |
    install -m 700 -d ~/.ssh
    printf 'ec2 %s\n' "$EC2_HOST_KEY" > ~/.ssh/known_hosts
    printf '%s\n' "$EC2_SSH_KEY" > ~/.ssh/ec2
    chmod 600 ~/.ssh/ec2
    cat >> ~/.ssh/config <<EOF
    Host ec2
      HostName $EC2_HOST
      User ec2-user
      IdentityFile ~/.ssh/ec2
      ...
    EOF
```

Each remote step then runs a command over `ssh -n`. The server logic is not written in the workflow: it is in [`docker/deploy.sh`](../../docker/deploy.sh), which the deploy step copies out of the commit being deployed and runs from the home directory:

```bash
git -C ~/quant-finance fetch origin
git -C ~/quant-finance show $IMAGE_TAG:docker/deploy.sh > ~/deploy-quant-finance.sh
bash ~/deploy-quant-finance.sh deploy $IMAGE_TAG
```

Running a copy means a rollback, which moves the checkout, cannot change the script while it is running. `tests/test_deploy_script.py` runs it with `docker`, `git` and the rest stubbed out, to check the order of the steps and when it rolls back.

| Setting | Purpose |
|-----------|---------|
| `EC2_HOST`, `EC2_SSH_KEY` | EC2 address and SSH private key, stored as secrets and passed via `env` |
| `User ec2-user` | Default user for Amazon Linux |
| `BatchMode yes` | Fail instead of prompting |
| `StrictHostKeyChecking yes`, `HostKeyAlias ec2` | Connect only to a server holding the key in `EC2_HOST_KEY` |
| `ConnectTimeout 30`, `ConnectionAttempts 3` | Retry a flaky connection |
| `ServerAliveInterval 30`, `ServerAliveCountMax 4` | Drop a dead connection instead of hanging |
| `set -e` | Stop on first error |
| `timeout-minutes: 30` | Allow time for image pulls |
| `ssh -n` | Give the remote side an empty stdin, so `docker-compose exec` cannot consume the script |

**Why not `appleboy/ssh-action`:** it downloads its `drone-ssh` binary from GitHub releases on every run, so an outage of GitHub's release downloads fails the deploy before it reaches the server. That happened to maths-python on 2026-11-08 (HTTP 504). The runner's own `ssh` needs no download.

**Best practice:** Store sensitive values (IP, SSH key) as GitHub Secrets, not in the workflow file.

### Deployment Script

`deploy.sh deploy <sha>` does the following.

1. **Lock.** Takes `~/.deploy.lock`, shared with the maths-python deploy, so two deploys never change the host at once.
2. **Remember what is running.** Notes the current commit and the image of each app, for a rollback.
3. **Check out the commit** (`git reset --hard <sha>`), so the compose file and Caddyfile match the images. Local changes on the host are discarded.
4. **Keep the apps running.** Nothing is stopped before the pull, so a failed pull leaves the old version serving. The only containers removed are any under the old `docker` project name, which would hold the ports. nginx is stopped if installed (Caddy replaced it), and the `caddy_data` volume is created if missing.
5. **Free disk space.** `docker system prune -af`, `docker builder prune -af` and clearing `/tmp`. Running containers, their images and all volumes stay, so the certificates survive. The root volume is only 8 GB, and without this deploys fail with "no space left on device". The images to roll back to are then tagged `rollback`, after the prune so that it does not remove them.
6. **Pull** the four app images tagged with the commit SHA, and Caddy. Pulling explicitly means everything is on the host before any container changes.
7. **Start.** `docker-compose up -d` recreates only the containers that changed; Caddy is always recreated, because git replaces the `Caddyfile` and a running container would keep the old one. `~/flashcards-site` is created first, or Docker would create it owned by root.

Maths Python is a separate Compose project, deployed only by its own repository. This deploy does not touch it, and pruning leaves its running container alone.

For more than Docker's disk use, two manual workflows use the same SSH setup: `ec2-disk-report.yml` reports usage without changing anything, and `ec2-disk-cleanup.yml` trims the systemd journal (capping it at 100M), clears the dnf cache and removes unused Docker volumes except `caddy_data` and `caddy_logs`. See [TROUBLESHOOTING.md](../../docker/TROUBLESHOOTING.md#no-space-left-on-device).

### Health Checks

Two steps must pass after the containers start:

1. **On the server** (`deploy.sh check`): each app's Streamlit health endpoint, called inside its container because the ports are not published; Caddy on port 80; and the flash cards site, once one has been published. Each check retries for up to a minute, and prints the container's logs if it never passes.
2. **From the runner**: the public `https://koysor.duckdns.org/<app>/_stcore/health` URLs, which also covers DNS, the certificate and Caddy's routes. The server checks cannot see a closed security group or an expired certificate.

### Automatic Rollback

If the deploy step or either check fails, `deploy.sh rollback <sha>` checks out the previous commit and restarts the apps from the images tagged `rollback`. The job still fails, so the broken commit is noticed, and `main` still holds it: fix or revert it before the next deploy.

A rollback does nothing if the deploy failed before the containers changed (for example, a failed pull), or if there was not already a running image for every app (the first deploy on a new server). It cannot help with a fault outside the containers, such as DNS or the security group.

### Rolling Back by Hand

The SHA-tagged images stay in GHCR. Re-running the deploy job of an earlier workflow run in GitHub Actions deploys that commit again.

### Uptime

`uptime.yml` requests every public URL, including Maths Python and the flash cards, at 17 and 47 minutes past each hour, and fails if one is down; GitHub emails the failure. GitHub can delay scheduled runs, and turns schedules off after 60 days without activity in the repository, so use an external monitoring service if outages must be noticed quickly.

### Container Logs

Each service in `docker-compose.prod.yml` keeps at most three 10 MB log files, so logs cannot fill the disk. Caddy also records requests for flash card pages in its own size-limited file: see [Flash card access log](../../docker/README.md#flash-card-access-log).

## Secrets Required

| Secret | Description | How to get it |
|--------|-------------|---------------|
| `EC2_HOST` | EC2 public IP address | AWS Console → EC2 → Instances |
| `EC2_SSH_KEY` | Private SSH key (`.pem` file contents) | Created when launching EC2 instance |

One repository variable (Settings → Secrets and variables → Actions → Variables) is also needed:

| Variable | Description | How to get it |
|----------|-------------|---------------|
| `EC2_HOST_KEY` | The server's public host key, `ssh-ed25519 AAAA...` | The first two fields of `/etc/ssh/ssh_host_ed25519_key.pub` on the instance. Change it if the instance is rebuilt |

**Best practice:** Rotate SSH keys periodically. Consider using AWS Systems Manager Session Manager instead of SSH keys for better security and auditability.

## Workflow Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              GitHub Actions                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌──────────────────┐     ┌──────────────────┐                               │
│  │  code-quality    │     │  tests           │                               │
│  │  Ruff            │     │  pytest          │                               │
│  └────────┬─────────┘     └────────┬─────────┘                               │
│           ├────────────────────────┘                                         │
│           │ needs                                                            │
│           ▼                                                                  │
│  ┌──────────────────────────────────────────────────────────────────────┐   │
│  │               build (one bake run, docker/docker-bake.hcl)            │   │
│  │                     ┌───────────────────────────┐                     │   │
│  │                     │ base (Python deps + src/) │                     │   │
│  │                     └─────────────┬─────────────┘                     │   │
│  │  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────────────┐  │   │
│  │  │quant-finance│ │   options   │ │ fixed-income│ │portfolio-mgmt   │  │   │
│  │  └─────────────┘ └─────────────┘ └─────────────┘ └─────────────────┘  │   │
│  │        apps built on this run's base; tagged with the commit SHA      │   │
│  └────────────────────────────────┬─────────────────────────────────────┘   │
│                                   │ needs                                    │
│                                   ▼                                          │
│                          ┌──────────────────┐                                │
│                          │     deploy       │  SSH → EC2, one at a time      │
│                          │ (ubuntu-latest)  │  Pull + Start + Health Check   │
│                          └──────────────────┘  ~2 minutes                    │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    │ docker pull
                                    ▼
                    ┌───────────────────────────────┐
                    │      ghcr.io/koysor/          │
                    │   quant-finance/*:<sha>       │
                    └───────────────────────────────┘
                                    │
                                    │ pulled by
                                    ▼
                    ┌───────────────────────────────┐
                    │         AWS EC2               │
                    │   docker-compose.prod.yml     │
                    │   Caddy on ports 80 and 443   │
                    └───────────────────────────────┘
```

## Common Modifications

### Add a new application

1. Add `docker/Dockerfile.new-app`, and add `new-app` to `APPS` in `docker/docker-bake.hcl`
2. Add the service to `docker-compose.yml` and `docker-compose.prod.yml`
3. Add a route to `docker/Caddyfile`
4. Add the service to `APPS` in `docker/deploy.sh`
5. In `deploy-ec2.yml`, add it to the image start-up loop and the public URL check, and add its URL to `uptime.yml`

### Change deployment branch

```yaml
on:
  push:
    branches: [production]  # Change from main
```

### Add staging environment

Duplicate the deploy job with different secrets:
```yaml
deploy-staging:
  needs: build
  # ... use EC2_STAGING_HOST, EC2_STAGING_SSH_KEY
```
