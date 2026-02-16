import pandas as pd
import requests
import time

# 1. Bestanden inladen
df_telpalen = pd.read_csv('data/lijst_telpalen.csv', sep=';')
df_zip = pd.read_excel('data/zipcodes_num_nl_2025.xls')

# Postcodes opschonen
df_zip['Postcode'] = pd.to_numeric(df_zip['Postcode'], errors='coerce').fillna(0).astype(int).astype(str)

# # 2. API Functie voor Vlaanderen (Geopunt)
# def get_geopunt_data(lat, lon):
#     url = f"https://geo.api.vlaanderen.be/geolocation/v4/Location?lat={lat}&lon={lon}"
#     try:
#         response = requests.get(url, timeout=5)
#         if response.status_code == 200:
#             data = response.json()
#             if 'LocationResult' in data and len(data['LocationResult']) > 0:
#                 best_match = data['LocationResult'][0]
#                 return str(best_match.get('Zipcode')), best_match.get('Municipality')
#     except Exception as e:
#         print(f"API fout voor lat {lat}, lon {lon}: {e}")
#     return None, None

# 3. Verrijkingslogica
def verrijk_locatie(row, df_zip):
    naam = str(row['name'])
    lat, lon = row['latitude'], row['longitude']
    
    postcode, plaats = None, None

    for _, z_row in df_zip.iterrows():
        if pd.notna(z_row['Plaatsnaam']) and z_row['Plaatsnaam'] in naam:
            postcode = z_row['Postcode']
            plaats = z_row['Plaatsnaam']
            break

    # if not postcode or not plaats:
    #     api_postcode, api_plaats = get_geopunt_data(lat, lon)
    #     if api_postcode:
    #         postcode = api_postcode
    #         plaats = api_plaats
    #     time.sleep(0.1)

    if postcode:
        match = df_zip[df_zip['Postcode'] == postcode]
        if not match.empty:
            m = match.iloc[0]
            return pd.Series([postcode, plaats, m['Hoofdgemeente'], m['Provincie']])

    return pd.Series([None, None, None, None])

# 4. Data verwerken
print("Start automatische verwerking...")
nieuwe_kolommen = ['postalcode', 'municipality', 'main_municipality', 'province']
df_telpalen[nieuwe_kolommen] = df_telpalen.apply(lambda row: verrijk_locatie(row, df_zip), axis=1)

# 5. Kolommen hernoemen en in de exacte volgorde zetten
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

# Filter en sorteer de kolommen
df_telpalen = df_telpalen[gewenste_volgorde]

# 6. Resultaat opslaan (met komma als scheidingsteken zoals gevraagd)
df_telpalen.to_csv('data/telpalen_loc.csv', index=False, sep=',')
print("Verwerking voltooid. Bestand opgeslagen als 'telpalen_loc.csv'.")