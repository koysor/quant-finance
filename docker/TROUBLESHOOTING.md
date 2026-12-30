# Troubleshooting Guide

Common issues and solutions for the Docker/EC2 deployment.

On the host, run the `docker-compose` commands from `~/quant-finance/docker`. Compose names the containers (for example `quant-finance-options-1`), so address each app by its service name. Maths Python is a separate Compose project in `~/maths-python/docker`.

## Connection Issues

### "Site can't be reached" / Connection timeout

**Cause:** Security group not allowing traffic on ports 80/443.

**Fix:**
1. EC2 Console → **Security Groups** → Select your group
2. **Edit inbound rules**
3. Add rules: Port `80` and Port `443`, Source `0.0.0.0/0`
4. **Save rules**

Also check that Caddy is running: `docker ps | grep caddy`

### "Not Secure" warning in browser

**Cause:** Caddy has not yet provisioned a TLS certificate, or you are accessing the site via HTTP.

**Fix:**
1. Check Caddy logs for certificate errors: `docker logs quant-finance-caddy-1`
2. Verify ports 80 and 443 are open in the EC2 security group (Caddy needs port 80 for the ACME HTTP-01 challenge)
3. Verify the domain `koysor.duckdns.org` resolves to the correct EC2 IP
4. If nginx was previously installed, ensure it is stopped: `sudo systemctl stop nginx`
5. Wait a minute and retry — initial certificate provisioning takes a few seconds

### IP address changed after reboot

**Cause:** No Elastic IP assigned.

**Fix:**
1. EC2 Console → **Elastic IPs** → **Allocate**
2. Select the IP → **Actions** → **Associate**
3. Choose your instance
4. Update `EC2_HOST` GitHub secret with new IP

---

## Docker Issues

### Check container status

```bash
docker-compose -f docker-compose.prod.yml ps
docker ps -a   # every container on the host, including Maths Python
```

| STATUS | Meaning |
|--------|---------|
| `Up X minutes` | Running normally |
| `Exited (0)` | Stopped gracefully |
| `Exited (1)` | Crashed with error |
| `Restarting` | Crash loop |

### View container logs

```bash
# Last 50 lines
docker-compose -f docker-compose.prod.yml logs --tail 50 quant-finance

# Follow logs in real-time
docker-compose -f docker-compose.prod.yml logs -f options
```

### Container won't start

```bash
# Check the error
docker-compose -f docker-compose.prod.yml logs options

# Look around inside the image
docker-compose -f docker-compose.prod.yml run --rm --entrypoint /bin/bash options
```

### "Port already in use" error

```bash
# Find what's using the port
sudo lsof -i :8501

# Stop the conflicting container
sudo docker stop <container-name>

# Or kill the process
sudo kill <PID>
```

### Container keeps restarting

```bash
# Check logs for the crash reason
docker-compose -f docker-compose.prod.yml logs --tail 100 options

# Common causes:
# - Out of memory (OOM killed)
# - Missing dependencies
# - Application error
```

### Remove and recreate a container

```bash
docker-compose -f docker-compose.prod.yml up -d --force-recreate quant-finance
```

---

## Build Issues

### "Killed" during docker build

**Cause:** Out of memory (t3.micro has only 1GB RAM).

**Fix:** Add swap space:
```bash
sudo dd if=/dev/zero of=/swapfile bs=128M count=16
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile

# Make permanent
echo '/swapfile swap swap defaults 0 0' | sudo tee -a /etc/fstab
```

### "No space left on device"

**Cause:** The root volume is only 8 GB. Each deploy already prunes old Docker images and the build cache, so the usual causes are a large systemd journal or package cache, or images left from a manual run.

**Check without SSH:** run the **EC2 disk report** workflow (`gh workflow run ec2-disk-report.yml`). It only reads, and prints filesystem, Docker, journal and directory sizes to the run summary.

**Fix without SSH:** run the **EC2 disk cleanup** workflow (`gh workflow run ec2-disk-cleanup.yml`). It trims the journal and caps it at 100M (`/etc/systemd/journald.conf.d/size.conf`), clears the dnf cache, and removes unused Docker volumes, keeping `caddy_data`. In November 2026 this freed about 0.8 GB.

**Fix by hand (over SSH):**
```bash
# Shrink the systemd journal and clear the package cache
sudo journalctl --vacuum-size=100M
sudo dnf clean all

# Remove unused images
sudo docker system prune -a

# Check disk usage
df -h

# Remove old images
sudo docker image prune -a
```

### Build takes too long

**Cause:** Rebuilding everything from scratch.

**Fix:** Use layer caching - don't change `pyproject.toml` unless necessary.

---

## SSH/CI-CD Issues

### "Permission denied (publickey)"

**Cause:** SSH key mismatch.

**Fix:**
1. Generate new key locally:
   ```bash
   ssh-keygen -t rsa -b 4096 -f ~/.ssh/quant-finance-deploy -N ""
   ```

2. Add public key to EC2 (via Instance Connect):
   ```bash
   echo "YOUR_PUBLIC_KEY" >> ~/.ssh/authorized_keys
   ```

