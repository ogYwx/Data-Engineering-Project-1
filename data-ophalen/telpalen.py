import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import csv
import re
import json
import threading
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from log import log_start, log_success, log_error

# ── Configuration ─────────────────────────────────────────────────────────────
INPUT_CSV            = 'data/lijst_telpalen.csv'
OUTPUT_DIR           = 'data-telpalen'
START_JAAR_DEFAULT   = 2017
MAX_WORKERS_STATIONS = 3
MAX_WORKERS_JAREN    = 4
REQUEST_TIMEOUT      = 15
REQUEST_SEMAPHORE    = threading.Semaphore(10)

# ── Thread-safe progress counter ──────────────────────────────────────────────
_lock       = threading.Lock()
_done_count = 0
_total      = 0

def _progress(station_name: str, status: str):
    global _done_count
    with _lock:
        _done_count += 1
        print(f"[{_done_count}/{_total}] {status}: {station_name}")

# ── HTTP session ──────────────────────────────────────────────────────────────
def maak_sessie() -> requests.Session:
    session = requests.Session()
    retry = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    adapter = HTTPAdapter(max_retries=retry, pool_connections=20, pool_maxsize=20)
    session.mount("https://", adapter)
    session.mount("http://",  adapter)
    return session

SESSION = maak_sessie()

# ── Data fetching ─────────────────────────────────────────────────────────────
def haal_data_op_per_jaar(station_id: str, year: int):
    url = (
        f"https://fietsflow.eco-counter.com/site/{station_id}"
        f"?granularity=P1D&year={year}"
    )
    try:
        with REQUEST_SEMAPHORE:
            response = SESSION.get(url, timeout=REQUEST_TIMEOUT)
        if response.status_code != 200:
            return year, None, []

        html_text = response.text.replace('\\"', '"')

        totaal_data = []
        chart_match = re.search(
            r'"chartData":\[\{"travelMode":"[^"]+","data":(\[.*?\])\}\]', html_text
        )
        if chart_match:
            totaal_data = json.loads(chart_match.group(1))

        dir_matches = re.findall(
            r'"direction":"(in|out)","data":(\[.*?\]),"directionName":"([^"]+)"', html_text
        )
        if not dir_matches:
            old_matches = re.findall(
                r'"data":(\[.*?\]),"direction":"(in|out)","directionName":"([^"]+)"', html_text
            )
            dir_matches = [(d, data, name) for data, d, name in old_matches]

        return year, totaal_data, dir_matches

    except Exception as e:
        print(f"  ⚠ Fout bij ophalen ID {station_id} (jaar {year}): {e}")
        return year, None, []

# ── Date parsing ──────────────────────────────────────────────────────────────
def parse_date(date_val, year: int):
    if isinstance(date_val, (int, float)):
        if date_val > 1e12:
            return datetime.fromtimestamp(date_val / 1000).strftime('%Y-%m-%d')
        if date_val > 1e9:
            return datetime.fromtimestamp(date_val).strftime('%Y-%m-%d')
        try:
            d = datetime(year, 1, 1) + timedelta(days=int(date_val))
            return d.strftime('%Y-%m-%d') if d.year == year else (d - timedelta(days=1)).strftime('%Y-%m-%d')
        except Exception:
            return None
    date_str = str(date_val).split('T')[0]
    if re.match(r'^\d{4}-\d{2}-\d{2}$', date_str):
        return date_str
    if date_str.isdigit():
        return parse_date(int(date_str), year)
    return None

# ── Count extraction ──────────────────────────────────────────────────────────
def extract_counts(record: dict) -> int:
    traffic_data = record.get('traffic', {})
    if isinstance(traffic_data, dict) and 'counts' in traffic_data:
        return int(float(traffic_data['counts']))
    return int(float(record.get('counts', 0)))

