#!/usr/bin/env bash
set -euo pipefail
file=$(realpath "$1")
[[ -f "$file" && -f "$file.sha256" ]]
[[ "$(sha256sum < "$file" | cut -d' ' -f1)" == "$(cut -d' ' -f1 < "$file.sha256")" ]] || { echo "Checksum mismatch"; exit 1; }
cd "$(dirname "$0")"
read -rs -p "Backup password: " password; echo
read -r -p "Type RESTORE to replace current Studio data: " confirm
[[ "$confirm" == RESTORE ]] || exit 1
name="restore-$(date +%s)-$$"
run=(docker compose run --rm --no-deps -T)
"${run[@]}" studio sh -ec 'umask 077; set -C; cat > "$1"' sh "/backups/$name.enc" < "$file"
printf %s "$password" | "${run[@]}" studio node ops/archive.mjs open "/backups/$name.enc" "/backups/$name.sqlite"
docker compose stop studio
"${run[@]}" -e RESTORE_CONFIRM=RESTORE studio node ops/restore.mjs "$name.sqlite"
docker compose up -d --wait --wait-timeout 120
docker compose exec -T studio node ops/backup.mjs
"${run[@]}" studio sh -ec 'unlink "$1"; unlink "$2"' sh "/backups/$name.enc" "/backups/$name.sqlite"
