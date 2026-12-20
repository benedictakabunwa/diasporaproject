#!/usr/bin/env bash
# Encrypted PostgreSQL backup script for Diaspora Project Hub (DPH).
# Intended for cron/ECS scheduled task outside the application container.
set -euo pipefail

TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP_DIR="${BACKUP_DIR:-/var/backups/dph}"
S3_BACKUP_BUCKET="${S3_BACKUP_BUCKET:-dph-prod-db-backups-af-south-1}"
PGHOST="${PGHOST:-127.0.0.1}"
PGPORT="${PGPORT:-5432}"
PGUSER="${PGUSER:-dph_backup}"
PGDATABASE="${PGDATABASE:-dph_core}"

mkdir -p "$BACKUP_DIR"
DUMP_FILE="${BACKUP_DIR}/dph_core_${TIMESTAMP}.dump"

echo "[$(date -u +%FT%TZ)] Starting pg_dump for ${PGDATABASE}..."
pg_dump --format=custom --no-owner --no-acl -h "$PGHOST" -p "$PGPORT" -U "$PGUSER" -f "$DUMP_FILE" "$PGDATABASE"
sha256sum "$DUMP_FILE" > "${DUMP_FILE}.sha256"

if command -v aws >/dev/null 2>&1; then
  aws s3 cp "$DUMP_FILE" "s3://${S3_BACKUP_BUCKET}/daily/$(basename "$DUMP_FILE")" --sse aws:kms
  aws s3 cp "${DUMP_FILE}.sha256" "s3://${S3_BACKUP_BUCKET}/daily/$(basename "${DUMP_FILE}.sha256")" --sse aws:kms
  echo "[$(date -u +%FT%TZ)] Uploaded encrypted backup to s3://${S3_BACKUP_BUCKET}/daily/."
fi

# Retain 7 days locally
find "$BACKUP_DIR" -type f -name "dph_core_*.dump*" -mtime +7 -delete
