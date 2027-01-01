#!/bin/sh
# Usage: backup.sh <folder>. Dumps the database while the system is running.
set -eu
. "$(dirname "$0")/lib.sh"

[ $# -eq 1 ] || { echo "Usage: $0 <backup folder>" >&2; exit 2; }
mkdir -p "$1"
file="$1/cheque-$(date -u +%Y%m%dT%H%M%SZ).dump"
dump_to "$file"
echo "Backup written: $file"
echo "It holds customer names. The account encryption keys are not in it: store them separately."
