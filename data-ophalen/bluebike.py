import requests
import pandas as pd
import os
from datetime import datetime

data_folder = "data"
os.makedirs(data_folder, exist_ok=True)

timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
csv_path = os.path.join(data_folder, f"bluebike_locations_{timestamp}.csv")

api_url = "https://blue-bike.be/wp-json/v1/location"

try:
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
    
    print("Ophalen data van Blue-bike API...")
    response = requests.get(api_url, headers=headers, timeout=10)
    response.raise_for_status()
    
    data = response.json()
    print(f"API call gelukt! Status code: {response.status_code}")
    
    data = response.json()
    if not isinstance(data, list):
        raise ValueError("Onverwachte data structuur")
    
    print(f"{len(data)} locaties gevonden")
    
    df = pd.DataFrame(data)[['id', 'type', 'name', 'state', 'latitude', 
                             'longitude', 'radius', 'zone', 'bikes_available', 'slug']]
    
    df.to_csv(csv_path, index=False, encoding="utf-8-sig")
    print(f"Opgeslagen in: {csv_path}")
    
except Exception as e:
    print(f"Fout: {e}")