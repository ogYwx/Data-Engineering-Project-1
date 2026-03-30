import datetime
import pandas as pd
import glob
import os
import json
from sqlalchemy import create_engine, text
from pathlib import Path

def get_engine():
    with open('DWH/connection_string.json', 'r') as file:
        data = json.load(file)
    return create_engine(data["connection_string"])


# voorkom duplicates door ze op te halen voor dat je ze toevoegt
def get_existing_keys(engine, table, key_column):
    """Haal bestaande keys op uit een tabel."""
    try:
        df = pd.read_sql(f"SELECT [{key_column}] FROM [{table}]", engine)
        return set(df[key_column].tolist())
    except Exception:
        return set()

# berekent de volgende vrije key zodat de er geen conflicten zijn
def get_next_key(engine, table, key_column):
    """Haal de volgende beschikbare key op."""
    try:
        result = pd.read_sql(f"SELECT ISNULL(MAX([{key_column}]), 0) AS max_key FROM [{table}]", engine)
        return int(result['max_key'].iloc[0]) + 1
    except Exception:
        return 1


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

# enkel toevoegen als er nieuwe telpalen zijn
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

def update_FactCountings(engine):
    """Ik voeg nieuwe telgegevens toe met checks op duplicaten, FK, toekomst en negatieve waarden."""
    bestanden = sorted(glob.glob('data/*telpalen*.csv') + glob.glob('data/data-telpalen/*.csv'))
    if not bestanden:
        print("  Geen telpalen data bestanden gevonden")
        return

    dfs = []
    for f in bestanden:
        basename = os.path.basename(f).lower()
        if 'loc' in basename or 'lijst' in basename:
            continue
        try:
            df_temp = pd.read_csv(f, sep=';')
            dfs.append(df_temp)
            print(f"    - {len(df_temp)} rijen uit {os.path.basename(f)}")
        except Exception as e:
            print(f"    Fout bij inlezen {os.path.basename(f)}: {e}")

    if not dfs:
        print("  Geen bruikbare telpalen data gevonden")
        return

    df = pd.concat(dfs, ignore_index=True)
    print(f"  Totaal: {len(df)} tellingen ingelezen")

    # Normaliseer kolomnamen
    col_map = {}
    for col in df.columns:
        col_lower = col.lower()
        if 'counting_point' in col_lower and ('id' in col_lower or 'key' in col_lower):
            col_map[col] = 'counting_point_key'
        elif col_lower in ('date_key', 'date'):
            col_map[col] = 'date_key'
        elif 'direction_in' in col_lower:
            col_map[col] = 'direction_in_counts'
        elif 'direction_out' in col_lower:
            col_map[col] = 'direction_out_counts'
        elif 'total' in col_lower:
            col_map[col] = 'total_counts'
    df = df.rename(columns=col_map)

    if 'counting_point_key' not in df.columns or 'date_key' not in df.columns:
        print(f"  Verplichte kolommen ontbreken. Beschikbaar: {list(df.columns)}")
        return

    # Negatieve waarden filteren
    for count_col in ['direction_in_counts', 'direction_out_counts', 'total_counts']:
        if count_col in df.columns:
            df[count_col] = pd.to_numeric(df[count_col], errors='coerce')
            df = df[df[count_col].isna() | (df[count_col] >= 0)]

    # Geen toekomstige datums
    vandaag = int(datetime.datetime.today().strftime('%Y%m%d'))
    df['date_key'] = pd.to_numeric(df['date_key'], errors='coerce')
    df = df.dropna(subset=['date_key'])
    df['date_key'] = df['date_key'].astype(int)
    df = df[df['date_key'] <= vandaag]

    # Foreign key checks
    geldige_palen = get_existing_keys(engine, 'DimCountingPoint', 'counting_point_key')
    df = df[df['counting_point_key'].isin(geldige_palen)]
    print(f"  {len(df)} tellingen na FK filter (telpalen)")

    geldige_dates = get_existing_keys(engine, 'DimDate', 'date_key')
    df = df[df['date_key'].isin(geldige_dates)]
    print(f"  {len(df)} tellingen na FK filter (datums)")

    # Geen identieke data (counting_point_key + date_key mag nog niet bestaan)
    try:
        df_existing = pd.read_sql("SELECT counting_point_key, date_key FROM FactCountings", engine)
        existing_pairs = set(zip(df_existing['counting_point_key'], df_existing['date_key']))
        df = df[
            df.apply(lambda r: (r['counting_point_key'], int(r['date_key'])) not in existing_pairs, axis=1)
        ]
        print(f"  {len(df)} tellingen na duplicaat filter")
    except Exception:
        print("  FactCountings tabel nog leeg, alle data is nieuw")

    if len(df) == 0:
        print("  Geen nieuwe tellingen om toe te voegen")
        return

    fact_cols = ['counting_point_key', 'date_key']
    for optional in ['direction_in_counts', 'direction_out_counts', 'total_counts']:
        if optional not in df.columns:
            df[optional] = None
        fact_cols.append(optional)

    df_final = df[fact_cols].drop_duplicates(
        subset=['counting_point_key', 'date_key']
    ).reset_index(drop=True)

    try:
        df_final.to_sql('FactCountings', engine, if_exists='append', index=False)
        print(f"  Gelukt! {len(df_final)} nieuwe tellingen toegevoegd aan FactCountings")
    except Exception as e:
        print(f"  Fout bij wegschrijven FactCountings: {e}")

