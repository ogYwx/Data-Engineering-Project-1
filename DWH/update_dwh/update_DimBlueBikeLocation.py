import glob
import os
import pandas as pd

def update_DimBlueBikeLocation(engine):
    """Voeg nieuwe blue-bike locaties toe uit nieuw CSV bestand, met controle op dubbels."""
    
    # Zoek naar nieuwste blue-bike CSV bestand
    csv_files = glob.glob("data/bluebike_data/bluebike_locations_*.csv")
    if not csv_files:
        print("  Geen blue bike CSV bestand gevonden")
        return

    bestand = max(csv_files, key=os.path.getctime)
    print(f"Bestand gevonden: {os.path.basename(bestand)}")

    df = pd.read_csv(bestand)
    print(f"{len(df)} blue bike locaties ingelezen")

    # Haal DimLocation op
    df_location = pd.read_sql(
        "SELECT location_key, province, municipality, postal_code, latitude, longitude  FROM DimLocation",
        engine
    )

    # Rond af voor merge voor beter match met DimLocation
    df['lat_round'] = pd.to_numeric(df['latitude'], errors='coerce').round(4)
    df['lon_round'] = pd.to_numeric(df['longitude'], errors='coerce').round(5)
    df_location['lat_round'] = pd.to_numeric(df_location['latitude'], errors='coerce').round(4)
    df_location['lon_round'] = pd.to_numeric(df_location['longitude'], errors='coerce').round(5)

    df_merged = df.merge(df_location[['location_key', 'province', 'municipality', 'postal_code', 'lat_round', 'lon_round']],
                         on=['lat_round', 'lon_round'], how='left')

    # Verwijder locaties die niet konden gekoppeld worden aan DimLocation 
    if df_merged['location_key'].isna().any():
        missing = df_merged['location_key'].isna().sum()
        print(f"WAARSCHUWING: {missing} blue bike locaties niet gekoppeld aan DimLocation")
        df_merged = df_merged.dropna(subset=['location_key'])

    # df_merged['location_key'] = df_merged['location_key'].astype(int) # Wordt niet in DimBlueBikeLocation gestoken

    df_final = pd.DataFrame({
        # blue_bikes_location_key vult zichzelf automatisch
        'id': df_merged.get('id'),
        'name': df_merged.get('name'),
        'province': df_merged.get('province'),
        'municipality': df_merged.get('municipality'),
        'postal_code': df_merged.get('postal_code'),
        'latitude': df_merged.get('latitude'),
        'longitude': df_merged.get('longitude'),
        'max_capacity': df_merged.get('max_capacity')
    })

    # Dedupliceer op id, want dat is de primary key in de database en moet uniek zijn zodat we geen errors krijgen bij het wegschrijven naar de database
    df_final = df_final.drop_duplicates(subset=['id']).reset_index(drop=True)

    try:
        df_final.to_sql('DimBlueBikeLocation', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df_final)} blue bike locaties toegevoegd aan DimBlueBikeLocation")
    except Exception as e:
        print(f"Fout bij wegschrijven DimBlueBikeLocation: {e}")
