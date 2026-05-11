import os
import pandas as pd

def fill_DimWeatherStation(engine):
    bestand = "data/aws_station.csv"
    if not os.path.exists(bestand):
        print("Geen weerstations CSV bestand gevonden")
        return

    print(f"Bestand gevonden: {os.path.basename(bestand)}")
    df = pd.read_csv(bestand)
    print(f"{len(df)} weerstations ingelezen")
    print(f"Kolommen in CSV: {list(df.columns)}")

    # Coordinates uit the_geom halen — POINT (lat lon) in this dataset
    if 'the_geom' in df.columns:
        coords = df['the_geom'].str.extract(r'POINT\s*\(\s*([^\s]+)\s+([^\s\)]+)\s*\)')
        df['Latitude'] = pd.to_numeric(coords[0], errors='coerce')
        df['Longitude'] = pd.to_numeric(coords[1], errors='coerce')

    # Haal extra locatievelden op uit DimLocation
    df_location = pd.read_sql("""
        SELECT
            location_key,
            latitude,
            longitude,
            postal_code,
            province
        FROM DimLocation
    """, engine)

    # afronde naar 6 na de komma
    df['lat_round'] = df['Latitude'].round(6)
    df['lon_round'] = df['Longitude'].round(6)

    df_location['lat_round'] = pd.to_numeric(df_location['latitude'], errors='coerce').round(6)
    df_location['lon_round'] = pd.to_numeric(df_location['longitude'], errors='coerce').round(6)

    # joinen vanuit DimLocation
    df = df.merge(
        df_location[['location_key', 'latitude', 'longitude', 'postal_code', 'province', 'lat_round', 'lon_round']],
        how='left',
        on=['lat_round', 'lon_round']
    )

    # Use 'code' as WeatherStationID
    if 'code' not in df.columns:
        print("Geen kolom 'code' gevonden")
        return

    # pk toevoegen als auto-increment
    df['WeatherStationKey'] = range(1, len(df) + 1)

    df_final = pd.DataFrame({
        'WeatherStationKey': df['WeatherStationKey'],
        'WeatherStationID': df['code'],
        'Name': df['name'],
        'Point': df['the_geom'] if 'the_geom' in df.columns else None,
        'location_key': df['location_key'],
        'Altitude': df['altitude'] if 'altitude' in df.columns else None,
        'latitude': df['latitude'] if 'latitude' in df.columns else df['Latitude'],
        'longitude': df['longitude'] if 'longitude' in df.columns else df['Longitude'],
        'province': df['province'],
        'zipcode': df['postal_code']
    })

    # verwijder dupes
    df_final = df_final.drop_duplicates(subset=['WeatherStationID']).reset_index(drop=True)

    try:
        df_final.to_sql('DimWeatherStation', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df_final)} weerstations toegevoegd aan DimWeatherStation")
    except Exception as e:
        print(f"Fout bij wegschrijven DimWeatherStation: {e}")
