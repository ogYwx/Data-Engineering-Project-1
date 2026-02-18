import pandas as pd
import requests
import json
import time

# 1. Configuratie
INPUT_FILE = 'data/DEPI_HOGENT_mobiliteitsbevraging_2024.csv'
JSON_FILE = 'data/DEPI_meta_dict_HOGENT_mobiliteitsbevraging_2024.json'
OUTPUT_FILE = 'data/DWH_HOGENT_mobiliteit.csv'

GEWENSTE_KOLOMMEN = [
    'RecordedDate', 'ResponseId', 'LocationLongitude', 'LocationLatitude', 
    'werkplek', 'pendeltijd', 'pendelafstand', 'vervoermiddel',
    'fiets_', 'freq_bromfiets', 'auto__', 'auto_traject', 'OV__',
    'Finished', 'functie', 'werk__', 'thuiswerk'
]

NIEUWE_KOLOMNAMEN = {
    'RecordedDate': 'RecordDate',
    'ResponseId': 'ResponseId',
    'LocationLongitude': 'Longitude',
    'LocationLatitude': 'Latitude',
    'werkplek': 'werkplek', 
    'pendeltijd': 'Pendeltijd',
    'pendelafstand': 'Pendelafstand',
    'vervoermiddel': 'Vervoermiddel',
    'fiets_': 'fiets_',
    'freq_bromfiets': 'freq_bromfiets',
    'auto__': 'auto__',
    'auto_traject': 'auto_traject',
    'OV__': 'OV__',
    'Finished': 'Finished',
    'functie': 'functie',
    'werk__': 'werk__',
    'thuiswerk': 'thuiswerk',
    'Postcode': 'Postcode',
    'Gemeente': 'Gemeente',
    'Provincie': 'Provincie'
}

# functie om coördinaten te corrigeren (omdat er soms komma's in staan of ze verkeerd geschaald zijn)
def correct_lat(val):
    if pd.isna(val) or val == '': return None
    try:
        val = float(str(val).replace(',', '.'))
        while val > 90:
            val /= 10.0
        return val
    except:
        return None

def correct_lon(val):
    if pd.isna(val) or val == '': return None
    try:
        val = float(str(val).replace(',', '.'))
        while val > 10:
            val /= 10.0
        return val
    except:
        return None
    
# functie om locatiegegevens op te halen via de API (postcode, gemeente, provincie)
def get_location_data(lat, lon):
    if pd.isna(lat) or pd.isna(lon):
        return (None, None, None)
    
    try:
        url = f"https://geo.api.vlaanderen.be/geolocation/v4/Location?latlon={lat},{lon}"
        response = requests.get(url, timeout=3)
        
        if response.status_code == 200:
            data = response.json()
            if 'LocationResult' in data and len(data['LocationResult']) > 0:
                resultaat = data['LocationResult'][0]
                return (resultaat.get('Zipcode'), resultaat.get('Municipality'), resultaat.get('Province'))
                
    except:
        pass # Geen print bij fouten
        
    return (None, None, None)


print("Script gestart...")

# Data Inlezen
df = pd.read_csv(INPUT_FILE, sep=';', encoding='latin1', decimal=',')

# data inlezen
try:
    with open(JSON_FILE, 'r', encoding='utf-8') as f:
        meta = json.load(f)
except FileNotFoundError:
    meta = {}

# Kolommen filteren
kolommen_in_df = [c for c in GEWENSTE_KOLOMMEN if c in df.columns]
df = df[kolommen_in_df]

# Coördinaten corrigeren
if 'LocationLatitude' in df.columns:
    df['LocationLatitude'] = df['LocationLatitude'].apply(correct_lat)
if 'LocationLongitude' in df.columns:
    df['LocationLongitude'] = df['LocationLongitude'].apply(correct_lon)

# Codes vertalen
if 'variable_to_label' in meta and 'value_labels' in meta:
    for col in df.columns:
        if col in meta['variable_to_label']:
            label_id = meta['variable_to_label'][col]
            if label_id in meta['value_labels']:
                mapping = meta['value_labels'][label_id]
                mapping_float = {float(k): v for k, v in mapping.items() if str(k).replace('.','',1).isdigit()}
                df[col] = df[col].map(mapping_float).fillna(df[col])

# API Verrijking
if 'LocationLatitude' in df.columns and 'LocationLongitude' in df.columns:
    resultaten = []
    
    for lat, lon in zip(df['LocationLatitude'], df['LocationLongitude']):
        res = get_location_data(lat, lon)
        resultaten.append(res)
            
    df[['Postcode', 'Gemeente', 'Provincie']] = pd.DataFrame(resultaten, index=df.index)

# Opslaan
df.rename(columns=NIEUWE_KOLOMNAMEN, inplace=True)
df.to_csv(OUTPUT_FILE, sep=';', index=False)

print(f"Verwerking voltooid. Opgeslagen als {OUTPUT_FILE}")