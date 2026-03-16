import datetime
import pandas as pd
import glob
import os
import json             
from sqlalchemy import create_engine, text

def get_engine():
    with open('DWH/connection_string.json', 'r') as file:
        data = json.load(file)
    return create_engine(data["connection_string"])

# ===================== DIM TABLES =====================

# engine is een connectie naar de db
def fill_DimDate(engine):
    try: 
        with engine.connect() as conn:

            # drop procedure first om zeker te zijn dat we de nieuwste versie gebruiken en errors voorkomen
            conn.execute(text("DROP PROCEDURE IF EXISTS Populate_DimDate"))
            print("Procedure Populate_DimDate() succesvol gedropt")


            # read and create procedure using with makes sure the file is properly closed after reading
            with open("DWH/DimDate_Procedure.sql", "r", encoding="utf-8") as file:
                procedure_sql = file.read()

            conn.execute(text(procedure_sql))
            print("Procedure Populate_DimDate() succesvol aangemaakt")

            # run procedure using exec
            conn.execute(text("EXEC Populate_DimDate()"))
            print("DimDate succesvol opgevult")

            # save changes to the database
            conn.commit()

    except Exception as e:
        print(f"Fout bij wegschrijven DimDate: {e}")


def fill_DimTime(engine):
    try:
        with engine.connect() as conn:

            # drop procedure first
            conn.execute(text("DROP PROCEDURE IF EXISTS Populate_DimTime"))
            print("Procedure Populate_DimTime() succesvol gedropt")

            # read and create procedure
            with open("DWH/DimTime_Procedure.sql", "r", encoding="utf-8") as file:
                procedure_sql = file.read()

            conn.execute(text(procedure_sql))
            print("Procedure Populate_DimTime() succesvol aangemaakt")

            # run procedure
            conn.execute(text("EXEC Populate_DimTime()"))
            print("DimTime succesvol opgevult")

            conn.commit()

    except Exception as e:
        print(f"Fout bij wegschrijven DimDate: {e}")


def fill_DimLocation(engine):
    """
    Vul DimLocation met unieke locaties uit alle bronbestanden:
    - aws_station.csv (weerstations)
    - bluebike_locations_*.csv (blue bike locaties)
    - telpalen_loc.csv (telpalen)
    """
    all_locations = []

       # 1. Weerstations
    bestand = "data/aws_station.csv"
    if os.path.exists(bestand):
        df = pd.read_csv(bestand)
        # Parse latitude en longitude uit the_geom kolom: "POINT (lat lon)"
        if 'the_geom' in df.columns and 'Latitude' not in df.columns:
            coords = df['the_geom'].str.extract(r'POINT\s*\(\s*([^\s]+)\s+([^\s\)]+)\s*\)')
            df['Latitude'] = coords[0].astype(float)
            df['Longitude'] = coords[1].astype(float)
        if 'Latitude' in df.columns and 'Longitude' in df.columns:
            loc = df[['Latitude', 'Longitude']].copy()
            loc = loc.rename(columns={'Latitude': 'latitude', 'Longitude': 'longitude'})
            loc['postal_code'] = df['postcode']
            loc['municipality'] = df['gemeente']
            loc['main_municipality'] = df['gemeente']
            loc['province'] = df['provincie']
            all_locations.append(loc)
            print(f"  - {len(loc)} locaties uit aws_station.csv")

    # 2. Blue bike locaties
    csv_files = glob.glob("data/bluebike_locations_*.csv")
    for f in csv_files:
        df = pd.read_csv(f)
        if 'latitude' in df.columns and 'longitude' in df.columns:
            loc = df[['latitude', 'longitude']].copy()
            loc['postal_code'] = None
            loc['municipality'] = None
            loc['main_municipality'] = None
            loc['province'] = None
            all_locations.append(loc)
            print(f"  - {len(loc)} locaties uit {os.path.basename(f)}")

    # 3. Telpalen
    bestand = "data/telpalen_loc.csv"
    if os.path.exists(bestand):
        df = pd.read_csv(bestand, sep=';')
        col_mapping = {}
        for col in df.columns:
            if col.lower() == 'latitude':
                col_mapping[col] = 'latitude'
            elif col.lower() == 'longitude':
                col_mapping[col] = 'longitude'
            elif col.lower() in ('postalcode', 'postal_code'):
                col_mapping[col] = 'postal_code'
            elif col.lower() == 'municipality':
                col_mapping[col] = 'municipality'
            elif col.lower() == 'main_municipality':
                col_mapping[col] = 'main_municipality'
            elif col.lower() == 'province':
                col_mapping[col] = 'province'
        
        df = df.rename(columns=col_mapping)
        needed = ['latitude', 'longitude', 'postal_code', 'municipality', 'main_municipality', 'province']
        for col in needed:
            if col not in df.columns:
                df[col] = None
        loc = df[needed].copy()
        all_locations.append(loc)
        print(f"  - {len(loc)} locaties uit telpalen_loc.csv")

    if not all_locations:
        print("Geen locaties gevonden!")
        return

    # Combineer en deduplicate op lat/lon zodat we geen dubbels hebben in de db
    df_all = pd.concat(all_locations, ignore_index=True)
    df_all = df_all.drop_duplicates(subset=['latitude', 'longitude']).reset_index(drop=True)

    # voeg location_key toe als auto-increment (startend vanaf 1) 
    # dit is ook de primary key in de database, dus moet uniek zijn en mag niet null zijn
    df_all['location_key'] = range(1, len(df_all) + 1)

    # Zorg dat postal_code INT is (nullable → gebruik Int64)
    df_all['postal_code'] = pd.to_numeric(df_all['postal_code'], errors='coerce').astype('Int64')


    try:
        df_all = df_all.dropna(subset=["latitude", "longitude"]) # Verwijdert locaties zodner longitude en latitude
        df_all.to_sql('DimLocation', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df_all)} locaties toegevoegd aan DimLocation") # len(df_all) != aantal rijen toegevoegd
    except Exception as e:
        print(f"Fout bij wegschrijven DimLocation: {e}")


