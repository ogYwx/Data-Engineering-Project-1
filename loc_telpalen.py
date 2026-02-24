import pandas as pd
import requests
import time

# 1. Bestanden inladen die nodig zijn voor de verwerking van de telpalen data
df_telpalen = pd.read_csv('data/lijst_telpalen.csv', sep=';')
df_zip = pd.read_excel('data/zipcodes_num_nl_2025.xls')

# Postcodes opschonen , errors='coerce' zorgt ervoor dat niet-numerieke waarden worden omgezet naar NaN en opvullen met 0
df_zip['Postcode'] = pd.to_numeric(df_zip['Postcode'], errors='coerce').fillna(0).astype(int).astype(str)
 
# API functie om postcode en gemeente op te halen op basis van coördinaten 
def get_geopunt_data(lat, lon):
    url = f"https://geo.api.vlaanderen.be/geolocation/v4/Location?latlon={lat},{lon}"
    try:
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            data = response.json()
            # controleren of er een resultaat is 
            if 'LocationResult' in data and len(data['LocationResult']) > 0:
                # Het beste resultaat nemen (meestal de eerste in de lijst) 
                best_match = data['LocationResult'][0]
                return str(best_match.get('Zipcode')), best_match.get('Municipality')
    except Exception as e:
        pass
    return None, None   

# Locatie aanvullen via API of tekstherkenning als fallback 
def verrijk_locatie(row, df_zip):
    naam = str(row['name'])
    lat, lon = row['latitude'], row['longitude']
    
    # Initieel lege waarden
    postcode, plaats = None, None

    # Postcode en plaats proberen op te halen via API
    api_postcode, api_plaats = get_geopunt_data(lat, lon)
    # Belangrijk om de API server niet te overbelasten wacht 0.1 seconde tussen de verzoeken
    time.sleep(0.1) 

    if api_postcode:
        postcode = api_postcode
        plaats = api_plaats
    else:
        # Tekstherkenning als fallback als API mislukt 
        for _, z_row in df_zip.iterrows():
            if pd.notna(z_row['Plaatsnaam']) and z_row['Plaatsnaam'] in naam:
                postcode = z_row['Postcode']
                plaats = z_row['Plaatsnaam']
                break

    # Verdere data aanvullen (Hoofdgemeente en Provincie) vanuit Excel
    if postcode:
        match = df_zip[df_zip['Postcode'] == postcode]
        if not match.empty:
            # De eerste eruit halen -> iloc[0]
            m = match.iloc[0]
            # retourneerd postcode , plaats ,hoofdgemeente en provincie als pandas series zodat deze direct in de dataframe kan worden toegevoegd
            return pd.Series([postcode, plaats, m['Hoofdgemeente'], m['Provincie']])

    return pd.Series([None, None, None, None])

# Data verwerken 
print("Start automatische verwerking...")

nieuwe_kolommen = ['postalcode', 'municipality', 'main_municipality', 'province']
# De functie verrijk_locatie wordt toegepast op elke rij van df_telpalen                   axis=1 per rij en niet per kolom (axis=0)
df_telpalen[nieuwe_kolommen] = df_telpalen.apply(lambda row: verrijk_locatie(row, df_zip), axis=1)


# Kolommen hernoemen en in volgorde zetten
df_telpalen.rename(columns={
    'id': 'counting_point_id',
    'customId': 'custom_id',
    'name': 'counting_point_name',
    'firstData': 'first_data'
}, inplace=True) # gebruiken inplace=True om direct in de originele dataframe te wijzigen zonder een nieuwe aan te maken

# Gewenste volgorde van de kolommen definiëren, zodat het eindresultaat netjes en consistent is
gewenste_volgorde = [
    'counting_point_id', 'custom_id', 'counting_point_name', 'latitude', 
    'longitude', 'first_data', 'granularity', 'directional', 'domain_id', 
    'domain_name', 'description', 'postalcode', 'municipality', 
    'main_municipality', 'province'
]


# Filter en sorteer de kolommen op basis van de gewenste volgorde
df_telpalen = df_telpalen[gewenste_volgorde]

# Resultaat opslaan als CSV-bestand        index=False om de index niet mee te nemen in het CSV-bestand maar enkel de data zelf
df_telpalen.to_csv('data/telpalen_loc.csv', index=False, sep=',')
print("Verwerking voltooid. Bestand opgeslagen als 'telpalen_loc.csv'.")