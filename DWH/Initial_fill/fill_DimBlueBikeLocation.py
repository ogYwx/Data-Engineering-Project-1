import glob
import os
import pandas as pd

def fill_DimBlueBikeLocation(engine):
    """Vul DimBlueBikeLocation met blue bike locaties, gekoppeld aan DimLocation."""
    csv_files = glob.glob("data/bluebike_data/bluebike_locations_*.csv")
    if not csv_files:
        print("Geen blue bike CSV bestand gevonden")
        return

    # zoek meest recent data file
    bestand = max(csv_files, key=os.path.getctime)
    print(f"Bestand gevonden: {os.path.basename(bestand)}")

    df = pd.read_csv(bestand)
    print(f"{len(df)} blue bike locaties ingelezen")

    # Haal DimLocation op voor locatie
    df_location = pd.read_sql(
        "SELECT location_key, province, municipality, postal_code, latitude, longitude FROM DimLocation",
        engine
    )

    df['lat_round'] = pd.to_numeric(df['latitude'], errors='coerce').round(4)
    df['lon_round'] = pd.to_numeric(df['longitude'], errors='coerce').round(5)
    df_location['lat_round'] = pd.to_numeric(df_location['latitude'], errors='coerce').round(4)
    df_location['lon_round'] = pd.to_numeric(df_location['longitude'], errors='coerce').round(5)

    # Rond af voor merge voor beter match met DimLocation
    df_merged = df.merge(df_location[['location_key', 'province', 'municipality', 'postal_code', 'lat_round', 'lon_round']],
                         on=['lat_round', 'lon_round'], how='left')

    # Insert ontbrekende coördinaten in DimLocation en haal nieuwe keys op
    if df_merged['location_key'].isna().any():
        missing = df_merged[df_merged['location_key'].isna()].copy()
        missing_count = len(missing)
        print(f"WAARSCHUWING: {missing_count} blue bike locaties niet gekoppeld aan DimLocation — worden nu ingevoegd.")

        # Dedupliceer ontbrekende locaties op afgeronde coördinaten
        missing_coords = missing[['lat_round', 'lon_round', 'latitude', 'longitude']].drop_duplicates(subset=['lat_round', 'lon_round'])

        # Bepaal de volgende beschikbare location_key
        max_key = pd.read_sql("SELECT ISNULL(MAX(location_key), 0) AS max_key FROM DimLocation", engine).iloc[0]['max_key']
        new_keys = range(int(max_key) + 1, int(max_key) + 1 + len(missing_coords))

        # Bouw een DataFrame voor insert in DimLocation
        df_new_locations = pd.DataFrame({
            'location_key': list(new_keys),
            'latitude': missing_coords['latitude'].values,
            'longitude': missing_coords['longitude'].values,
        })

        # Insert nieuwe locaties in DimLocation
        df_new_locations.to_sql('DimLocation', engine, if_exists='append', index=False)
        print(f"{len(df_new_locations)} nieuwe locaties ingevoegd in DimLocation")

        # Haal DimLocation opnieuw op met de nieuw gegenereerde location_keys
        df_location = pd.read_sql(
            "SELECT location_key, province, municipality, postal_code, latitude, longitude FROM DimLocation",
            engine
        )
        df_location['lat_round'] = pd.to_numeric(df_location['latitude'], errors='coerce').round(4)
        df_location['lon_round'] = pd.to_numeric(df_location['longitude'], errors='coerce').round(5)

        # Opnieuw mergen met volledige DimLocation
        df_merged = df.merge(df_location[['location_key', 'province', 'municipality', 'postal_code', 'lat_round', 'lon_round']],
                             on=['lat_round', 'lon_round'], how='left')

    df_merged['location_key'] = df_merged['location_key'].astype(int)

    df_final = pd.DataFrame({
        'id': df_merged['id'],
        'name': df_merged['name'] if 'name' in df_merged.columns else None,
        'province': df_merged['province'],
        'municipality': df_merged['municipality'],
        'postal_code': df_merged['postal_code'],
        'latitude': df_merged['latitude'],
        'longitude': df_merged['longitude'],
        'max_capacity': df_merged['max_capacity']
    })

    # Dedupliceer op id
    df_final = df_final.drop_duplicates(subset=['id']).reset_index(drop=True)

    try:
        df_final.to_sql('DimBlueBikeLocation', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df_final)} blue bike locaties toegevoegd aan DimBlueBikeLocation")
    except Exception as e:
        print(f"Fout bij wegschrijven DimBlueBikeLocation: {e}")
