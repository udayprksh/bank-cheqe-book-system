# Shared by backup.sh and restore.sh.
HERE="$(cd "$(dirname "$0")" && pwd)"

compose() {
    docker compose -f "$HERE/compose.yml" --env-file "${ENV_FILE:-$HERE/.env}" "$@"
}

# Writes a dump to the given file and checks that it can be read back.
dump_to() {
    umask 077
    compose exec -T db sh -c 'pg_dump -Fc -U "$POSTGRES_USER" -d "$POSTGRES_DB"' > "$1.partial"
    compose exec -T db pg_restore --list < "$1.partial" > /dev/null
    mv "$1.partial" "$1"
}
