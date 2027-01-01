#!/bin/sh
# Usage: restore.sh <dump file> <safety backup folder>
# REPLACES the database. Read "Restore" in docs/DEPLOYMENT.md first: a restore can put serial
# counters back behind serials that were already printed.
set -eu
. "$(dirname "$0")/lib.sh"

[ $# -eq 2 ] && [ -f "$1" ] || { echo "Usage: $0 <dump file> <safety backup folder>" >&2; exit 2; }
compose exec -T db pg_restore --list < "$1" > /dev/null

printf 'This replaces every record with the contents of %s.\nType RESTORE to continue: ' "$1"
read -r answer
[ "$answer" = "RESTORE" ] || { echo "Nothing was changed."; exit 1; }

compose stop web backend
mkdir -p "$2"
safety="$2/before-restore-$(date -u +%Y%m%dT%H%M%SZ).dump"
dump_to "$safety"
echo "The database as it was is saved in $safety"

compose exec -T db sh -c 'dropdb --force -U "$POSTGRES_USER" "$POSTGRES_DB" &&
    createdb -U "$POSTGRES_USER" "$POSTGRES_DB"'
compose exec -T db sh -c \
    'pg_restore --exit-on-error --single-transaction -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < "$1"

# Before anyone can sign in: stop printing until the serials are reconciled, and end old sessions.
compose exec -T db sh -c 'psql -q -v ON_ERROR_STOP=1 --single-transaction -U "$POSTGRES_USER" -d "$POSTGRES_DB"' <<'SQL'
UPDATE serial_sequence_controls
   SET active = false, version = version + 1, updated_by = NULL, updated_at = now();
INSERT INTO audit_events (event_type, entity_type, reason)
VALUES ('DATABASE_RESTORED', 'SERIAL_SEQUENCE',
        'Restored from backup; both sequences paused until serials are reconciled');
DELETE FROM user_sessions;
SQL

# --no-build: a recovery runs the version already deployed.
compose up -d --wait --no-build
echo "Restored. BOTH SERIAL SEQUENCES ARE PAUSED. Reconcile before resuming them."
