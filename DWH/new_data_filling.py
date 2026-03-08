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



def get_existing_keys(engine, table, key_column):
    """Haal bestaande keys op uit een tabel."""
    try:
        df = pd.read_sql(f"SELECT [{key_column}] FROM [{table}]", engine)
        return set(df[key_column].tolist())
    except Exception:
        return set()


def get_next_key(engine, table, key_column):
    """Haal de volgende beschikbare key op."""
    try:
        result = pd.read_sql(f"SELECT ISNULL(MAX([{key_column}]), 0) AS max_key FROM [{table}]", engine)
        return int(result['max_key'].iloc[0]) + 1
    except Exception:
        return 1



def update_DimLocation_for_counting_points(engine, df_telpalen):
    """Ik voeg nieuwe locaties toe aan DimLocation voor telpalen met een onbekende locatie."""
    df_existing_loc = pd.read_sql("SELECT location_key, latitude, longitude FROM DimLocation", engine)
    df_existing_loc['lat_round'] = df_existing_loc['latitude'].round(6)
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

    df = pd.read_csv(bestand, sep=',')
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

# bij nieuwe data of gewijzigde uitstoot: nieuwe rij in DimTransportMode,
#  oude rij blijft maar wordt afgesloten met end_date en is_current = 0
def update_DimTransportMode_SCD(engine):
    """Ik pas Slowly Changing Dimension Type 2 toe: oude data blijft, gewijzigde uitstoot krijgt een nieuwe rij."""
    bestand = "data/uitstoot_in_kg_CO2_per_km"
    if not os.path.exists(bestand):
        print(f"  Bestand niet gevonden: {bestand}")
        return

    df_new = pd.read_csv(bestand, sep=';')

    uitstoot_col = None
    for col in df_new.columns:
        if col != 'Transportmiddel':
            uitstoot_col = col
            break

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
                        conn.execute(text(
                            "ALTER TABLE DimTransportMode ADD "
                            "effective_date DATE DEFAULT GETDATE(), "
                            "end_date DATE NULL, "
                            "is_current BIT DEFAULT 1"
                        ))
                        conn.commit()
                        conn.execute(text(
                            f"UPDATE DimTransportMode SET is_current = 1, "
                            f"effective_date = '{vandaag}' WHERE is_current IS NULL"
                        ))
                        conn.commit()
                        print("  SCD kolommen toegevoegd aan DimTransportMode")
                    except Exception as e2:
                        print(f"  Kon SCD kolommen niet toevoegen: {e2}")
                df_existing = pd.read_sql("SELECT * FROM DimTransportMode WHERE is_current = 1", engine)
        except Exception:
            df_existing = pd.DataFrame()

    if df_existing.empty:
        # Eerste keer vullen
        df_new['transport_mode_key'] = range(1, len(df_new) + 1)
        df_new['effective_date'] = vandaag
        df_new['end_date'] = None
        df_new['is_current'] = True
        try:
            df_new.to_sql('DimTransportMode', engine, if_exists='append', index=False)
            print(f"  Gelukt! {len(df_new)} vervoermiddelen toegevoegd (eerste keer)")
        except Exception as e:
            print(f"  Fout: {e}")
        return

    next_key = get_next_key(engine, 'DimTransportMode', 'transport_mode_key')
    rows_to_close = []
    rows_to_insert = []

    for _, new_row in df_new.iterrows():
        name = new_row['transport_mode_name']
        new_emission = new_row['emission_of_co2_per_km']

        match = df_existing[df_existing['transport_mode_name'] == name]

        if match.empty:
            # Nieuw vervoermiddel
            rows_to_insert.append({
                'transport_mode_key': next_key,
                'transport_mode_name': name,
                'emission_of_co2_per_km': new_emission,
                'effective_date': vandaag,
                'end_date': None,
                'is_current': True
            })
            next_key += 1
            print(f"    NIEUW: {name} (uitstoot: {new_emission})")
        else:
            existing_emission = match.iloc[0]['emission_of_co2_per_km']
            existing_key = match.iloc[0]['transport_mode_key']

            if abs(existing_emission - new_emission) > 0.0001:
                # Uitstoot gewijzigd: sluit oud af, maak nieuw aan
                rows_to_close.append(int(existing_key))
                rows_to_insert.append({
                    'transport_mode_key': next_key,
                    'transport_mode_name': name,
                    'emission_of_co2_per_km': new_emission,
                    'effective_date': vandaag,
                    'end_date': None,
                    'is_current': True
                })
                next_key += 1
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


# nog aanpassen werkt nog niet krijg leeg tabel
def update_DimDate(engine):
    pass

# nog aanpassen werkt nog niet krijg leeg tabel
def update_DimTime(engine): 
    pass