# enkel toevoegen als er nieuwe data is, geen updates of deletes, dus geen SCD nodig
def update_FactMobilityStudents(engine):
    """Ik voeg nieuwe mobiliteitsdata van studenten toe met checks op duplicaten, toekomst en negatieve waarden."""
    bestand = "data/DEPI_HOGENT_mobiliteitsbevraging_2024.csv"
    if not os.path.exists(bestand):
        mogelijke = glob.glob("data/*mobiliteitsbevraging*.csv")
        if not mogelijke:
            print("  Geen mobiliteitsbevraging studenten bestand gevonden")
            return
        bestand = mogelijke[0]

    try:
        df = pd.read_csv(bestand, sep=',')
    except Exception:
        df = pd.read_csv(bestand, sep=';')
    print(f"  {len(df)} rijen ingelezen uit {os.path.basename(bestand)}")

    # Negatieve numerieke waarden filteren
    numeric_cols = df.select_dtypes(include='number').columns
    for col in numeric_cols:
        df = df[df[col].isna() | (df[col] >= 0)]

    # Toekomstige datums filteren
    vandaag = datetime.datetime.today()
    for col in df.columns:
        if 'date' in col.lower() or 'datum' in col.lower():
            try:
                df[col] = pd.to_datetime(df[col], errors='coerce')
                df = df[df[col].isna() | (df[col] <= vandaag)]
            except Exception:
                pass

    # Duplicaat check
    table_name = 'FactMobilityStudents'
    try:
        df_existing = pd.read_sql(f"SELECT * FROM [{table_name}]", engine)
        if len(df_existing) > 0:
            common_cols = [c for c in df.columns if c in df_existing.columns]
            if common_cols:
                df_merged = df.merge(df_existing[common_cols], on=common_cols, how='left', indicator=True)
                df = df_merged[df_merged['_merge'] == 'left_only'].drop(columns=['_merge'])
                print(f"  {len(df)} nieuwe rijen na duplicaat filter")
    except Exception:
        print(f"  Tabel {table_name} nog leeg, alle data is nieuw")

    if len(df) == 0:
        print("  Geen nieuwe studentenmobiliteitsdata om toe te voegen")
        return

    try:
        df.to_sql(table_name, engine, if_exists='append', index=False)
        print(f"  Gelukt! {len(df)} rijen toegevoegd aan {table_name}")
    except Exception as e:
        print(f"  Fout bij wegschrijven {table_name}: {e}")

def update_FactStudentTransportMode(engine):
    """Ik voeg nieuwe vervoermiddel data van studenten toe, geen duplicaten en geen negatieve waarden."""
    bestand = "data/vervoermiddel_studenten.csv"
    if not os.path.exists(bestand):
        print("  Geen vervoermiddel studenten bestand gevonden")
        return

    df = pd.read_csv(bestand, sep=';')
    print(f"  {len(df)} rijen ingelezen uit {os.path.basename(bestand)}")

    # Negatieve waarden filteren
    numeric_cols = df.select_dtypes(include='number').columns
    for col in numeric_cols:
        df = df[df[col].isna() | (df[col] >= 0)]

    # Duplicaat check
    table_name = 'FactStudentTransportMode'
    try:
        df_existing = pd.read_sql(f"SELECT * FROM [{table_name}]", engine)
        if len(df_existing) > 0:
            common_cols = [c for c in df.columns if c in df_existing.columns]
            if common_cols:
                df_merged = df.merge(df_existing[common_cols], on=common_cols, how='left', indicator=True)
                df = df_merged[df_merged['_merge'] == 'left_only'].drop(columns=['_merge'])
                print(f"  {len(df)} nieuwe rijen na duplicaat filter")
    except Exception:
        print(f"  Tabel {table_name} nog leeg, alle data is nieuw")

    if len(df) == 0:
        print("  Geen nieuwe data om toe te voegen")
        return

    try:
        df.to_sql(table_name, engine, if_exists='append', index=False)
        print(f"  Gelukt! {len(df)} rijen toegevoegd aan {table_name}")
    except Exception as e:
        print(f"  Fout bij wegschrijven {table_name}: {e}")

def update_DimTransportMode_SCD(engine):
    """Ik pas Slowly Changing Dimension Type 2 toe: oude data blijft, gewijzigde uitstoot krijgt een nieuwe rij."""
    bestand = "data/uitstoot_in_kg_CO2_per_km"
    if not os.path.exists(bestand):
        print(f"  Bestand niet gevonden: {bestand}")
        return

    df_new = pd.read_csv(bestand, sep=';')

    uitstoot_col = next((c for c in df_new.columns if c != 'Transportmiddel'), None)

    if uitstoot_col is None:
        print("  Geen uitstoot-kolom gevonden!")
        return

    df_new = df_new.rename(columns={
        'Transportmiddel': 'transport_mode_name',
        uitstoot_col: 'emission_of_co2_per_km'
    })

    df_new['emission_of_co2_per_km'] = (
        df_new['emission_of_co2_per_km']
        .astype(str)
        .str.replace(',', '.')
        .astype(float)
    )

    vandaag = datetime.date.today()

    # Haal bestaande actieve records op
    try:
        df_existing = pd.read_sql(
            "SELECT * FROM DimTransportMode WHERE is_current = 1", engine
        )
    except Exception:
        try:
            df_existing = pd.read_sql("SELECT * FROM DimTransportMode", engine)
            if 'is_current' not in df_existing.columns:
                with engine.connect() as conn:
                    try:
                        conn.execute(text("""
                            ALTER TABLE DimTransportMode 
                            ADD effective_date DATE DEFAULT GETDATE()
                        """))
                        conn.execute(text("""
                            ALTER TABLE DimTransportMode 
                            ADD end_date DATE NULL
                        """))
                        conn.execute(text("""
                            ALTER TABLE DimTransportMode 
                            ADD is_current BIT DEFAULT 1
                        """))
                        conn.commit()

                        conn.execute(text("""
                            UPDATE DimTransportMode 
                            SET is_current = 1, effective_date = GETDATE() 
                            WHERE is_current IS NULL
                        """))
                        conn.commit()
                        print("  SCD kolommen toegevoegd aan DimTransportMode")
                    except Exception as e2:
                        print(f"  Kon SCD kolommen niet toevoegen: {e2}")
                df_existing = pd.read_sql("SELECT * FROM DimTransportMode WHERE is_current = 1", engine)
        except Exception:
            df_existing = pd.DataFrame()

    if df_existing.empty:
        # Eerste keer vullen
        #df_new['transport_mode_key'] = range(1, len(df_new) + 1) # Wordt automatisch in de SQL server aangepast
        df_new['effective_date'] = vandaag
        df_new['end_date'] = None
        df_new['is_current'] = True
        try:
            df_new.to_sql('DimTransportMode', engine, if_exists='append', index=False)
            print(f"  Gelukt! {len(df_new)} vervoermiddelen toegevoegd (eerste keer)")
        except Exception as e:
            print(f"  Fout: {e}")
        return

    rows_to_close = []
    rows_to_insert = []

    for _, new_row in df_new.iterrows():
        name = new_row['transport_mode_name']
        new_emission = new_row['emission_of_co2_per_km']

        match = df_existing[df_existing['transport_mode_name'] == name]

        if match.empty:
            # Nieuw vervoermiddel
            rows_to_insert.append({
                'transport_mode_name': name,
                'emission_of_co2_per_km': new_emission,
                'effective_date': vandaag,
                'end_date': None,
                'is_current': True
            })
            print(f"    NIEUW: {name} (uitstoot: {new_emission})")
        else:
            existing_emission = match.iloc[0]['emission_of_co2_per_km']
            existing_key = match.iloc[0]['transport_mode_key']

            if abs(existing_emission - new_emission) > 0.0001:
                # Uitstoot gewijzigd: sluit oud af, maak nieuw aan
                rows_to_close.append(int(existing_key))
                rows_to_insert.append({
                    'transport_mode_name': name,
                    'emission_of_co2_per_km': new_emission,
                    'effective_date': vandaag,
                    'end_date': None,
                    'is_current': True
                })
                print(f"    GEWIJZIGD: {name} ({existing_emission} -> {new_emission})")

    # Sluit oude rijen af
    if rows_to_close:
        with engine.connect() as conn:
            for key in rows_to_close:
                conn.execute(text(
                    "UPDATE DimTransportMode SET is_current = 0, end_date = :end_date "
                    "WHERE transport_mode_key = :key"
                ), {'end_date': vandaag, 'key': key})
            conn.commit()
            print(f"  {len(rows_to_close)} oude records afgesloten")
    
    # Voeg nieuwe rijen toe
    if rows_to_insert:
        df_insert = pd.DataFrame(rows_to_insert)
        try:
            df_insert.to_sql('DimTransportMode', engine, if_exists='append', index=False)
            print(f"  Gelukt! {len(df_insert)} nieuwe/gewijzigde vervoermiddelen toegevoegd")
        except Exception as e:
            print(f"  Fout bij toevoegen: {e}")
    else:
        print("  Geen wijzigingen in vervoermiddelen")