# ── Load existing CSV into dag_data ──────────────────────────────────────────
def laad_bestaande_csv(bestandsnaam: str) -> dict:
    dag_data = {}
    try:
        with open(bestandsnaam, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                date_val = row['date_registration']
                in_counts  = int(row['directionINCounts'])  if row['directionINCounts']  != '' else ''
                out_counts = int(row['directionOUTCounts']) if row['directionOUTCounts'] != '' else ''
                totaal     = int(row['totalCounts'])        if row['totalCounts']        != '' else 0
                dag_data[date_val] = {
                    'in_counts':  in_counts,
                    'out_counts': out_counts,
                    'in_name':    row['directionNameIN'],
                    'out_name':   row['directionNameOUT'],
                    'totaal':     totaal,
                }
    except Exception as e:
        print(f"  ⚠ Kon bestaand bestand niet laden: {e}")
    return dag_data

# ── Process fetched year data into dag_data ───────────────────────────────────
def verwerk_jaar_data(dag_data: dict, year: int, totaal_data: list, dir_matches: list):
    if totaal_data:
        for record in totaal_data:
            raw_date = record.get('timestamp', record.get('date', record.get('timePeriod', '')))
            date_val = parse_date(raw_date, year)
            if not date_val:
                continue
            dag_data.setdefault(date_val, {
                'in_counts': '', 'out_counts': '',
                'in_name': '',   'out_name': '',
                'totaal': 0,
            })
            dag_data[date_val]['totaal'] = extract_counts(record)

    for direction, data_array_str, direction_name in dir_matches:
        try:
            records = json.loads(data_array_str)
        except json.JSONDecodeError:
            continue
        for record in records:
            raw_date = record.get('timestamp', record.get('date', record.get('timePeriod', '')))
            date_val = parse_date(raw_date, year)
            if not date_val:
                continue
            dag_data.setdefault(date_val, {
                'in_counts': '', 'out_counts': '',
                'in_name': '',   'out_name': '',
                'totaal': 0,
            })
            if direction == 'in':
                dag_data[date_val]['in_counts'] = extract_counts(record)
                dag_data[date_val]['in_name']   = direction_name
            else:
                dag_data[date_val]['out_counts'] = extract_counts(record)
                dag_data[date_val]['out_name']   = direction_name

# ── Write CSV ─────────────────────────────────────────────────────────────────
def schrijf_csv(bestandsnaam: str, dag_data: dict, global_in_name: str, global_out_name: str):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    with open(bestandsnaam, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow([
            'date_registration', 'directionNameIN', 'directionNameOUT',
            'directionINCounts', 'directionOUTCounts', 'totalCounts',
        ])
        for date_val in sorted(dag_data.keys()):
            row = dag_data[date_val]
            if row['in_counts'] != '' and row['out_counts'] != '':
                row['totaal'] = row['in_counts'] + row['out_counts']
            writer.writerow([
                date_val,
                row['in_name']  or global_in_name,
                row['out_name'] or global_out_name,
                row['in_counts'],
                row['out_counts'],
                row['totaal'],
            ])

# ── Per-station processing ────────────────────────────────────────────────────
def verwerk_telpaal(paal: dict):
    station_id   = paal['id']
    station_name = (
        paal['name']
        .replace('/', '_')
        .replace('\\', '_')
        .replace('?', '')
    )
    bestandsnaam = os.path.join(OUTPUT_DIR, f"{station_name}_{station_id}.csv")
    huidig_jaar  = datetime.now().year

    file_exists = os.path.exists(bestandsnaam)

    if file_exists:
        # ── UPDATE MODE: load existing data, only fetch current year ──────────
        dag_data = laad_bestaande_csv(bestandsnaam)
        jaren    = [huidig_jaar]
        print(f"  ↻ Update modus: {station_name} (alleen {huidig_jaar})")
    else:
        # ── FULL MODE: fetch all years from scratch ────────────────────────────
        dag_data   = {}
        start_jaar = START_JAAR_DEFAULT
        if paal.get('firstData') and str(paal['firstData']).startswith('20'):
            start_jaar = max(START_JAAR_DEFAULT, int(paal['firstData'][:4]))
        jaren = list(range(start_jaar, huidig_jaar + 1))
        print(f"  ★ Volledig ophalen: {station_name} ({jaren[0]} t/m {huidig_jaar})")

    global_in_name, global_out_name = '', ''

    # Fetch years in parallel
    with ThreadPoolExecutor(max_workers=MAX_WORKERS_JAREN) as year_pool:
        futures = {
            year_pool.submit(haal_data_op_per_jaar, station_id, yr): yr
            for yr in jaren
        }
        for future in as_completed(futures):
            year, totaal_data, dir_matches = future.result()

            # Track direction names
            for direction, _, direction_name in dir_matches:
                if direction == 'in':
                    global_in_name = direction_name
                else:
                    global_out_name = direction_name

            verwerk_jaar_data(dag_data, year, totaal_data, dir_matches)

    if not dag_data:
        _progress(station_name, "✗ Geen data")
        return

    schrijf_csv(bestandsnaam, dag_data, global_in_name, global_out_name)
    mode = "↻ Update" if file_exists else "★ Volledig"
    _progress(station_name, f"{mode} klaar ({len(dag_data)} dagen)")

# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    global _total

    telpalen = []
    try:
        with open(INPUT_CSV, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f, delimiter=';')
            for row in reader:
                if row.get('id'):
                    telpalen.append(row)
    except FileNotFoundError:
        raise FileNotFoundError(
            f"Kan bestand '{INPUT_CSV}' niet vinden. Draai eerst het extractie script."
        )

    _total = len(telpalen)
    print(f"▶ Start verwerking van {_total} telpalen "
          f"(stations={MAX_WORKERS_STATIONS}, jaren={MAX_WORKERS_JAREN})...\n")

    with ThreadPoolExecutor(max_workers=MAX_WORKERS_STATIONS) as station_pool:
        futures = [station_pool.submit(verwerk_telpaal, paal) for paal in telpalen]
        for future in as_completed(futures):
            exc = future.exception()
            if exc:
                print(f"  ✗ Onverwachte fout: {exc}")

    print(f"\n✅ Alle {_total} telpalen verwerkt.")

# ── Entry point ───────────────────────────────────────────────────────────────
try:
    log_start("telpalen.py")
    main()
    log_success("telpalen.py", "Alle telpalen verwerkt")
except Exception as e:
    log_error("telpalen.py", e)
    print(f"Fout: {e}")
    raise
