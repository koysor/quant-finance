#!/usr/bin/env bash
# Run on the EC2 host by .github/workflows/deploy-ec2.yml:
#
#   deploy.sh deploy|check|rollback <commit SHA>
#
# The workflow runs a copy taken from the commit being deployed, so a rollback
# that moves the checkout cannot change the script while it is running.
set -euo pipefail

REPO_DIR=$HOME/quant-finance
# "<SHA being deployed> <commit deployed before it>", once containers can change
STATE=$HOME/.deploy-quant-finance
REGISTRY=ghcr.io/koysor/quant-finance
APPS=(quant-finance options fixed-income portfolio-management)
# Each app is served under its own path, so its health endpoint is too
declare -A BASE_PATHS=(
    [quant-finance]=quant
    [options]=options
    [fixed-income]=fixed-income
    [portfolio-management]=portfolio
)

compose() { docker-compose -f docker-compose.prod.yml "$@"; }

# One deploy at a time on this host, whichever repository it comes from, so one
# cannot prune images another has pulled but not yet started
lock() {
    exec 9>"$HOME/.deploy.lock"
    flock -w 900 9
}

start() {
    compose up -d --remove-orphans
    # git replaced the Caddyfile, but a running container still has the old
    # file mounted, so Caddy is always recreated
    compose up -d --no-deps --force-recreate caddy
}

deploy() {
    local sha=$1 previous app container
    local -A running=()
    lock
    rm -f "$STATE"
    cd "$REPO_DIR"
    previous=$(git rev-parse HEAD)

    # Note the image each app is running, to roll back to
    cd docker
    for app in "${APPS[@]}"; do
        container=$(compose ps -q "$app" 2>/dev/null) || container=""
        if [ -n "$container" ]; then
            running[$app]=$(docker inspect -f '{{.Image}}' "$container")
        fi
    done

    cd "$REPO_DIR"
    git reset --hard "$sha"
    cd docker
    export IMAGE_TAG=$sha

    # The apps keep running until the new images are on the host, so a failed
    # pull leaves the site up.  Only containers of the legacy 'docker' project
    # are stopped here, as they would hold the ports.
    docker-compose -p docker -f docker-compose.prod.yml down --remove-orphans 2>/dev/null || true

    # Stop nginx if previously installed (Caddy handles the reverse proxy)
    sudo systemctl stop nginx 2>/dev/null || true
    sudo systemctl disable nginx 2>/dev/null || true

    # The certificate volume is external, so pruning leaves it alone
    docker volume create caddy_data >/dev/null 2>&1 || true

    # Free disk space.  Running containers and their images are left alone.
    docker system prune -af || true
    docker builder prune -af || true
    sudo rm -rf /tmp/* 2>/dev/null || true

    # Tag after pruning, which would otherwise remove the unused tags
    for app in "${!running[@]}"; do
        docker tag "${running[$app]}" "$REGISTRY/$app:rollback"
    done

    for app in "${APPS[@]}"; do
        docker pull "$REGISTRY/$app:$sha"
    done
    docker pull caddy:2-alpine

    # Caddy mounts the flash cards site from here (published by the
    # quant-finance-flash-cards deploy).  Create it first, or Docker creates it
    # owned by root and that deploy cannot write to it.
    mkdir -p "$HOME/flashcards-site" "$HOME/volatility-data"

    # From here the running containers change.  Rolling back needs an earlier
    # image for every app.
    if [ "${#running[@]}" -eq "${#APPS[@]}" ]; then
        echo "$sha $previous" >"$STATE"
    fi
    start
}

# Wait up to a minute for a command to succeed
wait_for() {
    local attempt
    for attempt in $(seq 1 20); do
        if "$@" >/dev/null 2>&1; then
            return 0
        fi
        sleep 3
    done
    echo "Failed after $attempt attempts: $*"
    return 1
}

check() {
    local app
    cd "$REPO_DIR/docker"
    for app in "${APPS[@]}"; do
        if ! wait_for compose exec -T "$app" curl -f "http://localhost:8501/${BASE_PATHS[$app]}/_stcore/health"; then
            compose logs --tail 50 "$app" || true
            return 1
        fi
        echo "$app OK"
    done

    if ! wait_for curl -sf -o /dev/null http://localhost:80; then
        compose logs --tail 50 caddy || true
        return 1
    fi
    echo "Caddy OK"

    # Flash cards are static files served by Caddy (skipped until the
    # quant-finance-flash-cards deploy has published a site)
    if [ -e "$HOME/flashcards-site/current" ]; then
        for app in flashcards/ flashcards/graph; do
            wait_for curl -sf -o /dev/null --resolve koysor.duckdns.org:443:127.0.0.1 \
                "https://koysor.duckdns.org/$app"
            echo "$app OK"
        done
        # Those requests should have been logged.  Only a warning, and no
        # figures, as the workflow's output is public.
        if compose exec -T caddy test -s /var/log/caddy/flashcards-access.log; then
            echo "Flash cards access log OK"
        else
            echo "WARNING: nothing in the flash cards access log"
        fi
    fi
}

rollback() {
    local sha=$1 deployed="" previous=""
    lock
    if [ -f "$STATE" ]; then
        read -r deployed previous <"$STATE"
    fi
    if [ "$deployed" != "$sha" ]; then
        echo "The containers were not changed, or there is nothing to roll back to"
        return 0
    fi
    echo "Rolling back to $previous"
    cd "$REPO_DIR"
    git reset --hard "$previous"
    cd docker
    export IMAGE_TAG=rollback
    start
    check
}

case "${1:-}" in
deploy | check | rollback) "$1" "${2:?commit SHA}" ;;
*)
    echo "usage: $0 deploy|check|rollback <commit SHA>" >&2
    exit 2
    ;;
esac