def update_DimDate(engine):
    try:
        with engine.connect() as conn:

            # truncate table and run procedure
            conn.execute(text("EXEC Populate_DimDate"))
            print("DimDate succesvol opgevult")

            conn.commit()

    except Exception as e:
        print(f"Fout bij wegschrijven DimDate: {e}")

def update_DimTime(engine): 
    try:
        with engine.connect() as conn:

            # truncate table and run procedure
            conn.execute(text("EXEC Populate_DimTime"))
            print("DimTime succesvol opgevult")

            conn.commit()

    except Exception as e:
        print(f"Fout bij wegschrijven DimDate: {e}")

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

def update_FactMeteo(engine):
    
    bestand = 'data/aws_1day.csv'
    if not os.path.exists(bestand):
        print("  Geen nieuwe weerdata CSV bestand gevonden")
        return

    print(f"  Bestand gevonden: {os.path.basename(bestand)}")
    df_new = pd.read_csv(bestand, sep=',')
    print(f"  {len(df_new)} nieuwe metingen ingelezen uit CSV")

    # Verwijder onnodige kolommen
    df_new = df_new.drop(['FID', 'the_geom', 'qc_flags'], axis=1, errors='ignore')

    # Haal weerstations op voor foreign key check
    try:
        df_weerstations = pd.read_sql(
            "SELECT WeatherStationKey, WeatherStationID, Name FROM DimWeatherStation", 
            engine
        )
        print(f"  {len(df_weerstations)} weerstations gevonden in DWH")
    except Exception as e:
        print(f"  Fout bij ophalen weerstations: {e}")
        return

    # Haal DimDate en DimTime op
    try:
        df_date = pd.read_sql("SELECT date_key FROM DimDate", engine)
        df_time = pd.read_sql("SELECT time_key FROM DimTime", engine)
    except Exception as e:
        print(f"  Fout bij ophalen DimDate/DimTime: {e}")
        return

    # Controleer op kolom 'code'
    if "code" not in df_new.columns:
        print("  Kolom 'code' niet gevonden in CSV!")
        return

    # Voeg WeatherStationKey toe via merge op station code
    df_new["code"] = df_new["code"].astype(str)
    df_weerstations["WeatherStationID"] = df_weerstations["WeatherStationID"].astype(str)
    
    df_new = df_new.merge(
        df_weerstations,
        how="inner",
        left_on="code",
        right_on="WeatherStationID"
    )
    print(f"  {len(df_new)} rijen na merge met DimWeatherStation")

    if len(df_new) == 0:
        print("  Geen matches met weerstations!")
        return

    # Controleer op kolom 'timestamp'
    if "timestamp" not in df_new.columns:
        print("  Kolom 'timestamp' niet gevonden in CSV!")
        return

    # Maak DateKey van timestamp
    df_new["timestamp"] = df_new["timestamp"].astype(str)
    df_new["DateKey"] = (
        df_new["timestamp"].str[0:4] +
        df_new["timestamp"].str[5:7] +
        df_new["timestamp"].str[8:10]
    )
    df_new["DateKey"] = pd.to_numeric(df_new["DateKey"], errors="coerce")
    df_new = df_new.dropna(subset=["DateKey"])
    df_new["DateKey"] = df_new["DateKey"].astype(int)

    heeft_tijd = False
    try:
        # Check of er een niet-00:00 tijd in zit
        df_new["TimeKey_raw"] = (
            df_new["timestamp"].str[11:13] +
            df_new["timestamp"].str[14:16] +
            df_new["timestamp"].str[17:19]
        )
        df_new["TimeKey_raw"] = pd.to_numeric(df_new["TimeKey_raw"], errors="coerce")
        
        # Kijk of er tijden zijn die niet 0 zijn
        if df_new["TimeKey_raw"].notna().any() and (df_new["TimeKey_raw"] != 0).any():
            heeft_tijd = True
            df_new["TimeKey"] = df_new["TimeKey_raw"]
            print("  Tijdinformatie gedetecteerd in data")
        else:
            print("  Geen bruikbare tijdinformatie (alleen 00:00), gebruik default tijd")
    except Exception:
        # Geen tijdinformatie beschikbaar
        heeft_tijd = False
        print("  Geen tijdinformatie in timestamp, gebruik default tijd")

    # Filter toekomstige datums
    vandaag = int(datetime.datetime.today().strftime('%Y%m%d'))
    voor_filter = len(df_new)
    df_new = df_new[df_new["DateKey"] <= vandaag]
    print(f"  {voor_filter - len(df_new)} metingen verwijderd (toekomstige datums)")

    # Filter op geldige datum
    df_new = df_new[df_new["DateKey"].isin(df_date["date_key"])]
    print(f"  {len(df_new)} rijen na filter op geldige datum")

    if len(df_new) == 0:
        print("  Geen geldige meteorijen na filter")
        return

    if heeft_tijd:
        # Filter op geldige tijd
        df_new = df_new[df_new["TimeKey"].isin(df_time["time_key"])]
        print(f"  {len(df_new)} rijen na filter op geldige tijd")
        
        if len(df_new) == 0:
            print("  Geen geldige meteorijen na tijdfilter")
            return
        
        # Aggregatie naar dag-niveau (als er meerdere metingen per dag zijn)
        dag_kolommen = ['WeatherStationKey', 'Name', 'DateKey']
        meet_kolommen = [col for col in df_new.columns if col not in dag_kolommen + ['timestamp', 'code', 'WeatherStationID', 'TimeKey_raw', 'TimeKey']]
        
        # Controleer of er meerdere metingen per dag zijn
        dag_telling = df_new.groupby(dag_kolommen).size()
        if (dag_telling > 1).any():
            print("  Meerdere metingen per dag gedetecteerd, aggregeren naar dag-niveau")
            agg_map = {col: 'first' for col in meet_kolommen if col in df_new.columns}
            df_new = df_new.groupby(dag_kolommen, as_index=False).agg(agg_map)
            
            # Bepaal meest voorkomende TimeKey per station
            df_time_mode = (
                df_new.groupby(["WeatherStationKey", "TimeKey"])
                .size()
                .reset_index(name="cnt")
                .sort_values(["WeatherStationKey", "cnt", "TimeKey"], ascending=[True, False, True])
                .drop_duplicates(subset=["WeatherStationKey"])
                [["WeatherStationKey", "TimeKey"]]
                .rename(columns={"TimeKey": "DefaultTimeKey"})
            )
            df_new = df_new.merge(df_time_mode, how="left", on="WeatherStationKey")
            df_new["TimeKey"] = df_new["DefaultTimeKey"].fillna(df_new["TimeKey"])
            df_new = df_new.drop(columns=["DefaultTimeKey"], errors="ignore")
    else:
        # Geen tijdinformatie: gebruik vaste default tijd
        default_time_key = df_time["time_key"].min() if not df_time.empty else 0
        df_new["TimeKey"] = default_time_key
        print(f"  Gebruik vaste TimeKey: {default_time_key}")

    # Haal bestaande data op om dubbels te voorkomen
    try:
        df_bestaand = pd.read_sql("SELECT DateKey, WeatherStationKey FROM FactMeteo", engine)
        print(f"  {len(df_bestaand)} bestaande metingen in DWH")
        bestaande_combinaties = set(zip(df_bestaand['DateKey'], df_bestaand['WeatherStationKey']))
    except Exception as e:
        print(f"  Fout bij ophalen bestaande data: {e}")
        bestaande_combinaties = set()

    # Verwijder dubbels (bestaande combinaties)
    voor_filter = len(df_new)
    df_new['combinatie'] = list(zip(df_new['DateKey'], df_new['WeatherStationKey']))
    df_new = df_new[~df_new['combinatie'].isin(bestaande_combinaties)]
    df_new = df_new.drop('combinatie', axis=1)
    print(f"  {voor_filter - len(df_new)} dubbele metingen verwijderd")

    # Verwijder ook dubbels binnen de nieuwe data zelf
    voor_filter = len(df_new)
    df_new = df_new.drop_duplicates(subset=['DateKey', 'WeatherStationKey'])
    print(f"  {voor_filter - len(df_new)} dubbele metingen binnen nieuwe data verwijderd")

    if len(df_new) == 0:
        print("  Geen nieuwe metingen om toe te voegen")
        return

    # Hernoem meetwaarden naar database kolomnamen
    rename_map = {
        "precip_quantity": "PrecipQuantity",
        "temp_avg": "TempAvg",
        "temp_max": "TempMax",
        "temp_min": "TempMin",
        "temp_grass_pt100_avg": "TempGrassPt100Avg",
        "temp_soil_avg": "TempSoilAvg",
        "temp_soil_avg_5cm": "TempSoilAvg5cm",
        "temp_soil_avg_10cm": "TempSoilAvg10cm",
        "temp_soil_avg_20cm": "TempSoilAvg20cm",
        "temp_soil_avg_50cm": "TempSoilAvg50cm",
        "wind_speed_10m": "WindSpeed10m",
        "wind_speed_avg_30m": "WindSpeedAvg30m",
        "wind_gusts_speed": "WindGustsSpeed",
        "humidity_rel_shelter_avg": "HumidityRelShelterAvg",
        "pressure": "Pressure",
        "sun_duration": "SunDuration",
        "short_wave_from_sky_avg": "ShortWaveFromSkyAvg",
        "sun_int_avg": "SunIntAvg"
    }
    
    # Alleen kolommen hernoemen die bestaan
    for oud, nieuw in rename_map.items():
        if oud in df_new.columns:
            df_new = df_new.rename(columns={oud: nieuw})

    # Finale dataframe voor database
    df_final = pd.DataFrame({
        "DateKey": df_new["DateKey"].astype(int),
        "TimeKey": df_new["TimeKey"].astype(int),
        "WeatherStationKey": df_new["WeatherStationKey"].astype(int),
        "PrecipQuantity": df_new.get("PrecipQuantity"),
        "TempAvg": df_new.get("TempAvg"),
        "TempMax": df_new.get("TempMax"),
        "TempMin": df_new.get("TempMin"),
        "TempGrassPt100Avg": df_new.get("TempGrassPt100Avg"),
        "TempSoilAvg": df_new.get("TempSoilAvg"),
        "TempSoilAvg5cm": df_new.get("TempSoilAvg5cm"),
        "TempSoilAvg10cm": df_new.get("TempSoilAvg10cm"),
        "TempSoilAvg20cm": df_new.get("TempSoilAvg20cm"),
        "TempSoilAvg50cm": df_new.get("TempSoilAvg50cm"),
        "WindSpeed10m": df_new.get("WindSpeed10m"),
        "WindSpeedAvg30m": df_new.get("WindSpeedAvg30m"),
        "WindGustsSpeed": df_new.get("WindGustsSpeed"),
        "HumidityRelShelterAvg": df_new.get("HumidityRelShelterAvg"),
        "Pressure": df_new.get("Pressure"),
        "SunDuration": df_new.get("SunDuration"),
        "ShortWaveFromSkyAvg": df_new.get("ShortWaveFromSkyAvg"),
        "SunIntAvg": df_new.get("SunIntAvg")
    })

    print(f"  Finale kolommen: {list(df_final.columns)}")
    print(f"  {len(df_final)} metingen klaar om toe te voegen")

    # Schrijf de nieuwe metingen weg naar de database
    try:
        df_final.to_sql('FactMeteo', engine, if_exists='append', index=False)
        print(f"  Gelukt! {len(df_final)} nieuwe metingen toegevoegd aan FactMeteo")
    except Exception as e:
        print(f"  Fout bij wegschrijven FactMeteo: {e}")

