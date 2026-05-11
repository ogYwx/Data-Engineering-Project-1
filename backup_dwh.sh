#!/bin/bash

BACKUP_DIR="/home/vicuser/School/data-engineering-project-i-2025-2026-dep-g20/backup_db"
DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="$BACKUP_DIR/DWH_$DATE.bak"

mkdir -p $BACKUP_DIR

docker exec sqlserver /opt/mssql-tools18/bin/sqlcmd \
  -S localhost -U dbadmin -P "EenSterkWachtwoord!123" \
  -C -Q "BACKUP DATABASE [DWH] TO DISK = '/var/opt/mssql/backup/DWH_$DATE.bak' WITH FORMAT, INIT, COMPRESSION"

# Copy from container to host
docker cp sqlserver:/var/opt/mssql/backup/DWH_$DATE.bak $BACKUP_FILE

echo "Backup opgeslagen: $BACKUP_FILE"

# Bewaar enkel de laatste 7 backups
ls -t $BACKUP_DIR/*.bak | tail -n +8 | xargs -r rm

echo "Oude backups opgeruimd"