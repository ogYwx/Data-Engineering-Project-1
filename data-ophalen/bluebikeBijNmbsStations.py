import pandas as pd
import os
from datetime import datetime
from math import radians, sin, cos, sqrt, atan2
import glob

# Afstandsberekening tussen twee punten op aarde (Haversine formule)
def haversine(lat1, lon1, lat2, lon2):
    R = 6371000  # Straal aarde in meters
    lat1_rad, lat2_rad = radians(lat1), radians(lat2)
    delta_lat = radians(lat2 - lat1)
    delta_lon = radians(lon2 - lon1)
    
    a = sin(delta_lat/2)**2 + cos(lat1_rad) * cos(lat2_rad) * sin(delta_lon/2)**2
    return R * 2 * atan2(sqrt(a), sqrt(1-a))

# Map aanmaken voor resultaten
data_folder = "data"
os.makedirs(data_folder, exist_ok=True)
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

# 1. BLUE-BIKE DATA INLEZEN
print("Stap 1: Blue-bike data inlezen")
bluebike_files = glob.glob(os.path.join(data_folder, "bluebike_locations_*.csv"))
if not bluebike_files:
    print("Geen Blue-bike bestanden gevonden")
    exit()

bluebike_df = pd.read_csv(max(bluebike_files, key=os.path.getctime))
print(f"{len(bluebike_df)} Blue-bike locaties gevonden")

# 2. NMBS STATIONS DATA INLEZEN
print("\nStap 2: NMBS data inlezen")
nmbs_files = glob.glob(os.path.join(data_folder, "nmbs_stations_*.csv"))
if not nmbs_files:
    print("Geen NMBS bestanden gevonden")
    exit()

nmbs_df = pd.read_csv(max(nmbs_files, key=os.path.getctime))
print(f"{len(nmbs_df)} NMBS stations gevonden")

# 3. AFSTANDEN BEREKENEN (binnen 500 meter)
print("\nStap 3: Afstanden berekenen")
resultaten = []
totaal = len(bluebike_df) * len(nmbs_df)
count = 0

for _, bluebike in bluebike_df.iterrows():
    for _, station in nmbs_df.iterrows():
        afstand = haversine(bluebike['latitude'], bluebike['longitude'],
                           station['latitude'], station['longitude'])
        
        if afstand <= 500:
            resultaten.append({
                # Blue-bike gegevens (volledig)
                'bluebike_id': bluebike['id'],
                'bluebike_naam': bluebike['name'],
                'bluebike_lat': bluebike['latitude'],
                'bluebike_lon': bluebike['longitude'],
                'e_bikes_available': bluebike['e_bikes_available'],
                'blue_bikes_available': bluebike['blue_bikes_available'],
                'total_blue_bikes_available': bluebike['total_bikes_available'],
                # NMBS gegevens
                'station_id': station['id'],
                'station_naam': station['name'],
            })
        
        count += 1
        if count % 1000 == 0:
            print(f"{count}/{totaal} combinaties verwerkt")

# 4. RESULTATEN OPSLAAN
print("\nStap 4: Resultaten opslaan")
if resultaten:
    result_df = pd.DataFrame(resultaten)
    result_df = result_df.sort_values(['bluebike_naam', 'afstand_meter'])
    
    csv_path = os.path.join(data_folder, f"bluebike_nmbs 500m_{timestamp}.csv")
    result_df.to_csv(csv_path, index=False, encoding="utf-8-sig")
    
    print(f"{len(resultaten)} koppelingen gevonden")
    print(f"Opgeslagen in: {csv_path}")
    
    # Toon voorbeeld van de data
    print("\nEerste 3 rijen als voorbeeld:")
    print(result_df[['bluebike_naam', 'station_naam', 'afstand_meter']].head(3))
    
    # Welke Blue-bike locaties hebben GEEN station?
    bluebike_met = set(result_df['bluebike_id'].unique())
    bluebike_zonder = set(bluebike_df['id'].unique()) - bluebike_met
    
    if bluebike_zonder:
        print(f"\n{len(bluebike_zonder)} Blue-bike locaties zonder station binnen 500m")
else:
    print("Geen Blue-bike locaties binnen 500m van een station")

print("\nKlaar!")