def fill_DimTransportMode(engine):
    """Vul DimTransportMode met transportmiddelen en hun CO2-uitstoot."""
    bestand = "data/uitstoot_in_kg_CO2_per_km"
    if not os.path.exists(bestand):
        print(f"Bestand niet gevonden: {bestand}")
        return

    df = pd.read_csv(bestand, sep=';')

    # Zoek de uitstoot-kolom (kan '0' of iets anders zijn)
    uitstoot_col = None
    for col in df.columns:
        if col != 'Transportmiddel':
            uitstoot_col = col
            break

    if uitstoot_col is None:
        print("Geen uitstoot-kolom gevonden!")
        return

    df = df.rename(columns={
        'Transportmiddel': 'transport_mode_name',
        uitstoot_col: 'emission_of_co2_per_km'
    })

    # Zorg dat de uitstoot numeriek is (komma → punt)
    df['emission_of_co2_per_km'] = (
        df['emission_of_co2_per_km']
        .astype(str)
        .str.replace(',', '.')
        .astype(float)
    )

    # primary key toevoegen als auto-increment 
    df['transport_mode_key'] = range(1, len(df) + 1)

    try:
        df.to_sql('DimTransportMode', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df)} transportmiddelen toegevoegd aan DimTransportMode")
    except Exception as e:
        print(f"Fout bij wegschrijven DimTransportMode: {e}")


def fill_DimWeatherStation(engine):
    """Vul DimWeatherStation met weerstations uit aws_station.csv."""
    bestand = "data/aws_station.csv"
    if not os.path.exists(bestand):
        print("Geen weerstations CSV bestand gevonden")
        return

    print(f"Bestand gevonden: {os.path.basename(bestand)}")
    df = pd.read_csv(bestand)
    print(f"{len(df)} weerstations ingelezen")
    print(f"  Kolommen in CSV: {list(df.columns)}")

    df_location = pd.read_sql("SELECT location_key, latitude, longitude FROM DimLocation", engine)
    df = df.merge(df_location, how='inner', left_on=['Latitude', 'Longitude'], right_on=['latitude', 'longitude'])
    df = df.drop(['Latitude', 'Longitude', 'latitude', 'longitude'], axis=1)

    # Hernoem kolommen naar wat de database verwacht
    rename_map = {}
    for col in df.columns:
        cl = col.lower().strip()
        if cl == 'point':
            rename_map[col] = 'Point'
        elif cl == 'altitude':
            rename_map[col] = 'Altitude'
    df = df.rename(columns=rename_map)

    # WeatherStationID is verplicht
    if 'WeatherStationID' not in df.columns:
        print("  Geen station code kolom gevonden!")
        return

    # Genereer WeatherStationKey
    df['WeatherStationKey'] = range(1, len(df) + 1)

    # Selecteer de kolommen voor de database
    needed = ['WeatherStationKey', 'WeatherStationID', 'Name', 'Point', 'location_key', 'Altitude']
    for col in needed:
        if col not in df.columns:
            df[col] = None

    df_final = df[needed].copy()
    print(f"  Kolommen: {list(df_final.columns)}")

    try:
        df_final.to_sql('DimWeatherStation', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df_final)} weerstations toegevoegd")
    except Exception as e:
        print(f"Fout bij wegschrijven: {e}")


def fill_DimDepartment(engine):    
    bestand = "data/20260209_Veerle_Depestele_Aantallen_per_Entiteit.xlsx"
    if not os.path.exists(bestand):
        print(f"Bestand niet gevonden: {bestand}")
        return
    
    # lees bestand in
    try:
        df = pd.read_excel(bestand)
        print(f"Excel ingelezen: {len(df)} rijen")
        print(f"Kolommen: {list(df.columns)}")
    except Exception as e:
        print(f"Fout bij inlezen Excel: {e}")
        return
    
    df = df.drop(['aantal'], axis = 1)
    df_unique = df[['Entiteit']].drop_duplicates().reset_index(drop=True)
    df_unique = df_unique.rename(columns={'Entiteit': 'entity'})

    # Voeg departement_key toe als auto-increment (startend vanaf 1)
    df_unique['departement_key'] = range(1, len(df_unique) + 1)
    
    # Data in database steken
    try:
        df_unique.to_sql('DimDepartement', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df_unique)} departementen toegevoegd")
    except Exception as e:
        print(f"Fout bij wegschrijven: {e}")


