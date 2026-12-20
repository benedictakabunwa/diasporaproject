#!/usr/bin/env bash
# Verified PostgreSQL restore drill script for Diaspora Project Hub (DPH).
set -euo pipefail

if [ $# -lt 2 ]; then
  echo "Usage: $0 <dump_file.dump> <target_database>"
  exit 1
fi

DUMP_FILE="$1"
TARGET_DB="$2"
PGHOST="${PGHOST:-127.0.0.1}"
PGPORT="${PGPORT:-5432}"
PGUSER="${PGUSER:-dph_admin}"

if [ -f "${DUMP_FILE}.sha256" ]; then
  sha256sum -c "${DUMP_FILE}.sha256"
fi

echo "[$(date -u +%FT%TZ)] Restoring ${DUMP_FILE} into ${TARGET_DB}..."
pg_restore --clean --if-exists --no-owner --no-acl -h "$PGHOST" -p "$PGPORT" -U "$PGUSER" -d "$TARGET_DB" "$DUMP_FILE"
echo "[$(date -u +%FT%TZ)] Restore completed. Run 'alembic current' and ledger balance verification."
