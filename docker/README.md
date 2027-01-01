# Docker Deployment Guide

This directory contains Docker configurations for deploying the Quantitative Finance Streamlit applications.

## Available Applications

| Application | Dockerfile | Port | URL Path | Description |
|-------------|------------|------|----------|-------------|
| Quantitative Finance | `Dockerfile.quant-finance` | 8501 | `/quant/` | Stochastic processes, Greeks, volatility modelling, risk management |
| Options | `Dockerfile.options` | 8502 | `/options/` | Options pricing models, binomial trees, Black-Scholes |
| Fixed Income | `Dockerfile.fixed-income` | 8503 | `/fixed-income/` | Fixed income securities |
| Portfolio Management | `Dockerfile.portfolio-management` | 8504 | `/portfolio/` | Modern Portfolio Theory, CAPM, alpha analysis |

## Live URLs

| App | URL |
|-----|-----|
| Quant Finance | https://koysor.duckdns.org/quant/ |
| Options | https://koysor.duckdns.org/options/ |
| Fixed Income | https://koysor.duckdns.org/fixed-income/ |
| Portfolio Management | https://koysor.duckdns.org/portfolio/ |
| Maths Python | https://koysor.duckdns.org/maths/ |
| Flash Cards | https://koysor.duckdns.org/flashcards/ |

