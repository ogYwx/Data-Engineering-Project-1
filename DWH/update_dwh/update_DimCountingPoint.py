import os
import pandas as pd
from update_dwh.assisting_functions import get_next_key, get_existing_keys, update_DimLocation_for_counting_points

def update_DimCountingPoint(engine):
    """Ik voeg nieuwe telpalen toe, check op dubbels en locatie-uniekheid."""
    bestand = "data/telpalen_loc.csv"
    if not os.path.exists(bestand):
        bestand = "data/lijst_telpalen.csv"
        if not os.path.exists(bestand):
            print("  Geen telpalen locatie bestand gevonden")
            return

    df = pd.read_csv(bestand, sep=';')
    print(f"  {len(df)} telpalen ingelezen uit {os.path.basename(bestand)}")

    # Normaliseer kolomnamen
    col_rename = {}
    for col in df.columns:
        cl = col.lower()
        if cl == 'latitude':
            col_rename[col] = 'latitude'
        elif cl == 'longitude':
            col_rename[col] = 'longitude'
    df = df.rename(columns=col_rename)

    if 'latitude' not in df.columns or 'longitude' not in df.columns:
        print("  Geen latitude/longitude kolommen gevonden")
        return

    # Zoek de ID kolom
    id_col = None
    for candidate in ['counting_point_id', 'counting_point_key', 'id']:
        if candidate in df.columns:
            id_col = candidate
            break
    if id_col is None:
        print(f"  Geen ID kolom gevonden. Kolommen: {list(df.columns)}")
        return

    # Filter telpalen die al bestaan op key
    existing_keys = get_existing_keys(engine, 'DimCountingPoint', 'counting_point_key')
    print(f"  {len(existing_keys)} bestaande telpalen in DWH")

    df_new = df[~df[id_col].isin(existing_keys)].copy()
    print(f"  {len(df_new)} nieuwe telpalen na filter op key")

    if len(df_new) == 0:
        print("  Geen nieuwe telpalen om toe te voegen")
        return

    # Filter: geen 2 telpalen op dezelfde locatie
    try:
        df_existing_cp = pd.read_sql(
            "SELECT cp.counting_point_key, l.latitude, l.longitude "
            "FROM DimCountingPoint cp JOIN DimLocation l ON cp.location_key = l.location_key",
            engine
        )
        df_existing_cp['lat_round'] = df_existing_cp['latitude'].round(6)
        df_existing_cp['lon_round'] = df_existing_cp['longitude'].round(6)
        existing_locations = set(zip(df_existing_cp['lat_round'], df_existing_cp['lon_round']))
    except Exception:
        existing_locations = set()

    df_new['lat_round'] = df_new['latitude'].round(6)
    df_new['lon_round'] = df_new['longitude'].round(6)

    df_new = df_new[
        df_new.apply(lambda r: (r['lat_round'], r['lon_round']) not in existing_locations, axis=1)
    ]
    df_new = df_new.drop_duplicates(subset=['lat_round', 'lon_round'])
    print(f"  {len(df_new)} telpalen na locatie-duplicaat filter")

    if len(df_new) == 0:
        print("  Geen nieuwe telpalen om toe te voegen na locatie filter")
        return

    # Zorg dat locaties bestaan in DimLocation
    df_all_loc = update_DimLocation_for_counting_points(engine, df_new)

    # Koppel location_key
    df_new['lat_round'] = df_new['latitude'].round(6)
    df_new['lon_round'] = df_new['longitude'].round(6)
    df_merged = df_new.merge(
        df_all_loc[['location_key', 'lat_round', 'lon_round']],
        on=['lat_round', 'lon_round'],
        how='left'
    )
    df_merged = df_merged.dropna(subset=['location_key'])
    df_merged['location_key'] = df_merged['location_key'].astype(int)

    df_final = pd.DataFrame({
        'counting_point_key': df_merged[id_col],
        'location_key': df_merged['location_key'].values
    })

    optional_mappings = {
        'counting_point_name': ['counting_point_name', 'name'],
        'first_data': ['first_data'],
        'granularity': ['granularity'],
        'directional': ['directional'],
        'direction_name': ['direction_name'],
        'direction_name_in': ['direction_name_in'],
        'direction_name_out': ['direction_name_out'],
        'domain_id': ['domain_id'],
        'domain_name': ['domain_name'],
        'description': ['description']
    }
    for target_col, source_candidates in optional_mappings.items():
        found = False
        for src in source_candidates:
            if src in df_merged.columns:
                df_final[target_col] = df_merged[src].values
                found = True
                break
        if not found:
            df_final[target_col] = None

    df_final = df_final.drop_duplicates(subset=['counting_point_key']).reset_index(drop=True)

    try:
        df_final.to_sql('DimCountingPoint', engine, if_exists='append', index=False)
        print(f"  Gelukt! {len(df_final)} nieuwe telpalen toegevoegd aan DimCountingPoint")
    except Exception as e:
        print(f"  Fout bij wegschrijven DimCountingPoint: {e}")
