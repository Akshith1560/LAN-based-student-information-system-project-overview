#!/usr/bin/env bash
set -euo pipefail
: "${RESTORE_DB:?Use a fresh sis_restore_ database}"
[[ $# == 1 && ${#RESTORE_DB} -le 63 && "$RESTORE_DB" =~ ^sis_restore_[a-z0-9_]+$ && -f "$1" ]]
container=${DB_CONTAINER:-sis-postgres}
umask 077
archive=$(mktemp)
trap 'unlink "$archive"' EXIT
cp -- "$1" "$archive"
# Verify the entire immutable input before starting any database operations.
gpg --batch --status-fd 3 --decrypt "$archive" 3>&1 > /dev/null | grep -Fx '[GNUPG:] DECRYPTION_OKAY' > /dev/null
docker exec "$container" createdb -U postgres "$RESTORE_DB"
gpg --batch --decrypt "$archive" | docker exec -i "$container" pg_restore --exit-on-error --single-transaction --no-owner --no-acl -U postgres -d "$RESTORE_DB"
docker exec "$container" psql -U postgres -d "$RESTORE_DB" -v ON_ERROR_STOP=1 -c 'SELECT count(*) AS students FROM sis_student; SELECT count(*) AS attendance FROM sis_attendance; SELECT count(*) AS scores FROM sis_score;'
