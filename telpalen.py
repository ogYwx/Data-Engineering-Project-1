import csv
import requests
import re
import json
import os # <-- Toegevoegd voor mapbeheer
from datetime import datetime, timedelta

# csv met telpalen info 
INPUT_CSV = 'data/lijst_telpalen.csv'

# Functie om data op te halen per jaar
def haal_data_op_per_jaar(station_id, year):
    """Haalt Telgegevens (totaal) én Richting telgegevens (in/out) op."""
    url = f"https://fietsflow.eco-counter.com/site/{station_id}?granularity=P1D&year={year}"
    
    # request de pagina en zoek naar de relevante JSON-data als de statuscode 200 is, anders return None en een lege lijst
    try:
        response = requests.get(url, timeout=10)
        if response.status_code != 200:
            return None, [] 
        
        # verander de \ met "
        html_text = response.text.replace('\\"', '"')
        
        # 1. Telgegevens 
        # zoekt naar de json data in html_text en slaat deze op in totaal_data
        totaal_data = []
        chart_match = re.search(r'"chartData":\[\{"travelMode":"[^"]+","data":(\[.*?\])\}\]', html_text)
        if chart_match:
            totaal_data = json.loads(chart_match.group(1))
            
        # 2. Richting telgegevens 
        dir_matches = re.findall(r'"direction":"(in|out)","data":(\[.*?\]),"directionName":"([^"]+)"', html_text)
        # als er geen matches zijn
        if not dir_matches:
            # Fallback voor oude datastructuur
            old_matches = re.findall(r'"data":(\[.*?\]),"direction":"(in|out)","directionName":"([^"]+)"', html_text)
            # Herstructureer de matches zodat ze consistent zijn met de nieuwe structuur
            dir_matches = [(d, data, name) for data, d, name in old_matches]
            
        return totaal_data, dir_matches
    
    # Bij fouten loggen we de fout en returnen we None en een lege lijst
    except Exception as e:
        print(f"Fout bij ophalen ID {station_id} (jaar {year}): {e}")
        return None, [] 


def parse_date(date_val, year):
    """Converteert de datumwaarde robuust naar YYYY-MM-DD."""
    # Controleren of het een geldig formaat is 
    if isinstance(date_val, (int, float)):
        # controleren of het een timestamp is in milliseconden  
        if date_val > 1e12:
            # milliseconden omzetten naar seconden en dan naar datum en dan naar string in formaat YYYY-MM-DD
            return datetime.fromtimestamp(date_val / 1000).strftime('%Y-%m-%d')
        # controleren of het een timestamp is in seconden
        elif date_val > 1e9:
            return datetime.fromtimestamp(date_val).strftime('%Y-%m-%d')
        else:
            try:
                # Als het een dagnummer is, bereken de datum vanaf 1 januari van het opgegeven jaar
                d = datetime(year, 1, 1) + timedelta(days=int(date_val))
                # Als de berekende datum nog steeds in hetzelfde jaar ligt, return deze, anders return de laatste dag van het jaar
                return d.strftime('%Y-%m-%d') if d.year == year else (d - timedelta(days=1)).strftime('%Y-%m-%d')
            except:
                # bij ongeldig getal, return None
                return None

    # zet om naar string en controleer of het al in het formaat YYYY-MM-DD is
    date_str = str(date_val).split('T')[0]
    # Als het al in het juiste formaat is, return het direct 
    if re.match(r'^\d{4}-\d{2}-\d{2}$', date_str):
        return date_str
    
    # Als het een getal is dat mogelijk een dagnummer is, probeer het te parsen
    return parse_date(int(date_str), year) if date_str.isdigit() else None


def extract_counts(record):
    """Haalt de tellingen correct uit de JSON-structuur."""
    traffic_data = record.get('traffic', {})
    # Controleren of traffic data een dict is en of 'counts' erin zit, anders terugvallen op de oude structuur
    if isinstance(traffic_data, dict) and 'counts' in traffic_data:
        return int(float(traffic_data.get('counts', 0)))
    # Fallback: als 'traffic' geen dict is of 'counts' niet bevat, probeer direct uit record te halen
    return int(float(record.get('counts', 0)))


