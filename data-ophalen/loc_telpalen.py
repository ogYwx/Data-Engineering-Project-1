import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import csv
import requests
import re
import json
from datetime import datetime, timedelta
from log import log_start, log_success, log_error

INPUT_CSV = 'data/lijst_telpalen.csv'

def haal_data_op_per_jaar(station_id, year):
    url = f"https://fietsflow.eco-counter.com/site/{station_id}?granularity=P1D&year={year}"
    try:
        response = requests.get(url, timeout=10)
        if response.status_code != 200:
            return None, []
        html_text = response.text.replace('\\"', '"')
        totaal_data = []
        chart_match = re.search(r'"chartData":\[\{"travelMode":"[^"]+","data":(\[.*?\])\}\]', html_text)
        if chart_match:
            totaal_data = json.loads(chart_match.group(1))
        dir_matches = re.findall(r'"direction":"(in|out)","data":(\[.*?\]),"directionName":"([^"]+)"', html_text)
        if not dir_matches:
            old_matches = re.findall(r'"data":(\[.*?\]),"direction":"(in|out)","directionName":"([^"]+)"', html_text)
            dir_matches = [(d, data, name) for data, d, name in old_matches]
        return totaal_data, dir_matches
    except Exception as e:
        print(f"Fout bij ophalen ID {station_id} (jaar {year}): {e}")
        return None, []

def parse_date(date_val, year):
    if isinstance(date_val, (int, float)):
        if date_val > 1e12:
            return datetime.fromtimestamp(date_val / 1000).strftime('%Y-%m-%d')
        elif date_val > 1e9:
            return datetime.fromtimestamp(date_val).strftime('%Y-%m-%d')
        else:
            try:
                d = datetime(year, 1, 1) + timedelta(days=int(date_val))
                return d.strftime('%Y-%m-%d') if d.year == year else (d - timedelta(days=1)).strftime('%Y-%m-%d')
            except:
                return None
    date_str = str(date_val).split('T')[0]
    if re.match(r'^\d{4}-\d{2}-\d{2}$', date_str):
        return date_str
    return parse_date(int(date_str), year) if date_str.isdigit() else None

def extract_counts(record):
    traffic_data = record.get('traffic', {})
    if isinstance(traffic_data, dict) and 'counts' in traffic_data:
        return int(float(traffic_data.get('counts', 0)))
    return int(float(record.get('counts', 0)))

def verwerk_telpaal(paal):
    station_id = paal['id']
    station_name = paal['name'].replace('/', '_').replace('\\', '_').replace('?', '')
    start_jaar = 2017
    if paal.get('firstData') and str(paal['firstData']).startswith('20'):
        start_jaar = max(2017, int(paal['firstData'][:4]))
    huidig_jaar = datetime.now().year
    dag_data = {}
    global_in_name, global_out_name = '', ''
    print(f"Start ophalen voor: {station_name} ({start_jaar} t/m {huidig_jaar})...")
    for year in range(start_jaar, huidig_jaar + 1):
        totaal_data, dir_matches = haal_data_op_per_jaar(station_id, year)
        if totaal_data:
            for record in totaal_data:
                raw_date = record.get('timestamp', record.get('date', record.get('timePeriod', '')))
                date_val = parse_date(raw_date, year)
                if not date_val: continue
                if date_val not in dag_data:
                    dag_data[date_val] = {'in_counts': '', 'out_counts': '', 'in_name': '', 'out_name': '', 'totaal': 0}
                dag_data[date_val]['totaal'] = extract_counts(record)
        for direction, data_array_str, direction_name in dir_matches:
            if direction == 'in': global_in_name = direction_name
            if direction == 'out': global_out_name = direction_name
            try:
                records = json.loads(data_array_str)
                for record in records:
                    raw_date = record.get('timestamp', record.get('date', record.get('timePeriod', '')))
                    date_val = parse_date(raw_date, year)
                    if not date_val: continue
                    if date_val not in dag_data:
                        dag_data[date_val] = {'in_counts': '', 'out_counts': '', 'in_name': '', 'out_name': '', 'totaal': 0}
                    if direction == 'in':
                        dag_data[date_val]['in_counts'] = extract_counts(record)
                        dag_data[date_val]['in_name'] = direction_name
                    else:
                        dag_data[date_val]['out_counts'] = extract_counts(record)
                        dag_data[date_val]['out_name'] = direction_name
            except json.JSONDecodeError:
                continue
    if not dag_data:
        print("  -> Geen data gevonden, er wordt geen CSV gemaakt.")
        return
    bestandsnaam = f"data-telpalen/{station_name}_{station_id}.csv"
    os.makedirs(os.path.dirname(bestandsnaam), exist_ok=True)
    with open(bestandsnaam, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['date_registration', 'directionNameIN', 'directionNameOUT', 'directionINCounts', 'directionOUTCounts', 'totalCounts'])
        for date_val in sorted(dag_data.keys()):
            row = dag_data[date_val]
            if row['in_counts'] != '' and row['out_counts'] != '':
                row['totaal'] = row['in_counts'] + row['out_counts']
            in_name = row['in_name'] if row['in_name'] else global_in_name
            out_name = row['out_name'] if row['out_name'] else global_out_name
            writer.writerow([date_val, in_name, out_name, row['in_counts'], row['out_counts'], row['totaal']])
    print(f"  -> Klaar: opgeslagen als '{bestandsnaam}' ({len(dag_data)} dagen)")

def main():
    telpalen = []
    try:
        with open(INPUT_CSV, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f, delimiter=';')
            for row in reader:
                if row.get('id'): telpalen.append(row)
    except FileNotFoundError:
        raise FileNotFoundError(f"Kan bestand '{INPUT_CSV}' niet vinden. Draai eerst het extractie script.")

    for i, paal in enumerate(telpalen, 1):
        print(f"\n--- Telpaal {i} van {len(telpalen)} ---")
        verwerk_telpaal(paal)

try:
    log_start("telpalen.py")
    main()
    log_success("telpalen.py", "Alle telpalen verwerkt")

except Exception as e:
    log_error("telpalen.py", e)
    print(f"Fout: {e}")
    raise