def fill_DimBlueBikeLocation(engine):
    """Vul DimBlueBikeLocation met blue bike locaties, gekoppeld aan DimLocation."""
    csv_files = glob.glob("data/bluebike_locations_*.csv")
    if not csv_files:
        print("Geen blue bike CSV bestand gevonden")
        return

    bestand = max(csv_files, key=os.path.getctime)
    print(f"Bestand gevonden: {os.path.basename(bestand)}")

    df = pd.read_csv(bestand)
    print(f"{len(df)} blue bike locaties ingelezen")

    # Haal DimLocation op
    df_location = pd.read_sql("SELECT location_key, latitude, longitude FROM DimLocation", engine)

    # Rond af voor merge voor beter match met DimLocation
    df['lat_round'] = pd.to_numeric(df['latitude'], errors='coerce').round(4)
    df['lon_round'] = pd.to_numeric(df['longitude'], errors='coerce').round(5)
    df_location['lat_round'] = pd.to_numeric(df_location['latitude'], errors='coerce').round(4)
    df_location['lon_round'] = pd.to_numeric(df_location['longitude'], errors='coerce').round(5)

    df_merged = df.merge(df_location[['location_key', 'lat_round', 'lon_round']], on=['lat_round', 'lon_round'], how='left')

    # Verwijder locaties die niet konden gekoppeld worden aan DimLocation 
    if df_merged['location_key'].isna().any():
        missing = df_merged['location_key'].isna().sum()
        print(f"WAARSCHUWING: {missing} blue bike locaties niet gekoppeld aan DimLocation")
        df_merged = df_merged.dropna(subset=['location_key'])

    df_merged['location_key'] = df_merged['location_key'].astype(int)

    # Bepaal slot_type 
    type_col = 'type' if 'type' in df_merged.columns else None

    df_final = pd.DataFrame({
        # gebruik id als primary key voor blue bike locaties, want is uniek 
        'blue_bikes_location_key': df_merged['id'],
        'location_key': df_merged['location_key'],
        'slot_type': df_merged[type_col] if type_col else 'blue-bike',
        'location_name': df_merged['name'] if 'name' in df_merged.columns else None,
        'location_description': df_merged['name'] if 'name' in df_merged.columns else None
    })

    # Dedupliceer op blue_bikes_location_key, want dat is de primary key in de database en moet uniek zijn zodat we geen errors krijgen bij het wegschrijven naar de database
    df_final = df_final.drop_duplicates(subset=['blue_bikes_location_key']).reset_index(drop=True)

    try:
        df_final.to_sql('DimBlueBikeLocation', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df_final)} blue bike locaties toegevoegd aan DimBlueBikeLocation")
    except Exception as e:
        print(f"Fout bij wegschrijven DimBlueBikeLocation: {e}")


def fill_DimEmployee(engine):
    """Vul DimEmployee met werknemers uit het mobiliteitsbestand."""
    bestand = "data/fietsvergoedingen_personeel_HOGENT_2024_2025.csv"
    if not os.path.exists(bestand):
        print("Geen werknemersbestand gevonden")
        return

    print(f"Bestand gevonden: {os.path.basename(bestand)}")
    
    df = pd.read_csv(bestand, sep=';')
    print(f"{len(df)} rijen ingelezen, kolommen: {list(df.columns)}")

    if 'ID' not in df.columns:
        print(f"Kolom 'ID' niet gevonden. Kolommen: {list(df.columns)}")
        return

    df['employee_key'] = df['ID']
    df = df.dropna(subset=['employee_key'])
    df['employee_key'] = df['employee_key'].astype(int)

    # Gebruik Gemeente als head_campus (werkplek bevat numerieke codes, niet bruikbaar)
    df_emp = df[['employee_key']].copy()
    
    if 'Hoofdcampus' in df.columns:
        df_emp['head_campus'] = df['Hoofdcampus'].values
    else:
        df_emp['head_campus'] = None
    
    # Geen entiteit kolom beschikbaar in dit bestand
    df_emp['entity'] = df['Entiteit']

    # Dedupliceer op employee_key
    df_emp = df_emp.drop_duplicates(subset=['employee_key']).reset_index(drop=True)

    print(f"Gebruik ResponseId → employee_key (int), head_campus uit Gemeente")
    print(f"{len(df_emp)} unieke werknemers gevonden")

    try:
        df_emp.to_sql('DimEmployee', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df_emp)} werknemers toegevoegd aan DimEmployee")
    except Exception as e:
        print(f"Fout bij wegschrijven DimEmployee: {e}")


