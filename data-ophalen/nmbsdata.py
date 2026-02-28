import pandas as pd
import os
import re
import requests

# 🔹 Setup data mappen
data_folder = "data"
input_csv = os.path.join(data_folder, "bluebike_locations.csv")  # jouw bestaande CSV
output_csv = os.path.join(data_folder, "bluebike_stations.csv")

# 🔹 STAP 1: Laad bestaande Blue-bike locaties
print("📂 Laden van bestaande Blue-bike locaties...")
try:
    df_bluebike = pd.read_csv(input_csv, encoding='utf-8-sig')
    print(f"✅ {len(df_bluebike)} Blue-bike locaties geladen uit {input_csv}")
    print("\nEerste 5 rijen:")
    print(df_bluebike.head())
except FileNotFoundError:
    print(f"❌ Bestand {input_csv} niet gevonden!")
    exit()

# 🔹 STAP 2: Haal NMBS stations op via iRail API
print("\n📡 Ophalen NMBS stations via iRail API...")
api_url = "https://api.irail.be/v1/stations/?format=json"

try:
    response = requests.get(api_url, timeout=10)
    response.raise_for_status()
    stations_data = response.json()
    
    # Maak een lijst van station namen
    stations = []
    for station in stations_data.get("station", []):
        stations.append({
            "naam": station.get("name", ""),
            "id": station.get("id", ""),
            "latitude": station.get("locationX", ""),
            "longitude": station.get("locationY", "")
        })
    
    df_stations = pd.DataFrame(stations)
    print(f"✅ {len(df_stations)} NMBS stations gevonden")
    
except Exception as e:
    print(f"❌ Fout bij ophalen stations: {e}")
    exit()

# 🔹 STAP 3: Filter Blue-bike locaties die bij stations horen
print("\n🔍 Filteren op stationslocaties...")

def is_station_location(bluebike_naam, station_namen):
    """Check of een Blue-bike locatie bij een station hoort"""
    if pd.isna(bluebike_naam):
        return False
    
    naam_lower = str(bluebike_naam).lower()
    
    # Check 1: Bevat het woord "station"?
    if "station" in naam_lower:
        return True
    
    # Check 2: Komt de naam overeen met een station?
    for station in station_namen:
        station_lower = station.lower()
        # Check of stationnaam voorkomt in blue-bike naam
        if station_lower in naam_lower:
            return True
        # Check of blue-bike naam (zonder "station") voorkomt in stationnaam
        plaats = re.sub(r'station|blue[-\s]?bike|fiets', '', naam_lower).strip()
        if plaats and plaats in station_lower:
            return True
    
    return False

# Lijst van station namen voor snelle filtering
station_namen = df_stations['naam'].tolist()

# Voeg een kolom toe die aangeeft of het een station is
df_bluebike['is_station'] = df_bluebike['Naam'].apply(
    lambda x: is_station_location(x, station_namen)
)

# Filter alleen de stationslocaties
df_station_bluebike = df_bluebike[df_bluebike['is_station']].copy()

# Voeg stationsinformatie toe (optioneel)
def find_matching_station(bluebike_naam, df_stations):
    """Zoek het bijpassende station voor een blue-bike locatie"""
    if pd.isna(bluebike_naam):
        return None
    
    naam_lower = str(bluebike_naam).lower()
    
    for _, station in df_stations.iterrows():
        station_naam = station['naam'].lower()
        if station_naam in naam_lower or naam_lower in station_naam:
            return station['naam']
    
    return None

# Voeg gekoppelde stationnaam toe
df_station_bluebike['gekoppeld_station'] = df_station_bluebike['Naam'].apply(
    lambda x: find_matching_station(x, df_stations)
)

# 🔹 STAP 4: Opslaan resultaten
df_station_bluebike = df_station_bluebike.drop(columns=['is_station'])  # verwijder hulpkolom
df_station_bluebike.to_csv(output_csv, index=False, encoding='utf-8-sig')

print(f"\n✅ {len(df_station_bluebike)} Blue-bike stationslocaties opgeslagen in {output_csv}")
print("\n📊 Gevonden Blue-bike stations:")
print(df_station_bluebike[['Naam', 'Adres', 'beschikbare fietsen', 'gekoppeld_station']].to_string())

# 🔹 Optioneel: Toon welke locaties zijn uitgesloten
niet_stations = df_bluebike[~df_bluebike['is_station']]
print(f"\n📊 {len(niet_stations)} Blue-bike locaties zijn geen station (uitgesloten):")
for idx, row in niet_stations.iterrows():
    print(f"  - {row['Naam']}")