def update_DimBlueBikeLocation(engine):
    """Voeg nieuwe blue-bike locaties toe uit nieuw CSV bestand, met controle op dubbels."""
    
    # Zoek naar nieuwste blue-bike CSV bestand
    csv_files = glob.glob("data/bluebike_locations_*.csv")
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

def update_DimLocation_for_bluebikes(engine, df_nieuwe_locaties):
    """Hulpfunctie om nieuwe locaties voor blue-bike punten toe te voegen aan DimLocation."""
    
    # Haal bestaande locaties op
    df_existing_loc = pd.read_sql("SELECT location_key, latitude, longitude FROM DimLocation", engine)
    df_existing_loc['lat_round'] = pd.to_numeric(df_existing_loc['latitude'], errors='coerce').round(4)
    df_existing_loc['lon_round'] = pd.to_numeric(df_existing_loc['longitude'], errors='coerce').round(5)

    # Rond nieuwe locaties af op dezelfde manier
    df_nieuwe_locaties['lat_round'] = pd.to_numeric(df_nieuwe_locaties['latitude'], errors='coerce').round(4)
    df_nieuwe_locaties['lon_round'] = pd.to_numeric(df_nieuwe_locaties['longitude'], errors='coerce').round(5)

    # Zoek nieuwe locaties die nog niet in DimLocation zitten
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
            print(f"    {len(df_insert)} nieuwe locaties toegevoegd aan DimLocation voor blue-bike punten")
        except Exception as e:
            print(f"    Fout bij toevoegen locaties: {e}")

    # Geef alle locaties terug
    df_all_loc = pd.read_sql("SELECT location_key, latitude, longitude FROM DimLocation", engine)
    return df_all_loc

