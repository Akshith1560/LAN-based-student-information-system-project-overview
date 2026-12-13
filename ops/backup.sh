#!/usr/bin/env bash
set -euo pipefail
umask 077
: "${BACKUP_DIR:?Set an existing backup directory}" "${RECIPIENT:?Set the encryption key fingerprint}"
[[ -d "$BACKUP_DIR" && "$RECIPIENT" =~ ^[A-Fa-f0-9]{40}$ ]]
exec 9>"$BACKUP_DIR/.sis.lock"
flock -n 9 || { echo "Backup already running" >&2; exit 1; }
[[ "${PGDATABASE:-sis}" =~ ^[a-zA-Z_][a-zA-Z0-9_]*$ ]]
target="$BACKUP_DIR/sis-$(date -u +%Y%m%dT%H%M%SZ).dump.gpg"
tmp=$(mktemp "$BACKUP_DIR/.incomplete.XXXXXXXX")
trap 'unlink "$tmp"' EXIT
docker exec "${DB_CONTAINER:-sis-postgres}" pg_dump -U postgres -d "${PGDATABASE:-sis}" -Fc --exclude-table-data=sis_session --exclude-table-data=sis_bucket |
 gpg --batch --yes --encrypt --recipient "$RECIPIENT" --output "$tmp"
sync "$tmp"
ln "$tmp" "$target"
sync -f "$BACKUP_DIR"
echo "$target"
