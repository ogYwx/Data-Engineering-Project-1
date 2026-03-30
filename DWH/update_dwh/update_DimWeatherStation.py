import os
import pandas as pd
from update_dwh.assisting_functions import update_DimLocation_for_weatherstations

def update_DimWeatherStation(engine):
    """Voeg nieuwe weerstations toe uit aws_station.csv, met controle op dubbels."""
    
    bestand = "data/aws_station.csv"
    if not os.path.exists(bestand):
        print("  Geen weerstations CSV bestand gevonden")
        return

    print(f"  Bestand gevonden: {os.path.basename(bestand)}")
    df_new = pd.read_csv(bestand)
    print(f"  {len(df_new)} weerstations ingelezen uit CSV")

    # Haal bestaande weerstations op uit database
    try:
        df_existing = pd.read_sql(
            "SELECT WeatherStationKey, WeatherStationID, Name, Point, location_key, Altitude "
            "FROM DimWeatherStation", 
            engine
        )
        print(f"  {len(df_existing)} bestaande weerstations in DWH")
    except Exception as e:
        print(f"  Fout bij ophalen bestaande data: {e}")
        df_existing = pd.DataFrame()

    # Identificeer weerstations op basis van unieke combinaties
    if 'WeatherStationID' in df_new.columns:
        # Filter op basis van ID
        if not df_existing.empty and 'WeatherStationID' in df_existing.columns:
            bestaande_ids = set(df_existing['WeatherStationID'].astype(str))
            df_new['is_nieuw_op_id'] = ~df_new['WeatherStationID'].astype(str).isin(bestaande_ids)
        else:
            df_new['is_nieuw_op_id'] = True
    else:
        print("  Geen WeatherStationID kolom gevonden in CSV!")
        return

    # Controleer op dubbele locaties
    try:
        df_locaties = pd.read_sql(
            "SELECT location_key, latitude, longitude FROM DimLocation", 
            engine
        )
        df_locaties['lat_round'] = df_locaties['latitude'].round(6)
        df_locaties['lon_round'] = df_locaties['longitude'].round(6)
        bestaande_locaties = set(zip(df_locaties['lat_round'], df_locaties['lon_round']))
    except Exception:
        bestaande_locaties = set()

    # Rond coördinaten af voor matching
    df_new['lat_round'] = pd.to_numeric(df_new['Latitude'], errors='coerce').round(4)
    df_new['lon_round'] = pd.to_numeric(df_new['Longitude'], errors='coerce').round(5)

    # Markeer welke locaties al bestaan
    df_new['locatie_bestaat_al'] = df_new.apply(
        lambda r: (r['lat_round'], r['lon_round']) in bestaande_locaties, axis=1
    )

    # Alleen nieuwe weerstations die nog niet bestaan op ID EN locatie
    df_te_verwerken = df_new[df_new['is_nieuw_op_id'] & ~df_new['locatie_bestaat_al']].copy()
    
    # Verwijder ook dubbele locaties binnen de nieuwe data zelf
    df_te_verwerken = df_te_verwerken.drop_duplicates(subset=['lat_round', 'lon_round'])
    
    print(f"  {len(df_te_verwerken)} nieuwe weerstations om toe te voegen")

    if len(df_te_verwerken) == 0:
        print("  Geen nieuwe weerstations om toe te voegen")
        return

    # Voeg nieuwe locaties toe aan DimLocation
    df_nieuwe_locaties = df_te_verwerken[['Latitude', 'Longitude']].copy()
    df_nieuwe_locaties = df_nieuwe_locaties.rename(columns={
        'Latitude': 'latitude',
        'Longitude': 'longitude'
    })
    
    # Voeg adresgegevens toe als ze beschikbaar zijn in de CSV
    if 'postcode' in df_te_verwerken.columns:
        df_nieuwe_locaties['postal_code'] = df_te_verwerken['postcode']
    else:
        df_nieuwe_locaties['postal_code'] = None
        
    if 'gemeente' in df_te_verwerken.columns:
        df_nieuwe_locaties['municipality'] = df_te_verwerken['gemeente']
    else:
        df_nieuwe_locaties['municipality'] = None
        
    if 'provincie' in df_te_verwerken.columns:
        df_nieuwe_locaties['province'] = df_te_verwerken['provincie']
    else:
        df_nieuwe_locaties['province'] = None
    
    df_nieuwe_locaties['main_municipality'] = None

    # Roep de update_DimLocation functie aan
    df_all_loc = update_DimLocation_for_weatherstations(engine, df_nieuwe_locaties)

    # Koppel location_key aan de nieuwe weerstations
    df_all_loc['lat_round'] = pd.to_numeric(df_all_loc['latitude'], errors='coerce').round(4)
    df_all_loc['lon_round'] = pd.to_numeric(df_all_loc['longitude'], errors='coerce').round(5)

    df_te_verwerken = df_te_verwerken.merge(
        df_all_loc[['location_key', 'lat_round', 'lon_round']],
        on=['lat_round', 'lon_round'],
        how='left'
    )

    # Controleer of alle weerstations een location_key hebben
    if df_te_verwerken['location_key'].isna().any():
        missing = df_te_verwerken['location_key'].isna().sum()
        print(f"  WAARSCHUWING: {missing} weerstations konden niet gekoppeld worden aan DimLocation")
        df_te_verwerken = df_te_verwerken.dropna(subset=['location_key'])

    df_te_verwerken['location_key'] = df_te_verwerken['location_key'].astype(int)

    # Genereer nieuwe WeatherStationKey
    max_key = 0
    if not df_existing.empty and 'WeatherStationKey' in df_existing.columns:
        max_key = df_existing['WeatherStationKey'].max()
    
    df_te_verwerken['WeatherStationKey'] = range(max_key + 1, max_key + 1 + len(df_te_verwerken))

    # Hernoem kolommen naar database namen
    rename_map = {
        'WeatherStationID': 'WeatherStationID',
        'Name': 'Name',
        'Point': 'Point',
        'Altitude': 'Altitude'
    }
    
    # Alleen kolommen die bestaan hernoemen
    for oud, nieuw in rename_map.items():
        if oud in df_te_verwerken.columns:
            df_te_verwerken = df_te_verwerken.rename(columns={oud: nieuw})

    # Selecteer de juiste kolommen
    needed = ['WeatherStationKey', 'WeatherStationID', 'Name', 'Point', 'location_key', 'Altitude']
    for col in needed:
        if col not in df_te_verwerken.columns:
            df_te_verwerken[col] = None

    df_final = df_te_verwerken[needed].copy()

    print(f"  {len(df_final)} weerstations klaar om toe te voegen")
    print(f"  Kolommen: {list(df_final.columns)}")

    # Schrijf weg naar database
    try:
        df_final.to_sql('DimWeatherStation', engine, if_exists='append', index=False)
        print(f"  Gelukt! {len(df_final)} nieuwe weerstations toegevoegd aan DimWeatherStation")
    except Exception as e:
        print(f"  Fout bij wegschrijven DimWeatherStation: {e}")