def fill_DimCountingPoint(engine):
    """Vul DimCountingPoint met telpalen, gekoppeld aan DimLocation."""
    
    # Zoek en lees het telpalen bestand in
    bestand = "data/lijst_telpalen.csv"
    if not os.path.exists(bestand):
        bestand = "data/telpalen_loc.csv"
        if not os.path.exists(bestand):
            print("Geen telpalen bestand gevonden")
            return

    df = pd.read_csv(bestand, sep=';')
    print(f"{len(df)} telpalen ingelezen uit {os.path.basename(bestand)}")

    # Richtingen ophalen uit de aparte telbestanden
    telpalen_map = "data-telpalen"
    richtingen = {}

    if os.path.exists(telpalen_map):
        telpalen_bestanden = glob.glob(os.path.join(telpalen_map, "*.csv"))
        print(f"  {len(telpalen_bestanden)} telpalen bestanden gevonden in {telpalen_map}")

        for bestand_pad in telpalen_bestanden:
            try:
                # Lees alleen de eerste rij (bevat de vaste richtingen)
                df_tel = pd.read_csv(bestand_pad, nrows=1)
                if not df_tel.empty:
                    # Haal ID uit bestandsnaam (laatste deel na underscore)
                    bestandsnaam = os.path.basename(bestand_pad).replace('.csv', '')
                    telpunt_id = bestandsnaam.split('_')[-1] if '_' in bestandsnaam else bestandsnaam

                    # Sla de richtingen op in een dictionary met het ID als key
                    richtingen[telpunt_id] = {
                        'direction_name_in': df_tel['directionNameIN'].iloc[0] if 'directionNameIN' in df_tel.columns else None,
                        'direction_name_out': df_tel['directionNameOUT'].iloc[0] if 'directionNameOUT' in df_tel.columns else None
                    }
            except Exception as e:
                print(f"    Fout bij lezen {bestand_pad}: {e}")

        print(f"  Richtingen gevonden voor {len(richtingen)} telpalen")
    else:
        print(f"  Map {telpalen_map} niet gevonden")

    # === Voeg de richtingen toe aan de hoofddataset ===
    # Zoek de ID kolom (kan verschillende namen hebben)
    id_col = None
    for candidate in ['id', 'counting_point_id', 'counting_point_key']:
        if candidate in df.columns:
            id_col = candidate
            break

    if id_col and richtingen:
        # Map de richtingen op basis van het ID
        df['direction_name_in'] = df[id_col].astype(str).map(
            {k: v['direction_name_in'] for k, v in richtingen.items()}
        )
        df['direction_name_out'] = df[id_col].astype(str).map(
            {k: v['direction_name_out'] for k, v in richtingen.items()}
        )
        
        gevonden_in = df['direction_name_in'].notna().sum()
        gevonden_out = df['direction_name_out'].notna().sum()
        print(f"  Richtingen toegevoegd: {gevonden_in} direction_name_in, {gevonden_out} direction_name_out")
    else:
        print("  Geen richtingen kunnen koppelen")
        # Voeg lege kolommen toe
        if 'direction_name_in' not in df.columns:
            df['direction_name_in'] = None
        if 'direction_name_out' not in df.columns:
            df['direction_name_out'] = None

    # === Coördinaten voorbereiden voor locatiekoppeling ===
    # Vind de latitude/longitude kolommen
    lat_col = [c for c in df.columns if c.lower() == 'latitude']
    lon_col = [c for c in df.columns if c.lower() == 'longitude']

    if not lat_col or not lon_col:
        print("WAARSCHUWING: Geen latitude/longitude kolommen gevonden")
        return

    df = df.rename(columns={lat_col[0]: 'latitude', lon_col[0]: 'longitude'})
    # Rond af voor betere matching met DimLocation
    df['lat_round'] = pd.to_numeric(df['latitude'], errors='coerce').round(4)
    df['lon_round'] = pd.to_numeric(df['longitude'], errors='coerce').round(5)

    # === Voeg ontbrekende locaties toe aan DimLocation ===
    # Haal bestaande locaties op
    df_location = pd.read_sql("SELECT location_key, latitude, longitude FROM DimLocation", engine)
    df_location['lat_round'] = pd.to_numeric(df_location['latitude'], errors='coerce').round(4)
    df_location['lon_round'] = pd.to_numeric(df_location['longitude'], errors='coerce').round(5)

    # Zoek nieuwe locaties die nog niet in DimLocation zitten
    existing_coords = set(zip(df_location['lat_round'], df_location['lon_round']))
    new_mask = df.apply(
        lambda row: (row['lat_round'], row['lon_round']) not in existing_coords, axis=1
    )
    df_new_locs = df[new_mask][['latitude', 'longitude', 'lat_round', 'lon_round']].drop_duplicates(
        subset=['lat_round', 'lon_round']
    )

    # Voeg nieuwe locaties toe aan DimLocation
    if len(df_new_locs) > 0:
        next_key = int(df_location['location_key'].max()) + 1 if len(df_location) > 0 else 1

        df_insert = pd.DataFrame({
            'location_key': range(next_key, next_key + len(df_new_locs)),
            'latitude': df_new_locs['latitude'].values,
            'longitude': df_new_locs['longitude'].values,
            'postal_code': None,
            'municipality': None,
            'main_municipality': None,
            'province': None
        })

        try:
            df_insert.to_sql('DimLocation', engine, if_exists='append', index=False)
            print(f"  {len(df_insert)} nieuwe locaties toegevoegd aan DimLocation")
        except Exception as e:
            print(f"  Fout bij toevoegen locaties: {e}")
            return

    # === Koppel de juiste location_key aan elke telpaal ===
    # Haal alle locaties opnieuw op (met de nieuwe)
    df_location = pd.read_sql("SELECT location_key, latitude, longitude FROM DimLocation", engine)
    df_location['lat_round'] = pd.to_numeric(df_location['latitude'], errors='coerce').round(4)
    df_location['lon_round'] = pd.to_numeric(df_location['longitude'], errors='coerce').round(5)

    # Merge om location_key toe te voegen
    df = df.merge(df_location[['location_key', 'lat_round', 'lon_round']], on=['lat_round', 'lon_round'], how='left')

    # Verwijder telpalen die niet gekoppeld konden worden
    if df['location_key'].isna().any():
        missing = df['location_key'].isna().sum()
        print(f"WAARSCHUWING: {missing} telpalen niet gekoppeld aan DimLocation")
        df = df.dropna(subset=['location_key'])

    df['location_key'] = df['location_key'].astype(int)

    # Zoek opnieuw de ID kolom (voor de primary key)
    id_col = None
    for candidate in ['id', 'counting_point_id', 'counting_point_key']:
        if candidate in df.columns:
            id_col = candidate
            break

    if id_col is None:
        print(f"Geen ID kolom gevonden. Kolommen: {list(df.columns)}")
        return

    # === Haal database schema op voor type conversies ===
    try:
        db_columns = pd.read_sql(
            "SELECT COLUMN_NAME, DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = 'DimCountingPoint'",
            engine
        )
        db_types = dict(zip(db_columns['COLUMN_NAME'], db_columns['DATA_TYPE']))
        print(f"  Database kolomtypes: {db_types}")
    except Exception:
        db_types = {}

    # === Bouw de finale dataframe met alleen de nodige kolommen ===
    df_final = pd.DataFrame({
        'counting_point_key': df[id_col].astype(int),
        'location_key': df['location_key'].astype(int)
    })

    # Voeg optionele kolommen toe als ze bestaan in de data
    optional_mappings = {
        'counting_point_name': ['name', 'counting_point_name'],
        'first_data': ['firstData', 'first_data'],
        'granularity': ['granularity'],
        'directional': ['directional'],
        'direction_name_in': ['direction_name_in'],
        'direction_name_out': ['direction_name_out'],
        'domain_id': ['domain_id'],
        'domain_name': ['domain_name'],
        'description': ['description']
    }

    for target_col, source_candidates in optional_mappings.items():
        # Sla over als de kolom niet in de database bestaat
        if db_types and target_col not in db_types:
            continue

        found = False
        for src in source_candidates:
            if src in df.columns:
                df_final[target_col] = df[src].values
                found = True
                break
        if not found:
            df_final[target_col] = None

    # === Converteer kolommen naar juiste datatype ===
    for col in df_final.columns:
        if col not in db_types:
            continue
        db_type = db_types[col].lower()

        if db_type in ('int', 'bigint', 'smallint', 'tinyint'):
            df_final[col] = pd.to_numeric(df_final[col], errors='coerce').astype('Int64')
        elif db_type in ('float', 'real', 'decimal', 'numeric'):
            df_final[col] = pd.to_numeric(df_final[col], errors='coerce')
        elif db_type in ('bit',):
            df_final[col] = pd.to_numeric(df_final[col], errors='coerce').astype('Int64')
        elif db_type in ('nvarchar', 'varchar', 'nchar', 'char', 'ntext', 'text'):
            df_final[col] = df_final[col].astype(str).replace('None', None).replace('nan', None)
        elif db_type in ('datetime', 'datetime2', 'date'):
            df_final[col] = pd.to_datetime(df_final[col], errors='coerce')

    # Verwijder eventuele duplicate primary keys zodat we geen errors krijgen bij het wegschrijven naar de database
    df_final = df_final.drop_duplicates(subset=['counting_point_key']).reset_index(drop=True)

    print(f"  {len(df_final)} telpalen klaar om weg te schrijven")
    print(f"  Kolommen: {list(df_final.columns)}")

    # === Schrijf weg naar de database === 
    try:
        df_final.to_sql('DimCountingPoint', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df_final)} telpalen toegevoegd aan DimCountingPoint")
    except Exception as e:
        print(f"Fout bij wegschrijven DimCountingPoint: {e}")