def update_FactBlueBikeCounts(engine):
    """Voeg nieuwe blue-bike tellingen toe met controles op dubbels, foreign keys en toekomstige datums."""
    
    # Zoek naar nieuwe blue-bike CSV bestanden
    csv_files = sorted(glob.glob("data/bluebike_locations_*.csv"))
    if not csv_files:
        print("  Geen blue bike CSV bestanden gevonden")
        return

    # Haal geldige foreign keys op
    try:
        geldige_loc = pd.read_sql("SELECT blue_bikes_location_key FROM DimBlueBikeLocation", engine)
        geldige_dates = pd.read_sql("SELECT date_key FROM DimDate", engine)
        geldige_times = pd.read_sql("SELECT time_key FROM DimTime", engine)
        print(f"  {len(geldige_loc)} geldige blue-bike locaties in DWH")
        print(f"  {len(geldige_dates)} geldige datums in DWH")
        print(f"  {len(geldige_times)} geldige tijden in DWH")
    except Exception as e:
        print(f"  Fout bij ophalen foreign keys: {e}")
        return

    # Haal bestaande tellingen op om dubbels te voorkomen
    try:
        df_bestaand = pd.read_sql(
            "SELECT blue_bikes_location_key, date_key, time_key FROM FactBlueBikeCounts", 
            engine
        )
        bestaande_combinaties = set(
            zip(df_bestaand['blue_bikes_location_key'], df_bestaand['date_key'], df_bestaand['time_key'])
        )
        print(f"  {len(df_bestaand)} bestaande tellingen in DWH")
    except Exception as e:
        print(f"  Fout bij ophalen bestaande data: {e}")
        bestaande_combinaties = set()

    vandaag = int(datetime.datetime.today().strftime('%Y%m%d'))
    dfs_nieuw = []

    for f in csv_files:
        try:
            df_temp = pd.read_csv(f)
            
            # Parse datum en tijd uit bestandsnaam: bluebike_locations_YYYYMMDD_HHMMSS.csv
            filename = os.path.basename(f).replace("bluebike_locations_", "").replace(".csv", "")
            parts = filename.split("_")
            date_key = int(parts[0])
            
            # Controleer op toekomstige datums
            if date_key > vandaag:
                print(f"  Bestand {os.path.basename(f)} overgeslagen (toekomstige datum: {date_key})")
                continue
                
            time_key = int(parts[1][:2]) * 100 + int(parts[1][2:4])
            
            df_temp['date_key'] = date_key
            df_temp['time_key'] = time_key
            dfs_nieuw.append(df_temp)
            print(f"  {len(df_temp)} rijen uit {os.path.basename(f)}")
            
        except Exception as e:
            print(f"  Fout bij inlezen {os.path.basename(f)}: {e}")

    if not dfs_nieuw:
        print("  Geen nieuwe blue-bike tellingen om te verwerken")
        return

    df = pd.concat(dfs_nieuw, ignore_index=True)
    print(f"  Totaal {len(df)} nieuwe tellingen ingelezen")

    # Filter negatieve waarden
    for col in ['blue_bikes_available', 'e_bikes_available', 'total_bikes_available']:
        if col in df.columns:
            voor_filter = len(df)
            df = df[df[col] >= 0]
            if voor_filter - len(df) > 0:
                print(f"  {voor_filter - len(df)} rijen met negatieve {col} verwijderd")

    # Filter op geldige foreign keys
    voor_filter = len(df)
    df = df[df['id'].isin(geldige_loc['blue_bikes_location_key'])]
    print(f"  {voor_filter - len(df)} rijen verwijderd (ongeldige blue-bike locatie)")

    voor_filter = len(df)
    df = df[df['date_key'].isin(geldige_dates['date_key'])]
    print(f"  {voor_filter - len(df)} rijen verwijderd (ongeldige datum)")

    voor_filter = len(df)
    df = df[df['time_key'].isin(geldige_times['time_key'])]
    print(f"  {voor_filter - len(df)} rijen verwijderd (ongeldige tijd)")

    # Verwijder dubbels op basis van bestaande combinaties
    if bestaande_combinaties:
        voor_filter = len(df)
        df['combinatie'] = list(zip(df['id'], df['date_key'], df['time_key']))
        df = df[~df['combinatie'].isin(bestaande_combinaties)]
        df = df.drop('combinatie', axis=1)
        print(f"  {voor_filter - len(df)} dubbele tellingen verwijderd")

    # Verwijder ook dubbels binnen de nieuwe data zelf
    voor_filter = len(df)
    df = df.drop_duplicates(subset=['id', 'date_key', 'time_key'])
    print(f"  {voor_filter - len(df)} dubbele tellingen binnen nieuwe data verwijderd")

    if len(df) == 0:
        print("  Geen nieuwe blue-bike tellingen om toe te voegen")
        return

    # Bouw de finale dataframe
    df_final = pd.DataFrame({
        'date_key': df['date_key'],
        'time_key': df['time_key'],
        'blue_bikes_location_key': df['id'],
        'blue_bikes_available': df['blue_bikes_available'] if 'blue_bikes_available' in df.columns else None,
        'e_bikes_available': df['e_bikes_available'] if 'e_bikes_available' in df.columns else None,
        'total_bikes_available': df['total_bikes_available'] if 'total_bikes_available' in df.columns else None,
        'bikes_in_use': df['max_capacity'] - df['blue_bikes_available']
    })

    # Schrijf weg naar database
    try:
        df_final.to_sql('FactBlueBikeCounts', engine, if_exists='append', index=False)
        print(f"  Gelukt! {len(df_final)} nieuwe blue-bike tellingen toegevoegd aan FactBlueBikeCounts")
    except Exception as e:
        print(f"  Fout bij wegschrijven FactBlueBikeCounts: {e}")

