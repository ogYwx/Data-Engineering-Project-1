import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
from datetime import datetime
from math import radians, sin, cos, sqrt, atan2
import glob
from log import log_start, log_success, log_error

def haversine(lat1, lon1, lat2, lon2):
    R = 6371000
    lat1_rad, lat2_rad = radians(lat1), radians(lat2)
    delta_lat = radians(lat2 - lat1)
    delta_lon = radians(lon2 - lon1)
    a = sin(delta_lat/2)**2 + cos(lat1_rad) * cos(lat2_rad) * sin(delta_lon/2)**2
    return R * 2 * atan2(sqrt(a), sqrt(1-a))

data_folder = "/home/vicuser/School/data-engineering-project-i-2025-2026-dep-g20/data/bluebike_data"
os.makedirs(data_folder, exist_ok=True)
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

try:
    log_start("bluebikeBijNmbsStations.py")

    print("Stap 1: Blue-bike data inlezen")
    bluebike_files = glob.glob(os.path.join(data_folder, "bluebike_locations_*.csv"))
    if not bluebike_files:
        raise FileNotFoundError("Geen Blue-bike bestanden gevonden")
    bluebike_df = pd.read_csv(max(bluebike_files, key=os.path.getctime))
    print(f"{len(bluebike_df)} Blue-bike locaties gevonden")

    print("\nStap 2: NMBS data inlezen")
    nmbs_files = glob.glob(os.path.join("/home/vicuser/School/data-engineering-project-i-2025-2026-dep-g20/data", "nmbs_stations_*.csv"))
    if not nmbs_files:
        raise FileNotFoundError("Geen NMBS bestanden gevonden")
    nmbs_df = pd.read_csv(max(nmbs_files, key=os.path.getctime))
    print(f"{len(nmbs_df)} NMBS stations gevonden")

    print("\nStap 3: Afstanden berekenen")
    resultaten = []
    totaal = len(bluebike_df) * len(nmbs_df)
    count = 0

    for _, bluebike in bluebike_df.iterrows():
        for _, station in nmbs_df.iterrows():
            afstand = haversine(
                bluebike['latitude'], bluebike['longitude'],
                station['latitude'], station['longitude']
            )
            if afstand <= 500:
                resultaten.append({
                    'bluebike_id': bluebike['id'],
                    'bluebike_naam': bluebike['name'],
                    'bluebike_lat': bluebike['latitude'],
                    'bluebike_lon': bluebike['longitude'],
                    'e_bikes_available': bluebike['e_bikes_available'],
                    'blue_bikes_available': bluebike['blue_bikes_available'],
                    'total_blue_bikes_available': bluebike['total_bikes_available'],
                    'station_id': station['id'],
                    'station_naam': station['name'],
                    'afstand_meter': round(afstand, 2)
                })
            count += 1
            if count % 1000 == 0:
                print(f"{count}/{totaal} combinaties verwerkt")

    print("\nStap 4: Resultaten opslaan")
    if resultaten:
        result_df = pd.DataFrame(resultaten)
        result_df = result_df.sort_values(['bluebike_naam', 'afstand_meter'])
        csv_path = os.path.join(data_folder, f"bluebike_nmbs_500m_{timestamp}.csv")
        result_df.to_csv(csv_path, index=False, encoding="utf-8-sig")
        print(f"{len(resultaten)} koppelingen gevonden")
        print(f"Opgeslagen in: {csv_path}")
        log_success("bluebikeBijNmbsStations.py", f"{len(resultaten)} koppelingen opgeslagen in `{csv_path}`")
    else:
        print("Geen Blue-bike locaties binnen 500m van een station")
        log_success("bluebikeBijNmbsStations.py", "Geen koppelingen gevonden binnen 500m")

except Exception as e:
    log_error("bluebikeBijNmbsStations.py", e)
    print(f"Fout: {e}")
    raise