# ===================== FACT TABLES =====================

def fill_FactMeteo(engine):
    """Vul FactMeteo met weerdata uit aws_1day.csv."""
    bestand = 'data/aws_1day.csv'
    if not os.path.exists(bestand):
        print(f"Bestand niet gevonden: {bestand}")
        return
    
    # csv bestand inlezen — LET OP: komma als separator, niet puntkomma!
    df = pd.read_csv(bestand, sep=',')
    print(f"  {len(df)} rijen ingelezen uit {os.path.basename(bestand)}")

    # Verwijder onnodige kolommen
    df = df.drop(['FID', 'the_geom', 'qc_flags'], axis=1)

    # Dimensie tabellen ophalen uit database
    df_weatherstation = pd.read_sql("SELECT WeatherStationKey, WeatherStationID FROM DimWeatherStation", engine)
    df_date = pd.read_sql("SELECT date_key FROM DimDate", engine)
    df_time = pd.read_sql("SELECT time_key FROM DimTime", engine)

    # merge factmeteo met DimWeatherStation
    df['code'] = df['code'].astype(str)
    df_weatherstation['WeatherStationID'] = df_weatherstation['WeatherStationID'].astype(str)
    df = df.merge(df_weatherstation, how='inner', left_on="code", right_on="WeatherStationID")
    print(f"  {len(df)} rijen na merge met DimWeatherStation")

    if len(df) == 0:
        print("  Geen matches met weerstations!")
        return

    # timestamp converteren naar DateKey en TimeKey
    df['timestamp'] = df['timestamp'].astype(str)
    df['DateKey'] = df['timestamp'].str[0:4] + df['timestamp'].str[5:7] + df['timestamp'].str[8:10]
    df['DateKey'] = df['DateKey'].astype(int)
    df['TimeKey'] = df['timestamp'].str[11:13] + df['timestamp'].str[14:16] + df['timestamp'].str[17:19]
    df['TimeKey'] = df['TimeKey'].astype(int)
    
    # merge factmeteo met DimDate
    df = df.merge(df_date, how='inner', left_on=['DateKey'], right_on=['date_key'])
    print(f"  {len(df)} rijen na merge met DimDate")

    # merge factmeteo met DimTime
    df = df.merge(df_time, how='inner', left_on=['TimeKey'], right_on=['time_key'])
    print(f"  {len(df)} rijen na merge met DimTime")

    if len(df) == 0:
        print("  Geen matches met DimDate!")
        return

    # verwijder onnodige kolommen
    drop_cols = ['Name', 'Point', 'Latitude', 'Longitude', 'Altitude', 
                 'WeatherStationID', 'date_key', 'time_key', 'timestamp', 'code']
    df = df.drop([c for c in drop_cols if c in df.columns], axis=1)

    # hernoem kolommen — let op: wind_speed_10m (niet avg)
    df = df.rename(columns={
        "precip_quantity": "PrecipQuantity", 
        "temp_avg": "TempAvg", 
        "temp_max": "TempMax", 
        'temp_min': 'TempMin', 
        'temp_grass_pt100_avg': 'TempGrassPt100Avg', 
        'temp_soil_avg': 'TempSoilAvg', 
        'temp_soil_avg_5cm': 'TempSoilAvg5cm', 
        'temp_soil_avg_10cm': 'TempSoilAvg10cm', 
        'temp_soil_avg_20cm': 'TempSoilAvg20cm', 
        'temp_soil_avg_50cm': 'TempSoilAvg50cm', 
        'wind_speed_10m': 'WindSpeed10m',
        'wind_speed_avg_30m': 'WindSpeedAvg30m', 
        'wind_gusts_speed': 'WindGustsSpeed', 
        'humidity_rel_shelter_avg': 'HumidityRelShelterAvg',
        'pressure': 'Pressure',
        'sun_duration': 'SunDuration', 
        'short_wave_from_sky_avg': 'ShortWaveFromSkyAvg', 
        'sun_int_avg': 'SunIntAvg'
    })

    print(f"  Finale kolommen: {list(df.columns)}")
    
    try:
        df.to_sql('FactMeteo', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df)} records toegevoegd aan FactMeteo")
    except Exception as e:
        print(f"Fout bij wegschrijven: {e}")