def update_DimEmployee(engine):
    
    bestanden = glob.glob("data/fietsvergoedingen_personeel_HOGENT_*.csv")
    if not bestanden:
        print("  Geen werknemersbestand gevonden")
        return

    bestand = max(bestanden, key=os.path.getctime)
    print(f"  Bestand gevonden: {os.path.basename(bestand)}")

    df_new = pd.read_csv(bestand, sep=";")
    print(f"  {len(df_new)} rijen ingelezen uit CSV")

    if "ID" not in df_new.columns:
        print("  Kolom 'ID' niet gevonden in CSV!")
        return

    # Zoek de postcode kolom
    zip_col = None
    for c in df_new.columns:
        if "postcode" in c.lower():
            zip_col = c
            break

    if zip_col is None:
        print("  Geen postcode kolom gevonden in CSV!")
        return

    def province_from_postal_code(pc):
        try:
            pc = int(pc)
        except Exception:
            return None
        if 1000 <= pc <= 1299: return "Brussel"
        if 1300 <= pc <= 1499: return "Waals-Brabant"
        if 1500 <= pc <= 1999: return "Vlaams-Brabant"
        if 2000 <= pc <= 2999: return "Antwerpen"
        if 3000 <= pc <= 3499: return "Vlaams-Brabant"
        if 3500 <= pc <= 3999: return "Limburg"
        if 4000 <= pc <= 4999: return "Luik"
        if 5000 <= pc <= 5999: return "Namen"
        if 6000 <= pc <= 6599: return "Henegouwen"
        if 6600 <= pc <= 6999: return "Luxemburg"
        if 7000 <= pc <= 7999: return "Henegouwen"
        if 8000 <= pc <= 8999: return "West-Vlaanderen"
        if 9000 <= pc <= 9999: return "Oost-Vlaanderen"
        return None

    # Bereid de nieuwe data voor
    df_new_clean = pd.DataFrame({
        "employee_id": pd.to_numeric(df_new["ID"], errors="coerce"),  # ← employee_id, niet employee_key!
        "entity": df_new["Entiteit"] if "Entiteit" in df_new.columns else None,
        "head_campus": df_new["Hoofdcampus"] if "Hoofdcampus" in df_new.columns else None,
        "zipcode": pd.to_numeric(df_new[zip_col], errors="coerce"),
    })

    df_new_clean["department_name"] = df_new_clean["entity"]
    df_new_clean["province"] = df_new_clean["zipcode"].apply(province_from_postal_code)

    # Drop rijen zonder geldige employee_id
    df_new_clean = df_new_clean.dropna(subset=["employee_id"])
    df_new_clean["employee_id"] = df_new_clean["employee_id"].astype(int)
    df_new_clean = df_new_clean[df_new_clean["employee_id"] > 0]

    # Limiteer tekstlengtes
    df_new_clean["entity"] = df_new_clean["entity"].astype(str).str[:100]
    df_new_clean["head_campus"] = df_new_clean["head_campus"].astype(str).str[:50]
    df_new_clean["department_name"] = df_new_clean["department_name"].astype(str).str[:100]

    # Verwijder duplicaten binnen de nieuwe data (op employee_id)
    df_new_clean = df_new_clean.drop_duplicates(subset=["employee_id"]).reset_index(drop=True)
    print(f"  {len(df_new_clean)} unieke werknemers in nieuwe CSV")

    # ===== STAP 1: SCD kolommen toevoegen als ze ontbreken =====
    try:
        check_cols = pd.read_sql(
            "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = 'DimEmployee'",
            engine
        )
        bestaande_kolommen = set(check_cols['COLUMN_NAME'].values)
        
        heeft_scd = 'is_current' in bestaande_kolommen
        
        if not heeft_scd:
            print("  SCD kolommen ontbreken, voeg ze toe...")
            with engine.begin() as conn:
                conn.execute(text("""
                    ALTER TABLE DimEmployee
                    ADD effective_date DATE DEFAULT GETDATE(),
                        end_date DATE NULL,
                        is_current TINYINT DEFAULT 1
                """))
                print("  SCD kolommen toegevoegd aan DimEmployee")
                
            # Update bestaande records
            vandaag = datetime.date.today()
            with engine.begin() as conn:
                conn.execute(text("""
                    UPDATE DimEmployee 
                    SET is_current = 1, effective_date = :vandaag 
                    WHERE is_current IS NULL
                """), {'vandaag': vandaag})
                print(f"  Bestaande records geüpdatet met is_current = 1")
        
        # Haal actieve records op (op basis van employee_id!)
        df_existing = pd.read_sql(
            "SELECT employee_id, entity, head_campus, zipcode, province, department_name, "
            "is_current, effective_date FROM DimEmployee WHERE is_current = 1",
            engine
        )
        print(f"  {len(df_existing)} actieve werknemers in DWH")
        
    except Exception as e:
        print(f"  Fout bij SCD kolommen: {e}")
        df_existing = pd.DataFrame()

    vandaag = datetime.date.today()

    # Als er nog geen actieve data is, gewoon alles toevoegen
    if df_existing.empty and len(df_new_clean) > 0:
        df_new_clean['effective_date'] = vandaag
        df_new_clean['end_date'] = None
        df_new_clean['is_current'] = 1
        
        # employee_key wordt NIET meestuurd
        try:
            df_new_clean.to_sql('DimEmployee', engine, if_exists='append', index=False)
            print(f"  Gelukt! {len(df_new_clean)} werknemers toegevoegd")
        except Exception as e:
            print(f"  Fout bij wegschrijven: {e}")
        return

    if df_existing.empty:
        print("  Geen actieve werknemers gevonden in DWH")
        return

    rows_to_close = []
    rows_to_insert = []

    for _, new_row in df_new_clean.iterrows():
        emp_id = new_row['employee_id']
        
        # Zoek bestaande actieve record voor deze employee_id
        match = df_existing[df_existing['employee_id'] == emp_id]
        
        if match.empty:
            # Nieuwe werknemer
            rows_to_insert.append({
                'employee_id': emp_id,
                'entity': new_row['entity'],
                'head_campus': new_row['head_campus'],
                'zipcode': new_row['zipcode'],
                'province': new_row['province'],
                'department_name': new_row['department_name'],
                'effective_date': vandaag,
                'end_date': None,
                'is_current': 1
            })
            print(f"    NIEUW: werknemer {emp_id}")
        else:
            # Bestaande werknemer: check op wijzigingen
            existing = match.iloc[0]
            
            wijzigingen = []
            if existing['entity'] != new_row['entity']:
                wijzigingen.append(f"entity: {existing['entity']} -> {new_row['entity']}")
            if existing['head_campus'] != new_row['head_campus']:
                wijzigingen.append(f"campus: {existing['head_campus']} -> {new_row['head_campus']}")
            if existing['zipcode'] != new_row['zipcode']:
                wijzigingen.append(f"postcode: {existing['zipcode']} -> {new_row['zipcode']}")
            if existing['province'] != new_row['province']:
                wijzigingen.append(f"provincie: {existing['province']} -> {new_row['province']}")
            
            if wijzigingen:
                # Wijziging: sluit oud af, maak nieuw aan
                rows_to_close.append(int(existing['employee_id']))  # Op employee_id, niet key!
                rows_to_insert.append({
                    'employee_id': emp_id,  # Zelfde employee_id behouden
                    'entity': new_row['entity'],
                    'head_campus': new_row['head_campus'],
                    'zipcode': new_row['zipcode'],
                    'province': new_row['province'],
                    'department_name': new_row['department_name'],
                    'effective_date': vandaag,
                    'end_date': None,
                    'is_current': 1
                })
                print(f"    GEWIJZIGD: werknemer {emp_id} ({', '.join(wijzigingen)})")

    # Sluit oude records af (op employee_id)
    if rows_to_close:
        with engine.begin() as conn:
            for emp_id in rows_to_close:
                conn.execute(text("""
                    UPDATE DimEmployee 
                    SET is_current = 0, end_date = :end_date 
                    WHERE employee_id = :emp_id AND is_current = 1
                """), {'end_date': vandaag, 'emp_id': emp_id})
            conn.commit()
            print(f"  {len(rows_to_close)} oude werknemers records afgesloten")

    # Voeg nieuwe records toe (zonder employee_key!)
    if rows_to_insert:
        df_insert = pd.DataFrame(rows_to_insert)
        try:
            df_insert.to_sql('DimEmployee', engine, if_exists='append', index=False)
            print(f"  Gelukt! {len(df_insert)} nieuwe/gewijzigde werknemers toegevoegd")
        except Exception as e:
            print(f"  Fout bij toevoegen: {e}")
    else:
        print("  Geen wijzigingen in werknemersgegevens")
        
