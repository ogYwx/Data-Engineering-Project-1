import pandas as pd

def get_next_key(engine, table, key_column):
    """Haal de volgende beschikbare key op."""
    try:
        result = pd.read_sql(f"SELECT ISNULL(MAX([{key_column}]), 0) AS max_key FROM [{table}]", engine)
        return int(result['max_key'].iloc[0]) + 1
    except Exception:
        return 1

def get_existing_keys(engine, table, key_column):
    """Haal bestaande keys op uit een tabel."""
    try:
        df = pd.read_sql(f"SELECT [{key_column}] FROM [{table}]", engine)
        return set(df[key_column].tolist())
    except Exception:
        return set()

def update_DimLocation_for_counting_points(engine, df_telpalen):
    """Voeg nieuwe locaties toe aan DimLocation voor telpalen met een onbekende locatie."""
    df_existing_loc = pd.read_sql("SELECT location_key, latitude, longitude FROM DimLocation", engine)
    df_existing_loc['lat_round'] = df_existing_loc['latitude'].round(6) # round up to 6 decimals 
    df_existing_loc['lon_round'] = df_existing_loc['longitude'].round(6)

    df_telpalen['lat_round'] = df_telpalen['latitude'].round(6)
    df_telpalen['lon_round'] = df_telpalen['longitude'].round(6)

    existing_coords = set(zip(df_existing_loc['lat_round'], df_existing_loc['lon_round']))
    new_coords_mask = df_telpalen.apply(
        lambda row: (row['lat_round'], row['lon_round']) not in existing_coords, axis=1
    )
    df_new_locations = df_telpalen[new_coords_mask].drop_duplicates(subset=['lat_round', 'lon_round'])

    if len(df_new_locations) > 0:
        next_key = get_next_key(engine, 'DimLocation', 'location_key')

        col_mapping = {}
        for col in df_new_locations.columns:
            cl = col.lower()
            if cl in ('postalcode', 'postal_code', 'zipcode'):
                col_mapping[col] = 'postal_code'
            elif cl == 'municipality':
                col_mapping[col] = 'municipality'
            elif cl == 'main_municipality':
                col_mapping[col] = 'main_municipality'
            elif cl == 'province':
                col_mapping[col] = 'province'

        df_new_locations = df_new_locations.rename(columns=col_mapping)

        needed = ['latitude', 'longitude', 'postal_code', 'municipality', 'main_municipality', 'province']
        for c in needed:
            if c not in df_new_locations.columns:
                df_new_locations[c] = None

        df_insert = df_new_locations[needed].copy().reset_index(drop=True)
        df_insert['postal_code'] = pd.to_numeric(df_insert['postal_code'], errors='coerce').astype('Int64')
        df_insert['location_key'] = range(next_key, next_key + len(df_insert))

        try:
            df_insert.to_sql('DimLocation', engine, if_exists='append', index=False)
            print(f"  {len(df_insert)} nieuwe locaties toegevoegd aan DimLocation")
        except Exception as e:
            print(f"  Fout bij toevoegen locaties: {e}")

    # Geef alle locaties terug voor de mapping
    df_all_loc = pd.read_sql("SELECT location_key, latitude, longitude FROM DimLocation", engine)
    df_all_loc['lat_round'] = df_all_loc['latitude'].round(6)
    df_all_loc['lon_round'] = df_all_loc['longitude'].round(6)
    return df_all_loc

def update_DimLocation_for_weatherstations(engine, df_nieuwe_locaties):
    """Hulpfunctie om nieuwe locaties voor weerstations toe te voegen aan DimLocation."""
    
    # Haal bestaande locaties op
    df_existing_loc = pd.read_sql("SELECT location_key, latitude, longitude FROM DimLocation", engine)
    df_existing_loc['lat_round'] = df_existing_loc['latitude'].round(6)
    df_existing_loc['lon_round'] = df_existing_loc['longitude'].round(6)

    # Rond nieuwe locaties af
    df_nieuwe_locaties['lat_round'] = df_nieuwe_locaties['latitude'].round(6)
    df_nieuwe_locaties['lon_round'] = df_nieuwe_locaties['longitude'].round(6)

    # Zoek nieuwe locaties
    existing_coords = set(zip(df_existing_loc['lat_round'], df_existing_loc['lon_round']))
    new_mask = df_nieuwe_locaties.apply(
        lambda r: (r['lat_round'], r['lon_round']) not in existing_coords, axis=1
    )
    df_new_locs = df_nieuwe_locaties[new_mask].drop_duplicates(subset=['lat_round', 'lon_round'])

    if len(df_new_locs) > 0:
        # Bepaal volgende location_key
        next_key = df_existing_loc['location_key'].max() + 1 if not df_existing_loc.empty else 1

        # Bouw dataframe om in te voegen
        df_insert = pd.DataFrame({
            'location_key': range(next_key, next_key + len(df_new_locs)),
            'latitude': df_new_locs['latitude'].values,
            'longitude': df_new_locs['longitude'].values,
            'postal_code': df_new_locs.get('postal_code', None),
            'municipality': df_new_locs.get('municipality', None),
            'main_municipality': df_new_locs.get('main_municipality', None),
            'province': df_new_locs.get('province', None)
        })

        try:
            df_insert.to_sql('DimLocation', engine, if_exists='append', index=False)
            print(f"    {len(df_insert)} nieuwe locaties toegevoegd aan DimLocation voor weerstations")
        except Exception as e:
            print(f"    Fout bij toevoegen locaties: {e}")

    # Geef alle locaties terug
    df_all_loc = pd.read_sql("SELECT location_key, latitude, longitude FROM DimLocation", engine)
    return df_all_loc
