import pandas as pd
import requests
import json
import time

# Bestanden
input_file = 'data/DEPI_HOGENT_mobiliteitsbevraging_2024.csv'
json_file = 'data/DEPI_meta_dict_HOGENT_mobiliteitsbevraging_2024.json'
output_file = 'data/DWH_HOGENT_mobiliteit.csv'

# Definitie van de te behouden kolommen en vertaalwoordenboek voor provincies uit de input data
kolommen = ['RecordedDate', 'ResponseId', 'LocationLongitude', 'LocationLatitude', 'werkplek', 'pendeltijd', 'pendelafstand', 'vervoermiddel', 'fiets_', 'freq_bromfiets', 'auto__', 'auto_traject', 'OV__', 'Finished', 'functie', 'werk__', 'thuiswerk']

# Vertaalwoordenboek
PROVINCIES_NL = {
    "East Flanders": "Oost-Vlaanderen",
    "West Flanders": "West-Vlaanderen",
    "Flemish Brabant": "Vlaams-Brabant",
    "Walloon Brabant": "Waals-Brabant",
    "Antwerp": "Antwerpen",
    "Brussels-Capital Region": "Brussel",
    "Brussels": "Brussel",
    "Hainaut": "Henegouwen",
    "Liège": "Luik",
    "Liege": "Luik",
    "Namur": "Namen",
    "Luxembourg": "Luxemburg",
    "Limburg": "Limburg"
}

# Functies voor het opschonen van coördinaten en het ophalen van locatiegegevens via de API
def fix_lat(val):
    try:
        v = float(str(val).replace(',', '.'))
        while v > 90: v = v / 10
        return v
    except: return None

def fix_lon(val):
    try:
        v = float(str(val).replace(',', '.'))
        while v > 10: v = v / 10
        return v
    except: return None

def get_locatie(lat, lon):
    # Als er geen coördinaten zijn, kunnen we niets ophalen
    if pd.isna(lat) or pd.isna(lon): 
        return None, None, None
    try:
        url = f"https://nominatim.openstreetmap.org/reverse?format=json&lat={lat}&lon={lon}"
        headers = {'User-Agent': 'HogentStudentProject/1.0'} # Verplicht door API anders kan op blok
        r = requests.get(url, headers=headers, timeout=5) 
        adres = r.json().get('address', {})
        
        pc = adres.get('postcode')
        gem = adres.get('city') or adres.get('town') or adres.get('village')
        prov_eng = adres.get('state')
        
        # Vertaal naar NL, of behoud origineel als hij niet in de lijst staat
        prov_nl = PROVINCIES_NL.get(prov_eng, prov_eng) if prov_eng else None
        
        return pc, gem, prov_nl
    except:
        return None, None, None

print("Script Gestart")


df = pd.read_csv(input_file, sep=';', encoding='latin1', decimal=',')


try:
    with open(json_file, 'r', encoding='utf-8') as f:
        # Naar python dict 
        meta = json.load(f)
except:
    meta = {}


df = df[[c for c in kolommen if c in df.columns]]
df['LocationLatitude'] = df['LocationLatitude'].apply(fix_lat)
df['LocationLongitude'] = df['LocationLongitude'].apply(fix_lon)
 

# Codes vertalen naar labels waar mogelijk bv: 1 = fiets, 2 = bromfiets...
for col in df.columns:
    if col in meta.get('variable_to_label', {}):
        lab = meta['variable_to_label'][col]
        if lab in meta.get('value_labels', {}):
            mapping = {float(k): v for k, v in meta['value_labels'][lab].items() if str(k).replace('.','',1).isdigit()}
            df[col] = df[col].map(mapping).fillna(df[col])


# API Verrijking met Status Updates
locatie_cache = {}
postcodes, gemeentes, provincies = [], [], []
totaal = len(df)

print(f"Start verwerking van {totaal} rijen...")

# Itereren over elke rij en locatiegegevens ophalen
for i, (index, row) in enumerate(df.iterrows(), 1):
    lat, lon = row.get('LocationLatitude'), row.get('LocationLongitude')
    coord = (lat, lon)
    
    status = ""
    if pd.isna(lat) or pd.isna(lon):
        res = (None, None, None)
        status = "Overgeslagen (geen coördinaten)"
    elif coord in locatie_cache:
        res = locatie_cache[coord]
        status = "Uit cache gehaald"
    else:
        res = get_locatie(lat, lon)
        locatie_cache[coord] = res
        status = "Opgehaald via API"
        time.sleep(1.1) 
    
    # 
    postcodes.append(res[0])
    gemeentes.append(res[1])
    provincies.append(res[2])
    
    # Toon voortgang
    print(f"Rij {i}/{totaal}: {status}")

df['Postcode'] = postcodes
df['Gemeente'] = gemeentes
df['Provincie'] = provincies

df.rename(columns={'RecordedDate': 'RecordDate', 'LocationLongitude': 'Longitude', 'LocationLatitude': 'Latitude'}, inplace=True)
df.to_csv(output_file, sep=';', index=False)

print(f"\n Done! Resultaat staat in: {output_file}")