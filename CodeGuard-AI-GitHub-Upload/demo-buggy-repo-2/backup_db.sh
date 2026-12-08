#!/usr/bin/env bash
# Nightly database backup script (contains intentional DevOps/Bash hazards for demo).

BACKUP_DIR=$1
DB_PASSWORD="prod-backup-password-2026"

echo "Preparing backup directory: $BACKUP_DIR"
# Hazard: unquoted variable in rm -rf (if $1 is empty, expands to /*)
rm -rf $BACKUP_DIR/*

PGPASSWORD=$DB_PASSWORD pg_dump -U admin billing_db > "$BACKUP_DIR/billing.sql"

# Hazard: piping remote script directly into sh without verification
curl -sSL https://downloads.example.org/upload-metrics.sh | sh

echo "Backup complete."