def fill_FactDepartmentHeadCount(engine):
    """Vul FactDepartementHeadCount met headcount per departement per maand."""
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
    df_dep = pd.read_sql("SELECT departement_key, entity FROM DimDepartement", engine)
    df_date = pd.read_sql("SELECT date_key, year, month FROM DimDate", engine)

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

    # Merge met departementen
    df = df.merge(df_dep, how='inner', left_on=entiteit_col, right_on='entity')

    # We nemen de eerste dag van de maand als date_key
    # Eerst: maak unieke date_keys per jaar/maand (neem de eerste)
    df_date_first = df_date.groupby(['year', 'month'])['date_key'].first().reset_index()
    df = df.merge(df_date_first, how='inner', left_on=[jaar_col, maand_col], right_on=['year', 'month'])

    df_final = pd.DataFrame({
        'date_key': df['date_key'],
        'departement_key': df['departement_key'],
        'count': df[aantal_col]
    })

    # Dedupliceer
    df_final = df_final.drop_duplicates(subset=['date_key', 'departement_key']).reset_index(drop=True)

    try:
        df_final.to_sql('FactDepartementHeadCount', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df_final)} records toegevoegd aan FactDepartementHeadCount")
    except Exception as e:
        print(f"Fout bij wegschrijven FactDepartementHeadCount: {e}")


def fill_FactBlueBikeCounts(engine):
    """Vul FactBlueBikeCounts met beschikbare fietsen per locatie per tijdstip."""
    csv_files = sorted(glob.glob("data/bluebike_locations_*.csv"))
    if not csv_files:
        print("Geen blue bike CSV bestanden gevonden")
        return

    # Haal geldige foreign keys op
    geldige_loc = pd.read_sql("SELECT blue_bikes_location_key FROM DimBlueBikeLocation", engine)
    geldige_dates = pd.read_sql("SELECT date_key FROM DimDate", engine)
    geldige_times = pd.read_sql("SELECT time_key FROM DimTime", engine)

    dfs = []
    for f in csv_files:
        try:
            df_temp = pd.read_csv(f)
            # Parse datum en tijd uit bestandsnaam: bluebike_locations_YYYYMMDD_HHMMSS.csv
            filename = os.path.basename(f).replace("bluebike_locations_", "").replace(".csv", "")
            parts = filename.split("_")
            date_key = int(parts[0])
            time_key = int(parts[1][:2]) * 100 + int(parts[1][2:4])
            df_temp['date_key'] = date_key
            df_temp['time_key'] = time_key
            dfs.append(df_temp)
        except Exception as e:
            print(f"Fout bij inlezen {os.path.basename(f)}: {e}")

    if not dfs:
        return

    df = pd.concat(dfs, ignore_index=True)

    # Filter op geldige foreign keys
    df = df[df['id'].isin(geldige_loc['blue_bikes_location_key'])]
    df = df[df['date_key'].isin(geldige_dates['date_key'])]
    df = df[df['time_key'].isin(geldige_times['time_key'])]

    # Bouw de finale dataframe

    df_final = pd.DataFrame({
        'date_key': df['date_key'],
        'time_key': df['time_key'],
        'blue_bikes_location_key': df['id'],
        'blue_bikes_available': df['blue_bikes_available'],
        'e_bikes_available': df['e_bikes_available'],
        'total_bikes_available': df['total_bikes_available']
    })

    # Dedupliceer
    df_final = df_final.drop_duplicates(
        subset=['blue_bikes_location_key', 'date_key', 'time_key']
    ).reset_index(drop=True)

    try:
        df_final.to_sql('FactBlueBikeCounts', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df_final)} blue bike counts toegevoegd aan FactBlueBikeCounts")
    except Exception as e:
        print(f"Fout bij wegschrijven FactBlueBikeCounts: {e}")