All traffic is served over HTTPS via a [Caddy](https://caddyserver.com/) reverse proxy with automatic Let's Encrypt certificates.

## Production Architecture

In production, a Caddy reverse proxy sits in front of all Streamlit containers. Apps are not exposed directly on host ports — all traffic goes through Caddy on ports 80 (HTTP, redirects to HTTPS) and 443 (HTTPS).

```
Internet (HTTPS :443)
        │
   ┌────▼─────┐
   │   Caddy   │  Automatic Let's Encrypt certificates
   │  (proxy)  │  HTTP → HTTPS redirect
   └────┬──────┘
        ├──► quant-finance:8501      /quant/
        ├──► options:8501            /options/
        ├──► fixed-income:8501       /fixed-income/
        ├──► portfolio-management:8501  /portfolio/
        ├──► host:8505               /maths/
        └──► static files            /flashcards/
```

### How It Works

- All Streamlit containers run on port 8501 internally and use `expose` (Docker network only, not on host)
- Non-root apps set `STREAMLIT_SERVER_BASE_URL_PATH` so Streamlit generates correct internal URLs for their path prefix
- Caddy handles TLS termination, certificate renewal, WebSocket upgrades, and path-based routing
- The `Caddyfile` in this directory defines all routing rules
- Certificate data is stored in the `caddy_data` Docker volume (persists across deployments)

## Local Development

### Build and Run All Applications

To build all five images exactly as CI does (the base, then each app on top of it), use the bake file:

```bash
docker buildx bake -f docker/docker-bake.hcl --load
```

Or build step by step. The app Dockerfiles depend on a shared base image that must be built first:

```bash
# From the repository root directory

# 1. Build the shared base image (contains Python deps + src/)
docker build -f docker/Dockerfile.base -t quant-finance-base .

# 2. Build and start all app containers
cd docker
docker-compose up --build

# Run in detached mode
docker-compose up --build -d

# Stop all containers
docker-compose down
```

**Local URLs:**
- Quantitative Finance: http://localhost:8501/quant/
- Options: http://localhost:8502/options/
- Fixed Income: http://localhost:8503/fixed-income/
- Portfolio Management: http://localhost:8504/portfolio/

### Build Individual Images

```bash
# From the repository root directory

# Build base first (required by all app images)
docker build -f docker/Dockerfile.base -t quant-finance-base .

# Then build individual app images
docker build -f docker/Dockerfile.quant-finance -t quant-finance-app .
docker build -f docker/Dockerfile.options -t options-app .
docker build -f docker/Dockerfile.fixed-income -t fixed-income-app .
docker build -f docker/Dockerfile.portfolio-management -t portfolio-management-app .
```

### Run Individual Containers

```bash
docker run -d -p 8501:8501 --name quant-finance quant-finance-app
docker run -d -p 8502:8501 --name options options-app
docker run -d -p 8503:8501 --name fixed-income fixed-income-app
docker run -d -p 8504:8501 --name portfolio portfolio-management-app
```

## AWS EC2 Deployment

The apps are deployed on an AWS EC2 t3.micro instance (2 vCPU burstable, 1 GiB RAM) in `eu-north-1` (Stockholm). The AWS account is on a paid plan; see [AWS_CLOUD.md](AWS_CLOUD.md) for details.

### Manual Deployment

1. **SSH into EC2 (via EC2 Instance Connect)**
   - Go to EC2 Console → Instances → Select instance → Connect → EC2 Instance Connect

2. **Install Docker (first time only)**
   ```bash
   sudo dnf update -y
   sudo dnf install -y docker git
   sudo systemctl start docker
   sudo systemctl enable docker
   sudo usermod -aG docker ec2-user
   ```

3. **Clone and deploy**
   ```bash
   git clone https://github.com/koysor/quant-finance.git
   cd quant-finance/docker
   docker volume create caddy_data
   docker-compose -f docker-compose.prod.yml up -d
   ```

### Update Deployed Apps (Automated - Recommended)

Simply push to the `main` branch. GitHub Actions will:
1. Build the Docker images on GitHub runners and push them to GHCR
2. Start each image and run its pages
3. SSH into EC2, pull the new images and restart the containers
4. Check the apps on the server and at their public URLs, rolling back if a check fails

```bash
git push origin main
# Monitor at: https://github.com/koysor/quant-finance/actions
```

### Update Deployed Apps (Manual - Using Pre-Built Images)

If you need to manually update the EC2 deployment using images from GHCR:

```bash
cd ~/quant-finance
git pull
cd docker
docker volume create caddy_data 2>/dev/null || true
docker-compose -f docker-compose.prod.yml pull
docker-compose -f docker-compose.prod.yml up -d
```

This starts the newest images built from main. To run a particular build, check out its commit and set `IMAGE_TAG` to the full SHA for both `docker-compose` commands. Maths Python is deployed from its own repository.

## GitHub Container Registry (GHCR)

Docker images are built on GitHub-hosted runners and published to [GitHub Container Registry](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry) (GHCR). The packages are publicly visible at:

**https://github.com/koysor?tab=packages&visibility=public**

### Available Images

| Image | Pull Command |
|-------|--------------|
| Base (shared deps) | `docker pull ghcr.io/koysor/quant-finance/base:latest` |
| Quant Finance | `docker pull ghcr.io/koysor/quant-finance/quant-finance:latest` |
| Options | `docker pull ghcr.io/koysor/quant-finance/options:latest` |
| Fixed Income | `docker pull ghcr.io/koysor/quant-finance/fixed-income:latest` |
| Portfolio Management | `docker pull ghcr.io/koysor/quant-finance/portfolio-management:latest` |

### Why Pre-Built Images?

Building Docker images on the EC2 t3.micro instance has several drawbacks:

1. **Resource constraints** - The t3.micro has only 1GB RAM and limited CPU. Building images with large dependencies (NumPy, SciPy, Pandas) frequently causes out-of-memory errors and very slow builds.

2. **Disk space** - Building images requires significant temporary disk space for layers and caches. An EC2 instance's default 8GB root volume fills up quickly, causing failed builds.

3. **Build time** - Builds that take seconds on a modern laptop can take 10+ minutes on t3.micro, during which the applications are unavailable.

4. **Reliability** - Pre-built images are tested and verified before deployment. If an image fails to build on GitHub Actions, it won't be deployed, preventing broken deployments.

By building on GitHub's runners (which have 7GB RAM and fast CPUs) and pushing to GHCR, the EC2 instance only needs to pull the pre-built images—a fast and reliable operation.

### Image Tags

Each image is tagged with:
- `latest` - Updated by every deploy from the `main` branch
- `<sha>` - The full Git commit SHA; deploys use this tag

## CI/CD with GitHub Actions

Automatic deployment on a push to `main`, unless it changes only notebooks, the library docs, tests or Markdown.

### Setup

1. **Add GitHub Secrets** (Settings → Secrets → Actions):

   | Secret | Value |
   |--------|-------|
   | `EC2_HOST` | `13.50.72.89` |
   | `EC2_SSH_KEY` | Contents of your `.pem` file |

   Also add the repository **variable** `EC2_HOST_KEY`: the first two fields of
   `/etc/ssh/ssh_host_ed25519_key.pub` on the instance.

2. **Push to deploy**
   ```bash
   git add .
   git commit -m "Your changes"
   git push origin main
   ```

3. **Monitor** at https://github.com/koysor/quant-finance/actions

### How It Works

The workflow at `.github/workflows/deploy-ec2.yml`:

1. **Checks** - Ruff, mypy and the pytest suite; a failure stops the build and deploy
2. **Build** - The shared base image and four app images, in one [bake](docker-bake.hcl) run, pushed to GHCR
3. **Start the images** - Each app image is started and every page run inside it ([`smoke_pages.py`](smoke_pages.py))
4. **Deploy to EC2** - [`deploy.sh`](deploy.sh) pulls the images, then restarts the containers; one deploy at a time
5. **Health checks** - On the server and at the public URLs; a failure rolls back to the previous images

[DEPLOY-EC2.md](../.github/workflows/DEPLOY-EC2.md) explains each step, the rollback and the uptime check.

### Production vs Local Docker Compose

| File | Purpose | Images |
|------|---------|--------|
| `docker-compose.yml` | Local development | Builds from Dockerfiles |
| `docker-compose.prod.yml` | Production (EC2) | Pulls from GHCR |

The production compose file uses pre-built images and includes Caddy for HTTPS:

```yaml
services:
  caddy:
    image: caddy:2-alpine
    ports:
      - "80:80"
      - "443:443"
  quant-finance:
    image: ghcr.io/koysor/quant-finance/quant-finance:latest
    expose:
      - "8501"
```

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `STREAMLIT_SERVER_HEADLESS` | Run without browser | `true` |
| `STREAMLIT_SERVER_PORT` | Application port | `8501` |
| `STREAMLIT_SERVER_ADDRESS` | Bind address | `0.0.0.0` |
| `STREAMLIT_SERVER_BASE_URL_PATH` | URL subpath for reverse proxy routing | App-specific (e.g., `quant`, `options`) |

### Health Checks

All Dockerfiles include health checks using the app's base URL path:

- **Endpoint:** `/<baseUrlPath>/_stcore/health` (e.g., `/quant/_stcore/health`)
- **Interval:** 30 seconds
- **Timeout:** 10 seconds
- **Retries:** 3

### Security

- Images run as non-root user (`appuser`)
- Only necessary files are copied (see `.dockerignore`)
- No secrets stored in images
- Streamlit ports are not exposed on the host (only accessible via Caddy)
- All traffic encrypted via HTTPS (TLS 1.2+)

## Troubleshooting

On the host, run these from `~/quant-finance/docker`. Compose names the containers (for example `quant-finance-options-1`), so address each app by its service name.

### Check container status
```bash
docker-compose -f docker-compose.prod.yml ps
```

### View logs
```bash
docker-compose -f docker-compose.prod.yml logs quant-finance
docker-compose -f docker-compose.prod.yml logs -f options  # follow logs
```

### Restart a container
```bash
docker-compose -f docker-compose.prod.yml restart quant-finance
```

### Health check failing
```bash
for app in quant-finance:quant options:options fixed-income:fixed-income portfolio-management:portfolio; do
  docker-compose -f docker-compose.prod.yml exec -T "${app%:*}" curl -f "http://localhost:8501/${app#*:}/_stcore/health"
done
```

### Check Caddy status
```bash
docker-compose -f docker-compose.prod.yml logs caddy
curl -sf -o /dev/null http://localhost:80 && echo "Caddy OK"
```

### Out of memory

The t3.micro has 1GB RAM. If builds fail:
```bash
# Add swap space
sudo dd if=/dev/zero of=/swapfile bs=128M count=16
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
```

## Custom Domain Setup (DuckDNS)

Free domain via [DuckDNS](https://www.duckdns.org).

### Step 1: Register Domain

1. Go to https://www.duckdns.org
2. Sign in with Google/GitHub
3. Create a subdomain (e.g., `koysor`)
4. Enter your EC2 IP: `13.50.72.89`
5. Click **update ip**

### Step 2: Test It

Wait 1-2 minutes, then access:

| App | URL |
|-----|-----|
| Quant Finance | https://koysor.duckdns.org/quant/ |
| Options | https://koysor.duckdns.org/options/ |
| Fixed Income | https://koysor.duckdns.org/fixed-income/ |
| Portfolio Management | https://koysor.duckdns.org/portfolio/ |
| Maths Python | https://koysor.duckdns.org/maths/ |

### Step 3: Reverse Proxy and HTTPS (Caddy)

HTTPS is handled automatically by the Caddy reverse proxy in `docker-compose.prod.yml`. Caddy:

- Provisions free Let's Encrypt TLS certificates automatically
- Redirects HTTP to HTTPS
- Handles WebSocket upgrades for Streamlit
- Routes path-based URLs to the correct container

**Configuration:** The routing rules are defined in `docker/Caddyfile`.
Caddy also answers `/robots.txt` itself, allowing search engines in and naming the flash cards' sitemap.

**Certificates:** Stored in the `caddy_data` Docker volume. This volume is declared as `external` so it survives `docker system prune`. Create it once before first deployment:

```bash
docker volume create caddy_data
```

#### Flash card access log

To show how much the flash cards are read, Caddy records each request for a page under `/flashcards/` (not the stylesheets or scripts, and nothing from the apps) as a line of JSON in `/var/log/caddy/flashcards-access.log`, on the `caddy_logs` volume. Visitors' addresses are cut to their first 24 bits (IPv4) or 48 bits (IPv6), and cookies are left out. The file is rolled and compressed at 10 MB and five old files are kept, so it cannot fill the disk.

To read it all, on the server:

```bash
docker exec quant-finance-caddy-1 sh -c 'cd /var/log/caddy && cat flashcards-access.log && for f in flashcards-access-*.gz; do [ ! -e "$f" ] || zcat "$f"; done'
```

The lines include requests that are not readers: search engine and other bots, the [uptime check](../.github/workflows/DEPLOY-EC2.md#uptime) and each deployment's health checks. Filter them out by `User-Agent` and status before counting page views.

**EC2 Security Group:** Ensure ports 80 and 443 are open for inbound traffic:

| Port | Protocol | Source | Purpose |
|------|----------|--------|---------|
| 80 | TCP | `0.0.0.0/0` | HTTP (ACME challenge + redirect to HTTPS) |
| 443 | TCP | `0.0.0.0/0` | HTTPS (application traffic) |

Ports 8501-8505 can optionally be removed from the security group as they are no longer needed externally.

**First-time setup notes:**
- If nginx was previously installed, stop and disable it first: `sudo systemctl stop nginx && sudo systemctl disable nginx`
- Initial certificate provisioning takes a few seconds on first `docker-compose up`
- Caddy handles certificate renewal automatically (no cron jobs needed)

### Update DuckDNS IP When It Changes

If your EC2 IP changes (e.g., after reboot without Elastic IP):

1. Go to https://www.duckdns.org
2. Update the IP for your subdomain
3. Update `EC2_HOST` GitHub secret

## Cost

The AWS free tier has ended; the account is on a paid plan and billed pay-as-you-go. Check actual spend in Billing and Cost Management → Cost Explorer.

| Resource | Billing |
|----------|---------|
| EC2 t3.micro | Hourly while running |
| EBS volume | Monthly, even while the instance is stopped |
| Public IPv4 / Elastic IP | Hourly while allocated |
| DuckDNS domain | Free |
| Let's Encrypt SSL | Free |