def update_FactDepartmentHeadcount(engine):
    """Vul FactDepartmentHeadcount met headcount per department per maand."""
    mogelijke_bestanden = glob.glob("data/*Aantallen_per_Entiteit*")
    if not mogelijke_bestanden:
        print("Geen headcount bestand gevonden")
        return

    bestand = mogelijke_bestanden[0]
    print(f"Bestand gevonden: {os.path.basename(bestand)}")

    try:
        df = pd.read_excel(bestand)
    except Exception:
        df = pd.read_csv(bestand, sep=';')

    print(f"{len(df)} rijen ingelezen, kolommen: {list(df.columns)}")

    # Dimensie tabellen ophalen
    df_dep = pd.read_sql("SELECT department_key, entity FROM DimDepartment", engine)
    df_date = pd.read_sql("SELECT date_key, year, month FROM DimDate", engine)
    df_existing_headcounts = pd.read_sql("SELECT date_key, department_key FROM FactDepartmentHeadcount", engine)

    # Zoek de juiste kolommen in het bronbestand
    jaar_col = None
    maand_col = None
    entiteit_col = None
    aantal_col = None

    for col in df.columns:
        col_lower = col.lower()
        if col_lower in ('jaar', 'year'):
            jaar_col = col
        elif col_lower in ('maand', 'month'):
            maand_col = col
        elif col_lower in ('entiteit', 'entity'):
            entiteit_col = col
        elif col_lower in ('aantal', 'count'):
            aantal_col = col

    if not all([jaar_col, maand_col, entiteit_col, aantal_col]):
        print(f"Niet alle kolommen gevonden. Gevonden: jaar={jaar_col}, maand={maand_col}, entiteit={entiteit_col}, aantal={aantal_col}")
        return

    # Merge met departmenten
    df = df.merge(df_dep, how='inner', left_on=entiteit_col, right_on='entity')

    # We nemen de eerste dag van de maand als date_key
    # Eerst: maak unieke date_keys per jaar/maand (neem de eerste)
    df_date_first = df_date.groupby(['year', 'month'])['date_key'].first().reset_index()
    df = df.merge(df_date_first, how='inner', left_on=[jaar_col, maand_col], right_on=['year', 'month'])

    df_final = pd.DataFrame({
        'date_key': df['date_key'],
        'department_key': df['department_key'],
        'count': df[aantal_col]
    })

    # Dedupliceer
    df_final = df_final.drop_duplicates(subset=['date_key', 'department_key']).reset_index(drop=True)

    # Drop duplicaten die al in de databank zitten
    df_final = df_final.merge(
        df_existing_headcounts,
        on=['date_key', 'department_key'],
        how='left',
        indicator=True
    )

    # Bewaar alleen rijen die NIET in bestaande data zijn gevonden
    df_final = df_final[df_final['_merge'] == 'left_only']

    # Drop helper kolom
    df_final = df_final.drop(columns=['_merge'])

    try:
        if not df_final.empty:
            df_final.to_sql('FactDepartmentHeadcount', engine, if_exists='append', index=False)
            print(f"Gelukt! {len(df_final)} records toegevoegd aan FactDepartmentHeadcount")
        else:
            print(f"Geen nieuwe data gevonden in {os.path.basename(bestand)}")
    except Exception as e:
        print(f"Fout bij wegschrijven FactDepartmentHeadcount: {e}")

