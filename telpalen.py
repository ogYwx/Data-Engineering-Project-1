import csv
import requests
import re
import json
from datetime import datetime, timedelta

INPUT_CSV = 'data-ophalen-telpalen/lijst_telpalen.csv'


def haal_data_op_per_jaar(station_id, year):
    """Haalt de HTML op en zoekt met Regex naar de JSON data voor een specifiek jaar."""
    url = f"https://fietsflow.eco-counter.com/site/{station_id}?granularity=P1D&year={year}"
    
    try:
        response = requests.get(url, timeout=10)
        if response.status_code != 200:
            return None
        
        html_text = response.text.replace('\\"', '"')
        
        pattern = r'"data":(\[.*?\]),"direction":"(in|out)","directionName":"([^"]+)"'
        matches = re.findall(pattern, html_text)
        
        return matches
    except Exception as e:
        print(f"Fout bij ophalen ID {station_id} (jaar {year}): {e}")
        return None


def parse_date(date_val, year):
    """Converteert de date waarde naar een YYYY-MM-DD string."""
    # Als het een getal is
    if isinstance(date_val, (int, float)):
        if date_val > 1e12:
            # Unix timestamp in milliseconden
            return datetime.utcfromtimestamp(date_val / 1000).strftime('%Y-%m-%d')
        elif date_val > 1e9:
            # Unix timestamp in seconden
            return datetime.utcfromtimestamp(date_val).strftime('%Y-%m-%d')
        else:
            # Dag-index (0-based of 1-based) binnen het jaar
            day_index = int(date_val)
            # Probeer 0-based eerst (meest voorkomend)
            try:
                d = datetime(year, 1, 1) + timedelta(days=day_index)
                # Controleer of het resultaat nog in hetzelfde jaar valt
                if d.year == year:
                    return d.strftime('%Y-%m-%d')
                # Anders 1-based
                d = datetime(year, 1, 1) + timedelta(days=day_index - 1)
                return d.strftime('%Y-%m-%d')
            except:
                return None
    
    # Als het een string is
    date_str = str(date_val)
    if 'T' in date_str:
        date_str = date_str.split('T')[0]
    
    # Controleer of het een geldig datumformaat is (YYYY-MM-DD)
    if re.match(r'^\d{4}-\d{2}-\d{2}$', date_str):
        return date_str
    
    # Als het gewoon een getal als string is
    if date_str.isdigit():
        return parse_date(int(date_str), year)
    
    return None


def verwerk_telpaal(paal):
    """Verwerkt 1 telpaal: downloadt alle jaren en schrijft de CSV."""
    station_id = paal['id']
    station_name = paal['name'].replace('/', '_').replace('\\', '_').replace('?', '') 
    
    start_jaar = 2017
    if paal.get('firstData'):
        try:
            first_data_jaar = int(paal['firstData'][:4])
            if first_data_jaar > start_jaar:
                start_jaar = first_data_jaar
        except:
            pass
            
    huidig_jaar = datetime.now().year
    dag_data = {}
    # Bewaar richting-namen globaal zodat we ze kunnen hergebruiken als fallback
    global_in_name = ''
    global_out_name = ''

    print(f"Start ophalen voor: {station_name} ({start_jaar} t/m {huidig_jaar})...")

    for year in range(start_jaar, huidig_jaar + 1):
        matches = haal_data_op_per_jaar(station_id, year)
        if not matches:
            continue
            
        for data_array_str, direction, direction_name in matches:
            # Sla richting-naam op als globale fallback
            if direction == 'in' and direction_name:
                global_in_name = direction_name
            elif direction == 'out' and direction_name:
                global_out_name = direction_name
            
            try:
                records = json.loads(data_array_str)
                for record in records:
                    raw_date = record.get('date', record.get('timePeriod', ''))
                    date_val = parse_date(raw_date, year)
                    
                    if not date_val:
                        continue
                    
                    if date_val not in dag_data:
                        dag_data[date_val] = {'in_counts': 0, 'out_counts': 0, 'in_name': '', 'out_name': ''}
                    
                    counts = float(record.get('counts', 0))
                    if direction == 'in':
                        dag_data[date_val]['in_counts'] = int(counts)
                        dag_data[date_val]['in_name'] = direction_name
                    else:
                        dag_data[date_val]['out_counts'] = int(counts)
                        dag_data[date_val]['out_name'] = direction_name
            except json.JSONDecodeError:
                continue

    if not dag_data:
        print(f"  -> Geen data gevonden, er wordt geen CSV gemaakt.")
        return

    # Schrijf alles weg naar een CSV
    bestandsnaam = f"telpalen/{station_name}_{station_id}.csv"
    with open(bestandsnaam, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['date_registration', 'directionNameIN', 'directionNameOUT', 'directionINCounts', 'directionOUTCounts', 'totalCounts'])
        
        for date_val in sorted(dag_data.keys()):
            row = dag_data[date_val]
            totaal = row['in_counts'] + row['out_counts']
            # Gebruik globale richting-namen als fallback
            in_name = row['in_name'] if row['in_name'] else global_in_name
            out_name = row['out_name'] if row['out_name'] else global_out_name
            writer.writerow([
                date_val, 
                in_name, 
                out_name, 
                row['in_counts'], 
                row['out_counts'], 
                totaal
            ])
            
    print(f"  -> Klaar: opgeslagen als '{bestandsnaam}' ({len(dag_data)} dagen)")

def main():
    telpalen = []
    try:
        with open(INPUT_CSV, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f, delimiter=';')
            for row in reader:
                if row.get('id'):
                    telpalen.append(row)
    except FileNotFoundError:
        print(f"Fout: Kan bestand '{INPUT_CSV}' niet vinden.")
        return

    print(f"Gestart. {len(telpalen)} telpalen gevonden. Data wordt één voor één opgehaald...")

    for i, paal in enumerate(telpalen, 1):
        print(f"\n--- Telpaal {i} van {len(telpalen)} ---")
        verwerk_telpaal(paal)

    print("\nAlle telpalen zijn verwerkt!")

if __name__ == '__main__':
    main()