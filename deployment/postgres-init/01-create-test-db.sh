#!/bin/sh
# Runs once, when the database volume is first created.
set -e
createdb --username "$POSTGRES_USER" "${POSTGRES_DB}_test"
