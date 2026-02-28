import requests
import pandas as pd
import os
from datetime import datetime

data_folder = "data"
os.makedirs(data_folder, exist_ok=True)

timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
csv_path = os.path.join(data_folder, f"nmbs_stations_{timestamp}.csv")

api_url = "https://irail.be/stations/NMBS"
headers = {'User-Agent': 'Mozilla/5.0'}

try:
    print("Bezig met ophalen NMBS stations...")
    response = requests.get(api_url, headers=headers, timeout=10)
    response.raise_for_status()
    
    data = response.json()
    stations = data.get("@graph", [])  # Stations zitten in @graph
    
    if not stations:
        print("Geen stations gevonden")
    else:
        print(f"{len(stations)} stations gevonden")
        
        # DataFrame maken van alle stations
        df = pd.DataFrame(stations)
        
        # ID opschonen: van URL naar alleen cijfers
        if '@id' in df.columns:
            df['id'] = df['@id'].str.split('/').str[-1]
        
        # Alleen de nodige kolommen houden
        kolommen = ['id', 'name', 'latitude', 'longitude', 'country']
        df = df[[k for k in kolommen if k in df.columns]]
        
        # Opslaan als CSV
        df.to_csv(csv_path, index=False, encoding="utf-8-sig")
        print(f"Opgeslagen in: {csv_path}")
        print(f"Totaal: {len(df)} stations")
        
except Exception as e:
    print(f"Fout: {e}")