import sys
import os
import requests
import pandas as pd
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from datetime import datetime
from log import log_start, log_success, log_error, log_info


data_folder = "/home/vicuser/School/data-engineering-project-i-2025-2026-dep-g20/data/bluebike_data"
os.makedirs(data_folder, exist_ok=True)

timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
csv_path = os.path.join(data_folder, f"bluebike_locations_{timestamp}.csv") 

api_url = "https://api.blue-bike.be/v4/location/website"

try:

    log_start("bluebike.py")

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
                             'longitude', 'radius', 'zone', 'total_bikes_available', 'e_bikes_available', 'blue_bikes_available', 'max_capacity', 'bikes_defect']]
    
    df.to_csv(csv_path, index=False, encoding="utf-8-sig")
    print(f"Opgeslagen in: {csv_path}")
    
    log_success("bluebike.py", f"{len(df)} locaties opgeslagen in `{csv_path}`")



except Exception as e:
    log_error("bluebike.py", e)
    print(f"Fout: {e}")
    raise
 
