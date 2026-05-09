import sys
import os
sys.path.append('/home/vicuser/School/data-engineering-project-i-2025-2026-dep-g20')

import pandas as pd
import requests
import time
from log import log_start, log_success, log_error

BASE = '/home/vicuser/School/data-engineering-project-i-2025-2026-dep-g20'

# 1. Bestanden inladen die nodig zijn voor de verwerking van de telpalen data
df_telpalen = pd.read_csv(f'{BASE}/data/lijst_telpalen.csv', sep=';')
df_zip = pd.read_excel(f'{BASE}/data/zipcodes_num_nl_2025.xls')

# Postcodes opschonen
df_zip['Postcode'] = pd.to_numeric(df_zip['Postcode'], errors='coerce').fillna(0).astype(int).astype(str)

def get_geopunt_data(lat, lon):
    url = f"https://geo.api.vlaanderen.be/geolocation/v4/Location?latlon={lat},{lon}"
    try:
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            data = response.json()
            if 'LocationResult' in data and len(data['LocationResult']) > 0:
                best_match = data['LocationResult'][0]
                return str(best_match.get('Zipcode')), best_match.get('Municipality')
    except Exception as e:
        pass
    return None, None   

def verrijk_locatie(row, df_zip):
    naam = str(row['name'])
    lat, lon = row['latitude'], row['longitude']
    
    postcode, plaats = None, None

    api_postcode, api_plaats = get_geopunt_data(lat, lon)
    time.sleep(0.1) 

    if api_postcode:
        postcode = api_postcode
        plaats = api_plaats
    else:
        for _, z_row in df_zip.iterrows():
            if pd.notna(z_row['Plaatsnaam']) and z_row['Plaatsnaam'] in naam:
                postcode = z_row['Postcode']
                plaats = z_row['Plaatsnaam']
                break

    if postcode:
        match = df_zip[df_zip['Postcode'] == postcode]
        if not match.empty:
            m = match.iloc[0]
            return pd.Series([postcode, plaats, m['Hoofdgemeente'], m['Provincie']])

    return pd.Series([None, None, None, None])

try:
    log_start("loc_telpalen.py")

    print("Start automatische verwerking...")

    nieuwe_kolommen = ['postalcode', 'municipality', 'main_municipality', 'province']
    df_telpalen[nieuwe_kolommen] = df_telpalen.apply(lambda row: verrijk_locatie(row, df_zip), axis=1)

    df_telpalen.rename(columns={
        'id': 'counting_point_id',
        'customId': 'custom_id',
        'name': 'counting_point_name',
        'firstData': 'first_data'
    }, inplace=True)

    gewenste_volgorde = [
        'counting_point_id', 'custom_id', 'counting_point_name', 'latitude', 
        'longitude', 'first_data', 'granularity', 'directional', 'domain_id', 
        'domain_name', 'description', 'postalcode', 'municipality', 
        'main_municipality', 'province'
    ]

    df_telpalen = df_telpalen[gewenste_volgorde]
    df_telpalen.to_csv(f'{BASE}/data/telpalen_loc.csv', index=False, sep=',')

    log_success("loc_telpalen.py", f"telpalen_loc.csv opgeslagen met {len(df_telpalen)} rijen")

except Exception as e:
    log_error("loc_telpalen.py", e)
    print(f"Fout: {e}")
    raise
