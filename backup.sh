#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
if [[ -n "${BACKUP_PASSWORD_FILE:-}" ]]; then
 password=$(cat "$BACKUP_PASSWORD_FILE")
else
 read -rs -p "Backup password (14+ characters): " password; echo
 read -rs -p "Repeat password: " repeat; echo
 [[ "$password" == "$repeat" ]] || exit 1
fi
src=$(docker compose exec -T studio node ops/backup.mjs)
file=$(basename "$src").argov
printf %s "$password" | docker compose exec -T studio node ops/archive.mjs seal "$src" "$src.enc"
docker compose exec -T studio cat "$src.enc" > "$file.part"
mv "$file.part" "$file"
docker compose exec -T studio unlink "$src.enc"
sha256sum "$file" | tee "$file.sha256"
