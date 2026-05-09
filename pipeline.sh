#!/bin/bash

BASE=/home/vicuser/School/data-engineering-project-i-2025-2026-dep-g20
LOGS=$BASE/logs
VENV=$BASE/.venv/bin/python3
DATE=$(date +%Y-%m-%d)

run_step() {
    local step=$1
    local name=$2
    local cmd=$3
    local log=$4

    echo ""
    echo "--- [$step] $name ---"
    echo "Started at: $(date +%H:%M:%S)"
    
    $cmd >> $log 2>&1
    
    if [ $? -eq 0 ]; then
        echo "✓ $name finished successfully at $(date +%H:%M:%S)"
    else
        echo "✗ $name FAILED at $(date +%H:%M:%S) — check $log"
        exit 1
    fi

    sleep 2
}

echo "=== Starting full pipeline: $DATE ==="
echo "======================================="

run_step "1/5" "bluebike.py" \
    "$VENV $BASE/data-ophalen/bluebike.py" \
    "$LOGS/bluebike_$DATE.log"

run_step "2/5" "bluebikeBijNmbsStations.py" \
    "$VENV $BASE/data-ophalen/bluebikeBijNmbsStations.py" \
    "$LOGS/bluebikeBijNmbs_$DATE.log"

run_step "3/5" "weerdata.py" \
    "$VENV $BASE/data-ophalen/weerdata.py" \
    "$LOGS/weerdata_$DATE.log"

run_step "4a/5" "raw_to_csv.py" \
    "$VENV $BASE/data-ophalen/raw_to_csv.py" \
    "$LOGS/telpalen_ophalen_$DATE.log"

run_step "4b/5" "telpalen.py" \
    "$VENV $BASE/data-ophalen/telpalen.py" \
    "$LOGS/telpalen_$DATE.log"

run_step "4c/5" "loc_telpalen.py" \
    "$VENV $BASE/data-ophalen/loc_telpalen.py" \
    "$LOGS/telpalen_locatie_$DATE.log"

cd $BASE
run_step "5/5" "update_db.py" \
    "$VENV $BASE/DWH/update_db.py" \
    "$LOGS/update_db_$DATE.log"

echo ""
echo "======================================="
echo "=== Pipeline done: $(date +%Y-%m-%d_%H-%M-%S) ==="