# nog aanpassen werkt nog niet krijg leeg tabel
def update_FactBikeKilometersEmployees(engine):
    try:
        folder = Path("data-fietsvergoedingen/output_CSV")

        with engine.begin() as conn:

            # --- Load dimension tables once ---
            departments = {
                row.entity: row.department_key
                for row in conn.execute(text("SELECT department_key, entity FROM DimDepartment"))
            }

            locations = {
                row.municipality: row.location_key
                for row in conn.execute(text("SELECT location_key, UPPER(municipality) as municipality FROM DimLocation"))
            }

            transport_mode_key = conn.execute(
                text("""
                    SELECT TOP 1 transport_mode_key
                    FROM DimTransportMode
                    WHERE transport_mode_name = 'Fiets'
                """)
            ).scalar()

            employees = {
                row.employee_id: row.employee_key
                for row in conn.execute(text("SELECT employee_key, employee_id from DimEmployee"))
            }

            rows_to_insert = []

            # --- Process CSV files ---
            for path in folder.rglob("*.csv"):
                print(f"CSV {path} gevonden.")

                try:
                    df = pd.read_csv(path)

                    total_distance = 0

                    for _, row in df.iterrows():
                        total_distance += int(float(row["Afstand"]))

                    for _, row in df.iterrows():

                        employee_key = employees.get(int(row["PersoneelsID"]))
                        entity = row["Entiteit"]
                        municipality = row["Vertrekplaats"]
                        date = row["Datum"]
                        distance = int(float(row["Afstand"]))

                        date_key = int(pd.to_datetime(date).strftime("%Y%m%d"))

                        department_key = departments.get(entity)
                        location_key = locations.get(str(municipality).upper())

                        if department_key is None:
                            print(f"Geen department gevonden voor enteit: '{entity}'")

                        if location_key is None:
                            print(f"Geen locatie gevonden voor gemeente: '{municipality}'")

                        if all([ # checkt dat geen enkele waarde leeg is
                            employee_key,
                            department_key,
                            date_key,
                            location_key,
                            transport_mode_key,
                            distance,
                            total_distance
                        ]):
                            rows_to_insert.append({
                                "employee_key": employee_key,
                                "department_key": department_key,
                                "date_key": date_key,
                                "location_key": location_key,
                                "transport_mode_key": transport_mode_key,
                                "kilometers": distance,
                                "total_kilometers": total_distance
                            })
                        else:
                            print(f"employee_key: {employee_key}")
                            print(f"department_key: {department_key}")
                            print(f"date_key: {date_key}")
                            print(f"location_key: {location_key}")
                            print(f"transport_mode_key: {transport_mode_key}")
                            print(f"kilometers: {distance}")
                            print(f"total_kilometers: {total_distance}\n")
                except Exception as e:
                    print(f"Kon CSV bestand niet inlezen; overgeslaan.")
            
            print("Total rows:", len(rows_to_insert))

            # --- Bulk insert ---
            if len(rows_to_insert) > 0:
                conn.execute(
                    text("""
                        IF NOT EXISTS (
                            SELECT 1 FROM FactBikeKilometersEmployees
                            WHERE employee_key = :employee_key
                            AND date_key = :date_key
                        )
                        BEGIN
                            INSERT INTO FactBikeKilometersEmployees
                            (employee_key, department_key, date_key, location_key, transport_mode_key, kilometers, total_kilometers)
                            VALUES (
                                :employee_key,
                                :department_key,
                                :date_key,
                                :location_key,
                                :transport_mode_key,
                                :kilometers,
                                :total_kilometers
                            )
                        END
                    """),
                    rows_to_insert
                )
                print("FactBikeKilometersEmployees succesvol opgevuld.")
            else:
                print("Er is geen nieuwe data om toe te voegen.")
    except Exception as e:
        print(e)


# ===================== PIPELINE =====================

# gebruikt om incrementeel aan te vullen
def run_incremental_pipeline():
    engine = get_engine()
    print("=" * 60)
    print("DWH INCREMENTEEL AANVULLEN - START")
    print(f"Datum: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    # Stap 1: Dimensie tabellen
    print("\n--- Stap 1: DimDate ---")
    update_DimDate(engine)

    print("\n--- Stap 2: DimTime ---")
    update_DimTime(engine)

    print("\n--- Stap 3: DimTransportMode (SCD Type 2) ---")
    update_DimTransportMode_SCD(engine)

    print("\n--- Stap 4: DimWeatherStation ---")
    update_DimWeatherStation(engine)

    print("\n--- Stap 5: DimEmployee ---")
    update_DimEmployee(engine)

    print("\n--- Stap 6: DimBlueBikeLocation ---")
    update_DimBlueBikeLocation(engine)

    print("\n--- Stap 7: DimCountingPoint (+ DimLocation) ---")
    update_DimCountingPoint(engine)

    # Stap 2: Feit tabellen
    print("\n--- Stap 8: FactMeteo ---")
    update_FactMeteo(engine)

    print("\n--- Stap 9: FactDepartmentHeadcount ---")
    update_FactDepartmentHeadcount(engine)

    print("\n--- Stap 10: FactBlueBikeCounts ---")
    update_FactBlueBikeCounts(engine)

    print("\n--- Stap 11: FactBikeKilometersEmployees ---")
    update_FactBikeKilometersEmployees(engine)

    print("\n--- Stap 12: FactCountings ---")
    update_FactCountings(engine)

    print("\n--- Stap 13: FactMobilityStudents ---")
    update_FactMobilityStudents(engine)

    print("\n--- Stap 14: FactStudentTransportMode ---")
    update_FactStudentTransportMode(engine)

    print("\n" + "=" * 60)
    print("DWH INCREMENTEEL AANVULLEN - VOLTOOID")
    print(f"Datum: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)


def main():
    run_incremental_pipeline()


if __name__ == "__main__":
    main()