# nog aanpassen werkt nog niet krijg leeg tabel
def update_DimWeatherStation(engine):
    pass

# nog aanpassen werkt nog niet krijg leeg tabel
def update_FactMeteo(engine): 
    pass

# nog aanpassen werkt nog niet krijg leeg tabel
def update_DimBlueBikeLocation(engine):
    pass

# nog aanpassen werkt nog niet krijg leeg tabel
def update_FactBlueBikeCounts(engine): 
    pass

# nog aanpassen werkt nog niet krijg leeg tabel
def update_DimDepartment(engine): 
    pass

# nog aanpassen werkt nog niet krijg leeg tabel
def update_DimEmployee(engine):
    folder = Path('data-fietsvergoedingen/output_CSV')

    with engine.begin() as conn:   # handles commit automatically

        for path in folder.rglob("*.csv"):
            df = pd.read_csv(path)

            rows = []

            for _, row in df.iterrows():
                rows.append({
                    "employee_key": int(row["PersoneelsID"]),
                    "entity": row["Entiteit"]
                })

            conn.execute(
                text("""
                    INSERT IGNORE INTO DimEmployee (employee_key, entity)
                    VALUES (:employee_key, :entity)
                """),
                rows
            )

# nog aanpassen werkt nog niet krijg leeg tabel
def update_FactDepartmentHeadCount(engine):
    pass

# nog aanpassen werkt nog niet krijg leeg tabel
def update_FactBikeKilometersEmployee(engine):

    folder = Path("data-fietsvergoedingen/output_CSV")

    with engine.begin() as conn:

        # --- Load dimension tables once ---
        departements = {
            row.entity: row.departement_key
            for row in conn.execute(text("SELECT departement_key, entity FROM DimDepartement"))
        }

        locations = {
            row.municipality: row.location_key
            for row in conn.execute(text("SELECT location_key, municipality FROM DimLocation"))
        }

        transport_mode_key = conn.execute(
            text("""
                SELECT transport_mode_key
                FROM DimTransportMode
                WHERE transport_mode_name = 'bike'
                LIMIT 1
            """)
        ).scalar()

        rows_to_insert = []

        # --- Process CSV files ---
        for path in folder.rglob("*.csv"):
            df = pd.read_csv(path)

            for _, row in df.iterrows():

                employee_key = int(row["PersoneelsID"])
                entity = row["Entiteit"]
                municipality = row["Vertrekplaats"]
                date = row["Datum"]
                distance = int(float(row["Afstand"]))

                date_key = int(date.replace("-", ""))

                departement_key = departements.get(entity)
                location_key = locations.get(municipality)

                if departement_key is None or location_key is None:
                    continue

                rows_to_insert.append({
                    "employee_key": employee_key,
                    "departement_key": departement_key,
                    "date_key": date_key,
                    "location_key": location_key,
                    "transport_mode_key": transport_mode_key,
                    "total_kilometers": distance
                })

        # --- Bulk insert ---
        conn.execute(
            text("""
                INSERT IGNORE INTO FactBikeKilometersEmployee
                (employee_key, departement_key, date_key, location_key, transport_mode_key, total_kilometers)
                VALUES (
                    :employee_key,
                    :departement_key,
                    :date_key,
                    :location_key,
                    :transport_mode_key,
                    :total_kilometers
                )
            """),
            rows_to_insert
        )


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

    print("\n--- Stap 5: DimDepartement ---")
    update_DimDepartment(engine)

    print("\n--- Stap 6: DimEmployee ---")
    update_DimEmployee(engine)

    print("\n--- Stap 7: DimBlueBikeLocation ---")
    update_DimBlueBikeLocation(engine)

    print("\n--- Stap 8: DimCountingPoint (+ DimLocation) ---")
    update_DimCountingPoint(engine)

    # Stap 2: Feit tabellen
    print("\n--- Stap 9: FactMeteo ---")
    update_FactMeteo(engine)

    print("\n--- Stap 10: FactDepartementHeadCount ---")
    update_FactDepartmentHeadCount(engine)

    print("\n--- Stap 11: FactBlueBikeCounts ---")
    update_FactBlueBikeCounts(engine)

    print("\n--- Stap 12: FactBikeKilometersEmployee ---")
    update_FactBikeKilometersEmployee(engine)

    print("\n--- Stap 13: FactCountings ---")
    update_FactCountings(engine)

    print("\n--- Stap 14: FactMobilityStudents ---")
    update_FactMobilityStudents(engine)

    print("\n--- Stap 15: FactStudentTransportMode ---")
    update_FactStudentTransportMode(engine)

    print("\n" + "=" * 60)
    print("DWH INCREMENTEEL AANVULLEN - VOLTOOID")
    print(f"Datum: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)


def main():
    run_incremental_pipeline()


if __name__ == "__main__":
    main()