3. Update `EC2_SSH_KEY` GitHub secret with the private key.

### "Host key verification failed"

**Cause:** EC2 IP changed, SSH remembers old host key.

**Fix (local):**
```bash
ssh-keygen -R 13.50.72.89
```

### GitHub Actions workflow fails

1. Check the logs: `https://github.com/koysor/quant-finance/actions`
2. Common issues:
   - `EC2_HOST` secret incorrect
   - `EC2_SSH_KEY` secret has wrong format
   - EC2 instance stopped. The log shows `dial tcp ***:22: i/o timeout` and nothing runs on the server. Start it in the EC2 console (region `eu-north-1`) → Instances → Instance state → Start instance, then re-run the failed deploy jobs. See [AWS_CLOUD.md](AWS_CLOUD.md#stopped-instance).
   - Security group blocking SSH (port 22)

---

## Caddy / HTTPS Issues

### Certificate not provisioning

**Cause:** Caddy cannot complete the ACME HTTP-01 challenge.

**Fix:**
1. Ensure port 80 is open in the EC2 security group
2. Ensure `koysor.duckdns.org` resolves to the EC2 IP: `nslookup koysor.duckdns.org`
3. Ensure no other service (e.g., nginx) is using port 80: `sudo lsof -i :80`
4. Check Caddy logs: `docker logs quant-finance-caddy-1`

### Certificate rate limited

**Cause:** Let's Encrypt allows max 5 certificates per domain per week. This can happen if the `caddy_data` volume is repeatedly destroyed (e.g., by `docker system prune --volumes`).

**Fix:** Wait until the rate limit resets (1 week). To prevent this, never run `docker system prune` with the `--volumes` flag.

### Caddy container not starting

```bash
# Check Caddy logs
docker logs quant-finance-caddy-1

# Validate Caddyfile syntax
docker run --rm -v $(pwd)/docker/Caddyfile:/etc/caddy/Caddyfile caddy:2-alpine caddy validate --config /etc/caddy/Caddyfile
```

### Reload Caddy after Caddyfile change

```bash
cd ~/quant-finance/docker
docker-compose -f docker-compose.prod.yml exec caddy caddy reload --config /etc/caddy/Caddyfile
```

---

## Application Issues

### Streamlit health check failing

```bash
# Test from within the container (ports are not exposed on host)
cd ~/quant-finance/docker
docker-compose -f docker-compose.prod.yml exec -T quant-finance curl -f http://localhost:8501/quant/_stcore/health

# Should return: ok
# The other apps use /options, /fixed-income and /portfolio in place of /quant
```

### App loads but shows error

```bash
# Check application logs
docker-compose -f docker-compose.prod.yml logs -f quant-finance

# Common causes:
# - Missing Python dependencies
# - File not found errors
# - Import errors
```

### App is slow

**Causes:**
- t3.micro has limited CPU/RAM
- Multiple apps competing for resources

**Fixes:**
- Upgrade to t3.small (~$15/month)
- Or stop unused apps:
  ```bash
  docker-compose -f docker-compose.prod.yml stop fixed-income portfolio-management
  ```

---

## Useful Commands Reference

### Docker

```bash
# List running containers
docker ps

# Stop, start or restart the apps
docker-compose -f docker-compose.prod.yml stop
docker-compose -f docker-compose.prod.yml start
docker-compose -f docker-compose.prod.yml restart quant-finance

# Remove all stopped containers
docker container prune

# Remove all unused images
docker image prune -a

# Check disk usage
docker system df
```

### System

```bash
# Check memory usage
free -h

# Check disk usage
df -h

# Check running processes
top

# Check what's using a port
sudo lsof -i :8501
```

### Logs

```bash
# Container logs
docker-compose -f docker-compose.prod.yml logs --tail 100 <service-name>

# System logs
sudo journalctl -u docker
```

---

## Quick Recovery

If everything is broken, start fresh using pre-built images:

```bash
# Stop and remove all containers
sudo docker stop $(sudo docker ps -aq)
sudo docker rm $(sudo docker ps -aq)

# Remove all images (but keep caddy_data volume for certificates)
sudo docker rmi $(sudo docker images -q)

# Pull and run via docker-compose
cd ~/quant-finance
git pull
docker volume create caddy_data 2>/dev/null || true
cd docker
docker pull ghcr.io/koysor/quant-finance/quant-finance:latest
docker pull ghcr.io/koysor/quant-finance/options:latest
docker pull ghcr.io/koysor/quant-finance/fixed-income:latest
docker pull ghcr.io/koysor/quant-finance/portfolio-management:latest
docker pull ghcr.io/koysor/maths-python:latest
docker pull caddy:2-alpine
docker-compose -f docker-compose.prod.yml up -d
```

---

## Getting Help

1. Check container logs first: `docker-compose -f docker-compose.prod.yml logs <service-name>`
2. Check AWS EC2 console for instance status
3. Check GitHub Actions for CI/CD errors
4. Verify security group rules allow traffic
