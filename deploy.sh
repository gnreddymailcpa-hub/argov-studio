#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
command -v docker >/dev/null || { echo "Install Docker Engine and the Docker Compose plugin first."; exit 1; }
docker compose version >/dev/null
docker info >/dev/null
if [[ ! -f .env ]]; then
 echo "Create a Cloudflare Access app and Tunnel first. See START-HERE.md."
 read -r -p "Studio hostname, e.g. studio.example.com: " host
 read -r -p "Cloudflare Zero Trust team slug only: " team
 read -r -p "Access application audience (AUD): " aud
 read -r -p "Owner email used in Access: " email
 read -r -s -p "Cloudflare tunnel token (hidden): " tunnel
 echo
 [[ "$host" =~ ^[a-z0-9.-]+$ && "$host" == *.* && "$team" =~ ^[a-z0-9-]+$ && "$aud" =~ ^[a-fA-F0-9]{64}$ && "$email" =~ ^[A-Za-z0-9+._-]+@[A-Za-z0-9.-]+$ && "$tunnel" =~ ^[a-zA-Z0-9._+/=-]{30,}$ ]] || { echo "Check the five entries. Nothing was written."; exit 1; }
 printf 'ARGOV_HOST=%s\nACCESS_TEAM=%s\nACCESS_AUD=%s\nARGOV_ADMIN_EMAIL=%s\nTUNNEL_TOKEN=%s\n' "$host" "$team" "$aud" "$email" "$tunnel" > .env
fi
chmod 600 .env
docker compose config --quiet
if [[ -n "$(docker compose ps -q studio)" ]]; then
 docker compose exec -T studio node ops/backup.mjs
fi
docker compose build studio
docker compose run --rm --no-deps -T studio node ops/preflight.mjs
docker compose up -d --wait --wait-timeout 120
docker compose exec -T studio node ops/health.mjs
echo "Local health check passed. Sign in at https://$(sed -n 's/^ARGOV_HOST=//p' .env)/ and verify the owner account."