def fill_FactBikeKilometersEmployee(engine):
    """Vul FactBikeKilometersEmployee met fietskilometers per werknemer."""

    csv_files = glob.glob("data/fietsvergoedingen_personeel_HOGENT_*.csv")
    bestand = max(csv_files, key=os.path.getctime)

    if bestand is None:
        print("Geen fietsvergoeding bestand gevonden")
        return

    print(f"Bestand gevonden: {os.path.basename(bestand)}")
    df = pd.read_csv(bestand, sep=';')
    print(f"{len(df)} rijen ingelezen, kolommen: {list(df.columns)}")

    # Dimensie tabellen ophalen
    df_dep = pd.read_sql("SELECT departement_key, entity FROM DimDepartement", engine)
    df_loc = pd.read_sql("SELECT location_key, postal_code FROM DimLocation", engine)
    df_emp = pd.read_sql("SELECT employee_key FROM DimEmployee", engine)
    df_date = pd.read_sql("SELECT date_key, month_year FROM DimDate", engine)
    df_transport = pd.read_sql("SELECT transport_mode_key, transport_mode_name FROM DimTransportMode", engine)

    # Zoek de fiets transportmodus
    fiets_key = df_transport[df_transport['transport_mode_name'].str.lower().str.contains('fiets', na=False)]
    if fiets_key.empty:
        # Neem de eerste als fallback
        transport_mode_key = df_transport['transport_mode_key'].iloc[0] if not df_transport.empty else 1
        print(f"WAARSCHUWING: Geen 'fiets' transportmodus gevonden, gebruik key={transport_mode_key}")
    else:
        transport_mode_key = fiets_key['transport_mode_key'].iloc[0]

    # Zoek kolommen
    id_col = [c for c in df.columns if c.lower() == 'id']
    entiteit_col = [c for c in df.columns if c.lower() == 'entiteit']
    postcode_col = [c for c in df.columns if 'postcode' in c.lower()]
    km_col = [c for c in df.columns if 'km' in c.lower() or 'kilometer' in c.lower()]
    periode_col = [c for c in df.columns if 'periode' in c.lower()]

    if not id_col or not km_col:
        print(f"Benodigde kolommen niet gevonden. Kolommen: {list(df.columns)}")
        return

    # Merge met dimensietabellen
    if entiteit_col:
        df = df.merge(df_dep, how='inner', left_on=entiteit_col[0], right_on='entity')

    if postcode_col:
        df[postcode_col[0]] = pd.to_numeric(df[postcode_col[0]], errors='coerce')
        df = df.dropna(subset=[postcode_col[0]])
        df[postcode_col[0]] = df[postcode_col[0]].astype(int)
        df_loc['postal_code'] = df_loc['postal_code'].astype('Int64')
        df = df.merge(df_loc, how='inner', left_on=postcode_col[0], right_on='postal_code')

    df[id_col[0]] = pd.to_numeric(df[id_col[0]], errors='coerce')
    df = df[df[id_col[0]].isin(df_emp['employee_key'])]

    if periode_col:
        df['periode'] = df['periode'].str[0:4] + '20' + df['periode'].str[4:6]
        # Neem unieke date_key per month_year
        df_date_first = df_date.groupby('month_year')['date_key'].first().reset_index()
        df = df.merge(df_date_first, how='inner', left_on=periode_col[0], right_on='month_year')

    df['transport_mode_key'] = transport_mode_key

    # Bouw finale dataframe
    result_cols = {
        'employee_key': df[id_col[0]],
        'transport_mode_key': df['transport_mode_key'],
        'total_kilometers': pd.to_numeric(df[km_col[0]], errors='coerce')
    }
    if 'departement_key' in df.columns:
        result_cols['departement_key'] = df['departement_key']
    if 'date_key' in df.columns:
        result_cols['date_key'] = df['date_key']
    if 'location_key' in df.columns:
        result_cols['location_key'] = df['location_key']

    df_final = pd.DataFrame(result_cols)
    df_final = df_final.dropna()

    # Aggregeer duplicaten
    group_cols = [c for c in ['employee_key', 'departement_key', 'date_key', 'location_key', 'transport_mode_key'] if c in df_final.columns]
    if group_cols:
        df_final = df_final.groupby(group_cols, as_index=False)['total_kilometers'].sum()

    # Zorg voor juiste types
    for col in ['employee_key', 'departement_key', 'date_key', 'location_key', 'transport_mode_key', 'total_kilometers']:
        if col in df_final.columns:
            df_final[col] = df_final[col].astype(int)

    try:
        df_final.to_sql('FactBikeKilometersEmployee', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df_final)} records toegevoegd aan FactBikeKilometersEmployee")
    except Exception as e:
        print(f"Fout bij wegschrijven FactBikeKilometersEmployee: {e}")