def verwerk_telpaal(paal):
    # Haal de station_id en station_name op, waarbij we ongewenste tekens in de naam vervangen
    station_id = paal['id']
    station_name = paal['name'].replace('/', '_').replace('\\', '_').replace('?', '') 
    
    # Bepaal het startjaar op basis van 'firstData' veld, maar minimaal 2017
    start_jaar = 2017
    if paal.get('firstData') and str(paal['firstData']).startswith('20'):
        start_jaar = max(2017, int(paal['firstData'][:4]))
            

    huidig_jaar = datetime.now().year
    dag_data = {}
    # Globale variabelen om de richtingnamen op te slaan 
    # zodat we ze kunnen gebruiken als er slechts 1 richting is of als er ontbrekende data is
    global_in_name, global_out_name = '', ''

    print(f"Start ophalen voor: {station_name} ({start_jaar} t/m {huidig_jaar})...")

    # loop door elk jaar en haal de data op 
    for year in range(start_jaar, huidig_jaar + 1):
        totaal_data, dir_matches = haal_data_op_per_jaar(station_id, year)
        
        # Verwerk eerst de algemene Telgegevens (Totaal)
        if totaal_data:
            for record in totaal_data:
                # Probeer de datum eruit te halen uit verschillende mogelijke velden
                raw_date = record.get('timestamp', record.get('date', record.get('timePeriod', '')))
                # datum naar correcte formaat omzetten
                date_val = parse_date(raw_date, year)
                # Als we geen geldige datum kunnen extraheren, slaan we deze record over
                if not date_val: continue
                
                # maak nieuw dagrecord aan als deze nog niet bestaat
                if date_val not in dag_data:
                    dag_data[date_val] = {'in_counts': '', 'out_counts': '', 'in_name': '', 'out_name': '', 'totaal': 0}
                # Sla het totaal aantal tellingen op in het dagrecord
                dag_data[date_val]['totaal'] = extract_counts(record)

        # Verwerk daarna de specifieke Richting telgegevens
        for direction, data_array_str, direction_name in dir_matches:
            if direction == 'in': global_in_name = direction_name
            if direction == 'out': global_out_name = direction_name
            
            try:
                # Zet de json string om naar een Python lijst van dicts
                records = json.loads(data_array_str)
                for record in records:
                    raw_date = record.get('timestamp', record.get('date', record.get('timePeriod', '')))
                    date_val = parse_date(raw_date, year)
                    # Skip ongelidge datums (None)
                    if not date_val: continue
                    
                    # Maak een nieuw dagrecord aan als deze nog niet bestaat
                    if date_val not in dag_data:
                        dag_data[date_val] = {'in_counts': '', 'out_counts': '', 'in_name': '', 'out_name': '', 'totaal': 0}
                    
                    # Sla de richting specifieke tellingen en namen op in het dagrecord
                    if direction == 'in':
                        dag_data[date_val]['in_counts'] = extract_counts(record)
                        dag_data[date_val]['in_name'] = direction_name
                    else:
                        dag_data[date_val]['out_counts'] = extract_counts(record)
                        dag_data[date_val]['out_name'] = direction_name
            # Bij fouten in het parsen van de JSON data, loggen we de fout 
            except json.JSONDecodeError:
                continue

    # Als er geen data is gevonden in de dag_data dict, print dit dan en sla geen CSV op
    if not dag_data:
        print("  -> Geen data gevonden, er wordt geen CSV gemaakt.")
        return

    # <-- AUTOMATISCHE MAP AANMAAK -->
    bestandsnaam = f"data-telpalen/{station_name}_{station_id}.csv"
    os.makedirs(os.path.dirname(bestandsnaam), exist_ok=True)

    # Schrijf alle verzamelde data naar een CSV-bestand
    with open(bestandsnaam, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        # Schrijf de header van het CSV-bestand
        writer.writerow(['date_registration', 'directionNameIN', 'directionNameOUT', 'directionINCounts', 'directionOUTCounts', 'totalCounts'])
        
        # Loop door de dag_data en schrijf elke rij naar het CSV-bestand
        for date_val in sorted(dag_data.keys()):
            row = dag_data[date_val]
            
            # Als we zowel IN als OUT hebben, bereken we het totaal opnieuw voor de zekerheid.
            # Bij palen met slechts 1 richting (of ontbrekende data) behouden we het 'Telgegevens' totaal.
            if row['in_counts'] != '' and row['out_counts'] != '':
                row['totaal'] = row['in_counts'] + row['out_counts']
                
            # Gebruik de globale richtingnamen als er slechts 1 richting 
            in_name = row['in_name'] if row['in_name'] else global_in_name
            out_name = row['out_name'] if row['out_name'] else global_out_name
            
            # Schrijf de rij naar het CSV-bestand
            writer.writerow([
                date_val, 
                in_name, 
                out_name, 
                row['in_counts'], 
                row['out_counts'], 
                row['totaal']
            ])
            
    print(f"  -> Klaar: opgeslagen als '{bestandsnaam}' ({len(dag_data)} dagen)")

def main():
    # Lijst voor alle telpalen
    telpalen = []
    try:
        # Lees de telpalen uit het CSV-bestand
        with open(INPUT_CSV, 'r', encoding='utf-8') as f:
            # Gebruik een DictReader om de CSV te lezen
            reader = csv.DictReader(f, delimiter=';')
            # Voeg elke rij toe aan de telpalen lijst als er een 'id' veld is
            for row in reader:
                if row.get('id'): telpalen.append(row)
    # Als de csv niet bestaat printen we een foutmelding en stoppen we
    except FileNotFoundError:
        print(f"Fout: Kan bestand '{INPUT_CSV}' niet vinden. Draai eerst het extractie script.")
        return

    # Loop door elke telpaal en verwerk deze
    for i, paal in enumerate(telpalen, 1):
        print(f"\n--- Telpaal {i} van {len(telpalen)} ---")
        verwerk_telpaal(paal)


if __name__ == '__main__':
    main()