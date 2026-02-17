import pandas as pd
import requests


# 1. Configuratie
INPUT_FILE = 'data/DEPI_HOGENT_mobiliteitsbevraging_2024.csv'
OUTPUT_FILE = 'data/DWH_HOGENT_mobiliteit_verrijkt.csv'


GEWENSTE_KOLOMMEN = [
    'RecordedDate', 'ResponseId', 'LocationLongitude', 'LocationLatitude', 
    'werkplek', 'pendeltijd', 'pendelafstand', 'vervoermiddel'
]

# 2. Functie voor de API-call
def get_location_data(lat, lon):
    if pd.isna(lat) or pd.isna(lon):
        return (None, None, None) 
    
    try:
        # Omzetten naar float
        lat_f = float(str(lat).replace(',', '.'))
        lon_f = float(str(lon).replace(',', '.'))
        
        # Corrigeer ontbrekende decimalen (Vlaanderen ligt rond 51 NB en 3-5 OL)
        while lat_f > 90: 
            lat_f /= 10
        while lon_f > 10: 
            lon_f /= 10
            
        url = f"https://geo.api.vlaanderen.be/geolocation/v4/Location?latlon={lat_f},{lon_f}"
        
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            data = response.json()
            if 'LocationResult' in data and len(data['LocationResult']) > 0:
                resultaat = data['LocationResult'][0]
                return (resultaat.get('Zipcode'), resultaat.get('Municipality'), resultaat.get('Province'))
    except Exception as e:
        print(f"Fout bij API-call voor {lat}, {lon}: {e}")
        
    return (None, None, None)

# 3. Data Inlezen en Verwerken
print("CSV inlezen...")
# Lees in met puntkomma en herken komma's als mogelijke decimalen
df = pd.read_csv(INPUT_FILE, sep=';', encoding='latin1', decimal=',')

# Behoud enkel de gewenste kolommen
kolommen_in_df = [c for c in GEWENSTE_KOLOMMEN if c in df.columns]
df = df[kolommen_in_df]

print("Locatiegegevens ophalen via API (dit kan even duren)...")

if 'LocationLatitude' in df.columns and 'LocationLongitude' in df.columns:
    resultaten = [get_location_data(lat, lon) for lat, lon in zip(df['LocationLatitude'], df['LocationLongitude'])]
    
    # Wijs de resultaten veilig toe
    df[['Postcode', 'Gemeente', 'Provincie']] = pd.DataFrame(resultaten, index=df.index)
else:
    print("Let op: Locatiekolommen konden niet gevonden worden voor API verrijking.")

# 4. Resultaat Opslaan
df.to_csv(OUTPUT_FILE, sep=';', index=False)
print(f"Verwerking voltooid. Opgeslagen als {OUTPUT_FILE}")