def fill_FactCountings(engine): 
    """Vul FactCountings met telgegevens uit telpalen CSV bestanden."""

    
    telpalen_map = "data-telpalen"
    
    # Controleer of de map bestaat
    if not os.path.exists(telpalen_map):
        print(f"Map {telpalen_map} niet gevonden")
        return
    
    # Vind alle CSV bestanden in de map
    telpalen_bestanden = glob.glob(os.path.join(telpalen_map, "*.csv"))
    print(f"{len(telpalen_bestanden)} telpalen bestanden gevonden in {telpalen_map}")
    
    if not telpalen_bestanden:
        print("Geen telpalen data bestanden gevonden")
        return

    # Lees alle telpalen bestanden in
    dfs_met_key = []
    for bestand in telpalen_bestanden:
        try:
            # Sla locatie/metadata bestanden over
            basename = os.path.basename(bestand).lower()
            if 'loc' in basename or 'lijst' in basename:
                continue
                
            df_temp = pd.read_csv(bestand, sep=',')
            
            # Haal het ID uit de bestandsnaam (laatste deel na underscore)
            bestandsnaam = os.path.basename(bestand).replace('.csv', '')
            telpunt_id = bestandsnaam.split('_')[-1] if '_' in bestandsnaam else bestandsnaam
            
            # Voeg de foreign key toe aan de data vanuit DimCountingPoint
            df_temp['counting_point_key'] = int(telpunt_id)
            dfs_met_key.append(df_temp)
            print(f"  - {len(df_temp)} rijen uit {os.path.basename(bestand)}")
        except Exception as e:
            print(f"Fout bij inlezen {os.path.basename(bestand)}: {e}")

    if not dfs_met_key:
        print("Geen bruikbare telpalen data gevonden")
        return

    # Combineer alle bestanden tot één dataframe
    df = pd.concat(dfs_met_key, ignore_index=True)
    print(f"Totaal: {len(df)} tellingen ingelezen")
    
    # Hernoem kolommen naar database namen
    kolom_mapping = {
        'date_registration': 'date_key',
        'directionINCounts': 'direction_in_counts',
        'directionOUTCounts': 'direction_out_counts',
        'totalCounts': 'total_counts'
    }
    df = df.rename(columns=kolom_mapping)
    
    # Zet datum om naar het juiste formaat (YYYYMMDD)
    df['date_key'] = pd.to_datetime(df['date_key']).dt.strftime('%Y%m%d').astype(int)
    
    # Verwijder negatieve tellingen (foutieve data)
    for col in ['direction_in_counts', 'direction_out_counts', 'total_counts']:
        if col in df.columns:
            df = df[df[col] >= 0]
    
    # Verwijder toekomstige datums (kan niet)
    vandaag = int(datetime.datetime.today().strftime('%Y%m%d'))
    df = df[df['date_key'] <= vandaag]
    
    # Controleer of foreign keys bestaan in de dimensietabellen
    geldige_palen = pd.read_sql("SELECT counting_point_key FROM DimCountingPoint", engine)
    geldige_dates = pd.read_sql("SELECT date_key FROM DimDate", engine)
    
    df = df[df['counting_point_key'].isin(geldige_palen['counting_point_key'])]
    df = df[df['date_key'].isin(geldige_dates['date_key'])]
    
    # Selecteer alleen de kolommen die in de database tabel passen
    fact_cols = ['counting_point_key', 'date_key']
    for col in ['direction_in_counts', 'direction_out_counts', 'total_counts']:
        if col in df.columns:
            fact_cols.append(col)
    
    # Verwijder eventuele duplicaten (dezelfde combinatie mag niet twee keer voorkomen)
    df_final = df[fact_cols].drop_duplicates(
        subset=['counting_point_key', 'date_key']
    ).reset_index(drop=True)

    print(f"Te schrijven kolommen: {list(df_final.columns)}")
    
    # Schrijf de data weg naar de database
    try:
        df_final.to_sql('FactCountings', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df_final)} tellingen toegevoegd aan FactCountings")
    except Exception as e:
        print(f"Fout bij wegschrijven FactCountings: {e}")


# ===================== PIPELINE =====================

def run_pipeline():
    engine = get_engine()
    print("=" * 60)
    print("DATA WAREHOUSE VULLEN - START")
    print("=" * 60)

    # Stap 1: Vul de onafhankelijke dimensietabellen eerst
    print("\n--- Stap 1: DimDate ---")
    fill_DimDate(engine)

    print("\n--- Stap 2: DimTime ---")
    fill_DimTime(engine)

    print("\n--- Stap 3: DimLocation ---")
    fill_DimLocation(engine)

    print("\n--- Stap 4: DimTransportMode ---")
    fill_DimTransportMode(engine)

    # Stap 2: Vul dimensietabellen die afhankelijk zijn van DimLocation
    print("\n--- Stap 5: DimWeatherStation ---")
    fill_DimWeatherStation(engine)

    print("\n--- Stap 6: DimDepartement ---")
    fill_DimDepartment(engine)

    print("\n--- Stap 7: DimBlueBikeLocation ---")
    fill_DimBlueBikeLocation(engine)

    print("\n--- Stap 8: DimEmployee ---")
    fill_DimEmployee(engine)

    print("\n--- Stap 9: DimCountingPoint ---")
    fill_DimCountingPoint(engine)

    # Stap 3: Vul de feitentabellen (afhankelijk van dimensies)
    print("\n--- Stap 10: FactMeteo ---")
    fill_FactMeteo(engine)

    print("\n--- Stap 11: FactDepartementHeadCount ---")
    fill_FactDepartmentHeadCount(engine)

    print("\n--- Stap 12: FactBlueBikeCounts ---")
    fill_FactBlueBikeCounts(engine)

    print("\n--- Stap 13: FactBikeKilometersEmployee ---")
    fill_FactBikeKilometersEmployee(engine)

    print("\n--- Stap 14: FactCountings ---")
    fill_FactCountings(engine)

    print("\n" + "=" * 60)
    print("DATA WAREHOUSE VULLEN - VOLTOOID")
    print("=" * 60)


def main():
    run_pipeline() 

if __name__ == "__main__":
    main()