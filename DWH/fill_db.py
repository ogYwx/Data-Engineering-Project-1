import datetime
import re
import time
import urllib.parse
import urllib.request
import pandas as pd
import glob
import os
import json             
from sqlalchemy import create_engine, text
from math import isnan

def get_engine():
    with open('DWH/connection_string.json', 'r') as file:
        data = json.load(file)
    return create_engine(data["connection_string"])

# ===================== DIM TABLES =====================

# engine is een connectie naar de db
def fill_DimDate(engine):
    try: 
        # 1. Add execution_options for AUTOCOMMIT
        # verbinding maken met de db, alles word automatisch opgeslagen
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:

            # drop to start clean 
            conn.execute(text("DROP PROCEDURE IF EXISTS Populate_DimDate"))
            print("Procedure Populate_DimDate() succesvol gedropt")

            
            with open("DWH/DimDate_Procedure.sql", "r", encoding="utf-8") as file:
                procedure_sql = file.read()

            # sp aanmaken 
            conn.execute(text(procedure_sql))
            print("Procedure Populate_DimDate succesvol aangemaakt")

            # uitvoeren van de procedure die de data in de tabel zet
            conn.execute(text("EXEC Populate_DimDate"))
            print("DimDate succesvol opgevult")

    except Exception as e:
        print(f"Fout bij wegschrijven DimDate: {e}")


def fill_DimTime(engine):
    try:
        # 1. Add execution_options for AUTOCOMMIT
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:

            conn.execute(text("DROP PROCEDURE IF EXISTS Populate_DimTime"))
            print("Procedure Populate_DimTime succesvol gedropt")

            with open("DWH/DimTime_Procedure.sql", "r", encoding="utf-8") as file:
                procedure_sql = file.read()

            conn.execute(text(procedure_sql))
            print("Procedure Populate_DimTime succesvol aangemaakt")

            conn.execute(text("EXEC Populate_DimTime"))
            print("DimTime succesvol opgevult")



    except Exception as e:
        print(f"Fout bij wegschrijven DimDate: {e}")


def fill_DimLocation(engine):
    """
    Vul DimLocation met unieke locaties uit alle bronbestanden en verrijk missende
    velden via Nominatim reverse geocoding.
    """
  
    # om schoon namen te krijgen en ongeldig values voorkomen
    def clean_text(value):
        if pd.isna(value):
            return None
        value = str(value).strip()
        return value if value and value.lower() not in {"nan", "none", "null", "<na>"} else None

    # pakt enkel de eerste 4 cijfers van de postcode 
    def clean_postal(value):
        if pd.isna(value):
            return pd.NA
        match = re.search(r"\d{4}", str(value))
        return int(match.group()) if match else pd.NA

    # pakt de eerste niet-NA waarde uit een serie 
    def first_text(series):
        for value in series:
            value = clean_text(value)
            if value is not None:
                return value
        return None
    
    # pakt de eerste niet-NA postcode uit een serie
    def first_postal(series):
        for value in series:
            value = clean_postal(value)
            if not pd.isna(value):
                return value
        return pd.NA
    
    # vertalen en standaar namen gebruiken om dupes te voorkomen
    def normalize_province(value):
        value = clean_text(value)
        if value is None:
            return None

        mapping = {
            "antwerpen": "Antwerpen",
            "antwerp": "Antwerpen",
            "anvers": "Antwerpen",

            "limburg": "Limburg",

            "west-vlaanderen": "West-Vlaanderen",
            "west vlaanderen": "West-Vlaanderen",
            "west flanders": "West-Vlaanderen",
            "flandre occidentale": "West-Vlaanderen",

            "oost-vlaanderen": "Oost-Vlaanderen",
            "oost vlaanderen": "Oost-Vlaanderen",
            "east flanders": "Oost-Vlaanderen",
            "flandre orientale": "Oost-Vlaanderen",

            "vlaams-brabant": "Vlaams-Brabant",
            "vlaams brabant": "Vlaams-Brabant",
            "flemish brabant": "Vlaams-Brabant",
            "brabant flamand": "Vlaams-Brabant",

            "waals-brabant": "Waals-Brabant",
            "waals brabant": "Waals-Brabant",
            "walloon brabant": "Waals-Brabant",
            "brabant wallon": "Waals-Brabant",

            "luik": "Luik",
            "liège": "Luik",
            "liege": "Luik",

            "namen": "Namen",
            "namur": "Namen",

            "henegouwen": "Henegouwen",
            "hainaut": "Henegouwen",

            "luxemburg": "Luxemburg",
            "luxembourg": "Luxemburg",

            "brussel": "Brussel",
            "bruxelles": "Brussel",
            "brussels": "Brussel",
            "brussels-capital": "Brussel",
            "brussels capital": "Brussel",
            "brussels hoofdstedelijk gewest": "Brussel",
        }

        return mapping.get(value.lower(), value)
    


    def province_from_postal_code(postal_code):
        try:
            pc = int(postal_code)
        except Exception:
            return None

        if 1000 <= pc <= 1299:
            return "Brussel"
        if 1300 <= pc <= 1499:
            return "Waals-Brabant"
        if 1500 <= pc <= 1999:
            return "Vlaams-Brabant"
        if 2000 <= pc <= 2999:
            return "Antwerpen"
        if 3000 <= pc <= 3499:
            return "Vlaams-Brabant"
        if 3500 <= pc <= 3999:
            return "Limburg"
        if 4000 <= pc <= 4999:
            return "Luik"
        if 5000 <= pc <= 5999:
            return "Namen"
        if 6000 <= pc <= 6599:
            return "Henegouwen"
        if 6600 <= pc <= 6999:
            return "Luxemburg"
        if 7000 <= pc <= 7999:
            return "Henegouwen"
        if 8000 <= pc <= 8999:
            return "West-Vlaanderen"
        if 9000 <= pc <= 9999:
            return "Oost-Vlaanderen"

        return None

    def reverse_nominatim(lat, lon, cache):
        # rond lat en lon voor nominatim
        key = (round(float(lat), 6), round(float(lon), 6))
        # als we deze locatie al hebben hoef je niet opnieuw een api request te doen
        if key in cache:
            return cache[key]

        # url samenstellen voor nominatim api
        params = urllib.parse.urlencode({
            "format": "jsonv2",
            "lat": f"{key[0]:.6f}",
            "lon": f"{key[1]:.6f}",
            "zoom": 18,
            "addressdetails": 1,
            "accept-language": "nl",
        })

        # user agent nodig door nominatim
        url = f"https://nominatim.openstreetmap.org/reverse?{params}"
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "dep-g20-datawarehouse/1.0 (student project)"
            }
        )

        # default values als api niet werkt
        result = { 
            "postal_code": pd.NA,
            "municipality": None,
            "main_municipality": None,
            "province": None,
        }

        try:
            # api call doen en resultaat verwerken
            with urllib.request.urlopen(req, timeout=15) as response:
                data = json.loads(response.read().decode("utf-8"))
                address = data.get("address", {})

            municipality = clean_text(
                address.get("city")
                or address.get("town")
                or address.get("village")
                or address.get("municipality")
                or address.get("hamlet")
            )

            main_municipality = clean_text(
                address.get("municipality")
                or address.get("city")
                or address.get("town")
                or address.get("village")
                or municipality
            )

            province = normalize_province(
                address.get("state")
                or address.get("province")
                or address.get("region")
                or address.get("county")
            )

            # sla resultaat op in dict zodat we het kunnen cachen en teruggeven
            result = {
                "postal_code": clean_postal(address.get("postcode")),
                "municipality": municipality,
                "main_municipality": main_municipality,
                "province": province,
            }

        except Exception:
            pass

        cache[key] = result
        time.sleep(1.1)
        return result

    all_locations = []

    # ===================== 1. Weerstations =====================
    bestand = "data/aws_station.csv"
    if os.path.exists(bestand):  
        df = pd.read_csv(bestand)


        if "the_geom" in df.columns and ("Latitude" not in df.columns or "Longitude" not in df.columns):
            coords = df["the_geom"].astype(str).str.extract(
                r"POINT\s*\(\s*([^\s]+)\s+([^\s\)]+)\s*\)"
            )
            df["Longitude"] = pd.to_numeric(coords[0], errors="coerce")
            df["Latitude"] = pd.to_numeric(coords[1], errors="coerce")

        if "Latitude" in df.columns and "Longitude" in df.columns:
            loc = pd.DataFrame()
            loc["latitude"] = pd.to_numeric(df["Latitude"], errors="coerce")
            loc["longitude"] = pd.to_numeric(df["Longitude"], errors="coerce")
            loc["postal_code"] = pd.to_numeric(df["postcode"], errors="coerce") if "postcode" in df.columns else pd.NA
            loc["municipality"] = df["gemeente"].apply(clean_text) if "gemeente" in df.columns else None
            loc["main_municipality"] = df["gemeente"].apply(clean_text) if "gemeente" in df.columns else None
            loc["province"] = df["provincie"].apply(normalize_province) if "provincie" in df.columns else None

            all_locations.append(loc)
            print(f"  - {len(loc)} locaties uit aws_station.csv")

    # ===================== 2. Blue bike locaties =====================
    csv_files = glob.glob("data/bluebike_locations_*.csv")
    for f in csv_files:
        df = pd.read_csv(f)

        if "latitude" in df.columns and "longitude" in df.columns:
            loc = pd.DataFrame()
            loc["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
            loc["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")
            loc["postal_code"] = pd.NA
            loc["municipality"] = None
            loc["main_municipality"] = None
            loc["province"] = None

            all_locations.append(loc)
            print(f"  - {len(loc)} locaties uit {os.path.basename(f)}")

    # ===================== 3. Telpalen =====================
    bestand = "data/telpalen_loc.csv"
    if os.path.exists(bestand):
        df = pd.read_csv(bestand, sep=";")

        col_mapping = {}
        for col in df.columns:
            cl = col.lower().strip()
            if cl == "latitude":
                col_mapping[col] = "latitude"
            elif cl == "longitude":
                col_mapping[col] = "longitude"
            elif cl in ("postalcode", "postal_code", "zipcode", "postcode"):
                col_mapping[col] = "postal_code"
            elif cl in ("municipality", "gemeente", "city"):
                col_mapping[col] = "municipality"
            elif cl in ("main_municipality", "hoofdgemeente", "deelgemeente"):
                col_mapping[col] = "main_municipality"
            elif cl in ("province", "provincie"):
                col_mapping[col] = "province"

        df = df.rename(columns=col_mapping)

        needed = ["latitude", "longitude", "postal_code", "municipality", "main_municipality", "province"]
        for col in needed:
            if col not in df.columns:
                df[col] = None

        loc = df[needed].copy()
        loc["latitude"] = pd.to_numeric(loc["latitude"], errors="coerce")
        loc["longitude"] = pd.to_numeric(loc["longitude"], errors="coerce")
        loc["postal_code"] = loc["postal_code"].apply(clean_postal)
        loc["municipality"] = loc["municipality"].apply(clean_text)
        loc["main_municipality"] = loc["main_municipality"].apply(clean_text)
        loc["province"] = loc["province"].apply(normalize_province)

        all_locations.append(loc)
        print(f"  - {len(loc)} locaties uit telpalen_loc.csv")

    if not all_locations:
        print("Geen locaties gevonden!")
        return

    # ===================== Combineer en opschonen =====================
    df_all = pd.concat(all_locations, ignore_index=True)

    df_all["latitude"] = pd.to_numeric(df_all["latitude"], errors="coerce").round(6)
    df_all["longitude"] = pd.to_numeric(df_all["longitude"], errors="coerce").round(6)
    df_all = df_all.dropna(subset=["latitude", "longitude"]).copy()

    df_all["postal_code"] = df_all["postal_code"].apply(clean_postal)
    df_all["municipality"] = df_all["municipality"].apply(clean_text)
    df_all["main_municipality"] = df_all["main_municipality"].apply(clean_text)
    df_all["province"] = df_all["province"].apply(normalize_province)

    # Slim samenvoegen per coördinaat i.p.v. zomaar eerste rij te houden
    df_all = (
        df_all.groupby(["latitude", "longitude"], as_index=False)
        .agg({
            "postal_code": first_postal,
            "municipality": first_text,
            "main_municipality": first_text,
            "province": first_text,
        })
    )

    # ===================== Nominatim fallback =====================

    cache = {}
    # vind data die ontbreekt en invullen via nominatim api
    mask_missing = (
        df_all["postal_code"].isna()
        | df_all["municipality"].isna()
        | df_all["main_municipality"].isna()
        | df_all["province"].isna()
    )

    # missing_idx = rij nummer van data die onbreekt
    missing_idx = df_all.index[mask_missing].tolist()
    print(f"  - {len(missing_idx)} locaties te verrijken via Nominatim")

    # data die ontbreekt opvullen door nominatim 
    for i, idx in enumerate(missing_idx, start=1):
        geo = reverse_nominatim(df_all.at[idx, "latitude"], df_all.at[idx, "longitude"], cache)

        if pd.isna(df_all.at[idx, "postal_code"]):
            df_all.at[idx, "postal_code"] = geo["postal_code"]

        if clean_text(df_all.at[idx, "municipality"]) is None:
            df_all.at[idx, "municipality"] = geo["municipality"]

        if clean_text(df_all.at[idx, "main_municipality"]) is None:
            df_all.at[idx, "main_municipality"] = geo["main_municipality"]

        if clean_text(df_all.at[idx, "province"]) is None:
            df_all.at[idx, "province"] = geo["province"]

        if i % 25 == 0 or i == len(missing_idx):
            print(f"    {i}/{len(missing_idx)} verrijkt")

    # nog laatste schoonmaak voor we het in de database steken 
    df_all["municipality"] = df_all["municipality"].apply(clean_text)
    df_all["main_municipality"] = df_all["main_municipality"].apply(clean_text)
    df_all["province"] = df_all["province"].apply(normalize_province)
    df_all["postal_code"] = df_all["postal_code"].apply(clean_postal).astype("Int64")

    df_all["municipality"] = df_all["municipality"].combine_first(df_all["main_municipality"])
    df_all["main_municipality"] = df_all["main_municipality"].combine_first(df_all["municipality"])
    df_all["province"] = df_all["province"].combine_first(df_all["postal_code"].apply(province_from_postal_code))


    df_all = df_all.reset_index(drop=True)
    df_all["location_key"] = range(1, len(df_all) + 1)

    # behoud enkel nodige kolommen
    df_all = df_all[
        ["location_key", "latitude", "longitude", "postal_code", "municipality", "main_municipality", "province"]
    ]

    print("  - NULL municipality:", int(df_all["municipality"].isna().sum()))
    print("  - NULL main_municipality:", int(df_all["main_municipality"].isna().sum()))
    print("  - NULL province:", int(df_all["province"].isna().sum()))
    print("  - NULL postal_code:", int(df_all["postal_code"].isna().sum()))

    try: # verwijder oude data als die er is 
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM DimLocation"))

        df_all.to_sql("DimLocation", engine, if_exists="append", index=False)
        print(f"Gelukt! {len(df_all)} locaties toegevoegd aan DimLocation")
    except Exception as e:
        print(f"Fout bij wegschrijven DimLocation: {e}")


def fill_DimTransportMode(engine):
    """Vul DimTransportMode met transportmiddelen en hun CO2-uitstoot."""
    bestand = "data/uitstoot_in_kg_CO2_per_km"
    if not os.path.exists(bestand):
        print(f"Bestand niet gevonden: {bestand}")
        return

    df = pd.read_csv(bestand, sep=';')

    # Zoek de uitstoot-kolom behalve transportmiddel kolom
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
    #df['transport_mode_key'] = range(1, len(df) + 1) # wordt automatisch toegekent in de SQL server

    try:
        df.to_sql('DimTransportMode', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df)} transportmiddelen toegevoegd aan DimTransportMode")
    except Exception as e:
        print(f"Fout bij wegschrijven DimTransportMode: {e}")


def fill_DimWeatherStation(engine):
    bestand = "data/aws_station.csv"
    if not os.path.exists(bestand):
        print("Geen weerstations CSV bestand gevonden")
        return

    print(f"Bestand gevonden: {os.path.basename(bestand)}")
    df = pd.read_csv(bestand)
    print(f"{len(df)} weerstations ingelezen")
    print(f"Kolommen in CSV: {list(df.columns)}")

    # Indien nodig coordinates uit the_geom halen
    if 'the_geom' in df.columns and ('Latitude' not in df.columns or 'Longitude' not in df.columns):
        coords = df['the_geom'].str.extract(r'POINT\s*\(\s*([^\s]+)\s+([^\s\)]+)\s*\)')
        df['Latitude'] = pd.to_numeric(coords[0], errors='coerce')
        df['Longitude'] = pd.to_numeric(coords[1], errors='coerce')

    # Haal extra locatievelden op uit DimLocation en dan joinen als het er is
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
    df['lat_round'] = pd.to_numeric(df['Latitude'], errors='coerce').round(6)
    df['lon_round'] = pd.to_numeric(df['Longitude'], errors='coerce').round(6)

    df_location['lat_round'] = pd.to_numeric(df_location['latitude'], errors='coerce').round(6)
    df_location['lon_round'] = pd.to_numeric(df_location['longitude'], errors='coerce').round(6)

    # joinen vanuit DimLocation
    df = df.merge(
        df_location[['location_key', 'latitude', 'longitude', 'postal_code', 'province', 'lat_round', 'lon_round']],
        how='left',
        on=['lat_round', 'lon_round']
    )

    # checken of er een kolom 
    if 'WeatherStationID' not in df.columns:
        print("Geen kolom WeatherStationID gevonden")
        return

    # pk toevoegen als auto-increment
    df['WeatherStationKey'] = range(1, len(df) + 1)


    df_final = pd.DataFrame({
        'WeatherStationKey': df['WeatherStationKey'],
        'WeatherStationID': df['WeatherStationID'],
        'Name': df['Name'],
        'Point': df['Point'] if 'Point' in df.columns else None,
        'location_key': df['location_key'],
        'Altitude': df['Altitude'] if 'Altitude' in df.columns else None,
        'latitude': df['latitude'],
        'longitude': df['longitude'],
        'province': df['province'],
        'zipcode': df['postal_code']
    })

    # verwijder dupes
    df_final = df_final.drop_duplicates(subset=['latitude', 'longitude']).reset_index(drop=True)

    try:
        df_final.to_sql('DimWeatherStation', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df_final)} weerstations toegevoegd aan DimWeatherstation")
    except Exception as e:
        print(f"Fout bij wegschrijven DimWeatherstation: {e}")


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

    # Voeg department_key toe als auto-increment (startend vanaf 1)
    df_unique['department_key'] = range(1, len(df_unique) + 1)
    
    # Data in database steken
    try:
        df_unique.to_sql('DimDepartment', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df_unique)} departmenten toegevoegd")
    except Exception as e:
        print(f"Fout bij wegschrijven: {e}")


def fill_DimBlueBikeLocation(engine):
    """Vul DimBlueBikeLocation met blue bike locaties, gekoppeld aan DimLocation."""
    csv_files = glob.glob("data/bluebike_locations_*.csv")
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
    })

    # Dedupliceer op id
    df_final = df_final.drop_duplicates(subset=['id']).reset_index(drop=True)

    try:
        df_final.to_sql('DimBlueBikeLocation', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df_final)} blue bike locaties toegevoegd aan DimBlueBikeLocation")
    except Exception as e:
        print(f"Fout bij wegschrijven DimBlueBikeLocation: {e}")


def fill_DimEmployee(engine):
    """Vul DimEmployee met werknemers uit het mobiliteitsbestand."""
    bestanden = glob.glob("data/fietsvergoedingen_personeel_HOGENT_*.csv")
    if not bestanden:
        print("Geen werknemersbestand gevonden")
        return

    # haal meest recent bestand op
    bestand = max(bestanden, key=os.path.getctime)
    print(f"Bestand gevonden: {os.path.basename(bestand)}")


    df = pd.read_csv(bestand, sep=";")
    print(f"{len(df)} rijen ingelezen, kolommen: {list(df.columns)}")

    if "ID" not in df.columns:
        print(f"Kolom 'ID' niet gevonden. Kolommen: {list(df.columns)}")
        return

    # Zoek de postcode kolom
    zip_col = None
    for c in df.columns:
        if "postcode" in c.lower():
            zip_col = c
            break

    if zip_col is None:
        print(f"Geen postcode kolom gevonden. Kolommen: {list(df.columns)}")
        return

    # Province uit postcode berekenen
    def province_from_postal_code(pc):
        try:
            pc = int(pc) # pc naar int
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

    # Bouw de employee tabel
    df_emp = pd.DataFrame({
        "employee_key": pd.to_numeric(df["ID"], errors="coerce"),
        "employee_id": pd.to_numeric(df["ID"], errors="coerce"),
        "department_name": df["Entiteit"] if "Entiteit" in df.columns else None,
        "zipcode": pd.to_numeric(df[zip_col], errors="coerce"),
        "entity": df["Entiteit"] if "Entiteit" in df.columns else None,
        "head_campus": df["Hoofdcampus"] if "Hoofdcampus" in df.columns else None,
    })

    # Drop rijen zonder key of zipcode zorgt dat er geen null values in de db komen 
    df_emp = df_emp.dropna(subset=["employee_key", "zipcode"])
    df_emp["employee_key"] = df_emp["employee_key"].astype(int) 
    df_emp["employee_id"] = df_emp["employee_id"].astype(int)
    df_emp["zipcode"] = df_emp["zipcode"].astype(int)

    # Province berekenen uit postcode
    df_emp["province"] = df_emp["zipcode"].apply(province_from_postal_code)

    # max characters plaatsen 
    df_emp["department_name"] = df_emp["department_name"].astype(str).str[:100]
    df_emp["entity"] = df_emp["entity"].astype(str).str[:100]
    df_emp["head_campus"] = df_emp["head_campus"].astype(str).str[:50]

    # Dedupliceer: 1 rij per werknemer (eerste voorkomen)
    df_emp = df_emp.drop_duplicates(subset=["employee_key"]).reset_index(drop=True)
    df_emp = df_emp.dropna(subset=["employee_key"])
    df_emp = df_emp[df_emp["employee_key"] > 0]

    print(f"{len(df_emp)} unieke werknemers gevonden")
    print(f"NULL employee_keys: {df_emp['employee_key'].isna().sum()}")
    print(f"Duplicate employee_keys: {df_emp['employee_key'].duplicated().sum()}")

    try:
        # Verwijder eerst fact data (FK constraint), dan dimensie en voeg nieuwe data toe erna
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM FactBikeKilometersEmployees"))
            conn.execute(text("DELETE FROM DimEmployee"))

        df_emp.to_sql("DimEmployee", engine, if_exists="append", index=False)
        print(f"Gelukt! {len(df_emp)} werknemers toegevoegd aan DimEmployee")
    except Exception as e:
        print(f"Fout bij wegschrijven DimEmployee: {e}")


def fill_DimTrainstation(engine):
    """Vul DimTrainstation met unieke NMBS-stations die een Blue-bike locatie binnen 500m hebben."""

    # alles in lowercase
    def normalize_columns(df):
        df = df.copy()
        df.columns = [str(c).strip().lower() for c in df.columns]
        return df

    def pick_col(df, candidates):
        for col in candidates:
            if col in df.columns:
                return col
        return None

    def clean_text(value):
        if pd.isna(value):
            return None
        value = str(value).strip()
        return value if value and value.lower() not in {"nan", "none", "null"} else None


    bluebike_nmbs_files = glob.glob("data/bluebike_nmbs_500m_*.csv")
    nmbs_files = glob.glob("data/nmbs_stations_*.csv")

    if not bluebike_nmbs_files or not nmbs_files:
        print("Geen geldig bestand gevonden...")
        return

    link_file = max(bluebike_nmbs_files, key=os.path.getctime)
    station_file = max(nmbs_files, key=os.path.getctime)

    df_link = normalize_columns(pd.read_csv(link_file))
    df_station = normalize_columns(pd.read_csv(station_file))

    link_station_id_col = pick_col(df_link, ["station_id"])
    link_station_name_col = pick_col(df_link, ["station_naam", "station_name", "name"])

    station_id_col = pick_col(df_station, ["id", "station_id"])
    station_name_col = pick_col(df_station, ["name", "station_name", "station_naam", "stop_name"])
    lat_col = pick_col(df_station, ["latitude", "lat", "stop_lat"])
    lon_col = pick_col(df_station, ["longitude", "lon", "lng", "stop_lon"])

    # controleren of alle benodigde kolommen gevonden zijn, anders stoppen met deze functie om fouten te voorkomen
    required = [link_station_id_col, link_station_name_col, station_id_col, station_name_col, lat_col, lon_col]
    if any(col is None for col in required):
        return

    df_link[link_station_id_col] = df_link[link_station_id_col].astype(str).str.strip()
    df_station[station_id_col] = df_station[station_id_col].astype(str).str.strip()

    # temp lookup table
    link_lookup = (
        df_link[[link_station_id_col, link_station_name_col]]
        .dropna()
        .drop_duplicates()
        .rename(columns={
            link_station_id_col: "station_id",
            link_station_name_col: "trainstation_name"
        })
    )

    # behoud enkel stations die in de link file staan, want we willen enkel stations met een blue bike locatie in de buurt
    df = df_station[df_station[station_id_col].isin(link_lookup["station_id"])].copy()
    df["station_id"] = df[station_id_col].astype(str).str.strip()
    df = df.merge(link_lookup, on="station_id", how="left")

    df["trainstation_name"] = df["trainstation_name"].combine_first(df[station_name_col].apply(clean_text))
    df["latitude"] = pd.to_numeric(df[lat_col], errors="coerce").round(6)
    df["longitude"] = pd.to_numeric(df[lon_col], errors="coerce").round(6)

    # Load DimLocation with all its location data
    with engine.connect() as conn:
        dim_loc = pd.read_sql_query(text("SELECT * FROM DimLocation"), conn)

    
    dim_loc = normalize_columns(dim_loc)
    loc_lat = pick_col(dim_loc, ["latitude", "lat"])
    loc_lon = pick_col(dim_loc, ["longitude", "lon", "lng"])
    loc_muni = pick_col(dim_loc, ["municipality", "gemeente"])
    loc_prov = pick_col(dim_loc, ["province", "provincie"])

    if not all([loc_lat, loc_lon, loc_muni, loc_prov]):
        print(f"DimLocation kolommen niet gevonden: {list(dim_loc.columns)}")
        return


    dim_loc["_lat"] = pd.to_numeric(dim_loc[loc_lat], errors="coerce")
    dim_loc["_lon"] = pd.to_numeric(dim_loc[loc_lon], errors="coerce")
    dim_loc["_muni"] = dim_loc[loc_muni].apply(clean_text)
    dim_loc["_prov"] = dim_loc[loc_prov].apply(clean_text)
    dim_loc = dim_loc.dropna(subset=["_lat", "_lon", "_prov"]).reset_index(drop=True)

    # For each train station find nearest DimLocation
    def nearest_location(row):
        if pd.isna(row["latitude"]) or pd.isna(row["longitude"]) or dim_loc.empty:
            return pd.Series([None, None])

    # bereken de afstand en vergelijk met alle locaties uit DimLocation en pak dichtsbijzijnde
        d = (dim_loc["_lat"] - row["latitude"]) ** 2 + (dim_loc["_lon"] - row["longitude"]) ** 2
        nearest = dim_loc.loc[d.idxmin()]
        return pd.Series([nearest["_muni"], nearest["_prov"]])

    # voeg gemeente en provincie toe aan de stations via de nearest_location functie
    df[["municipality", "province"]] = df.apply(nearest_location, axis=1)

    # verwijder dupes of NaN en sorteer naam op alfabet
    df = df.dropna(subset=["trainstation_name", "latitude", "longitude"])
    df = df[df["trainstation_name"].str.strip() != ""]
    df = df.drop_duplicates(subset=["latitude", "longitude"])
    df = df.drop_duplicates(subset=["trainstation_name"])
    df = df.sort_values("trainstation_name").reset_index(drop=True)

    # auto increment
    df["trainstation_key"] = range(1, len(df) + 1)

    df_final = df[
    [
        "station_id",
        "trainstation_name",
        "latitude",
        "longitude",
        "municipality",
        "province",
    ]
        ].copy()

    # Rename
    df_final = df_final.rename(columns={"station_id": "trainstation_id"})

    # Add zipcode column 
    df_final["zipcode"] = None

    print(df_final["province"].value_counts(dropna=False))
    
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM DimTrainstation"))

    # tabel vullen
    df_final.to_sql("DimTrainstation", engine, if_exists="append", index=False)


def fill_DimCountingPoint(engine):


    """Vul DimCountingPoint met telpalen, gekoppeld aan DimLocation."""
    import re

    # om te weten welke separator gebruikt word
    def read_csv_auto(path):
        with open(path, "r", encoding="utf-8-sig") as f:
            header = f.readline()
        sep = ";" if header.count(";") >= header.count(",") else ","
        return pd.read_csv(path, sep=sep)

    # kolom namen deftig formatteren
    def snake(col):
        col = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", str(col))
        return (
            str(col)
            .strip()
            .lower()
            .replace(" ", "_")
            .replace("-", "_")
            .replace("/", "_")
        )

    
    def clean_value(value):
        if pd.isna(value):
            return None
        txt = str(value).strip()
        if txt in ("", "nan", "None", "<NA>"):
            return None
        return txt


    def clean_series(series):
        return series.apply(clean_value)

    # lowercase maken en tekens weg 
    def normalize_key(value):
        txt = clean_value(value)
        if txt is None:
            return None
        txt = txt.lower()
        txt = txt.replace("’", "'").replace("`", "'")
        txt = txt.replace("_", " ").replace("-", " ")
        txt = re.sub(r"\s+", " ", txt).strip()
        return txt if txt else None


    def canonical_province(value):
        province_map = {
            "antwerpen": "Antwerpen",
            "antwerp": "Antwerpen",
            "provincie antwerpen": "Antwerpen",
            "province antwerpen": "Antwerpen",
            "west vlaanderen": "West-Vlaanderen",
            "west-vlaanderen": "West-Vlaanderen",
            "provincie west vlaanderen": "West-Vlaanderen",
            "province west vlaanderen": "West-Vlaanderen",
            "oost vlaanderen": "Oost-Vlaanderen",
            "oost-vlaanderen": "Oost-Vlaanderen",
            "provincie oost vlaanderen": "Oost-Vlaanderen",
            "province oost vlaanderen": "Oost-Vlaanderen",
            "vlaams brabant": "Vlaams-Brabant",
            "vlaams-brabant": "Vlaams-Brabant",
            "provincie vlaams brabant": "Vlaams-Brabant",
            "province vlaams brabant": "Vlaams-Brabant",
            "limburg": "Limburg",
            "provincie limburg": "Limburg",
            "province limburg": "Limburg",
        }

        # als key in value zit, return province, anders None
        key = normalize_key(value)
        if not key:
            return None

        for needle, province in province_map.items():
            if needle in key:
                return province

        return None


    def province_from_postal_code(postal_code):
        if pd.isna(postal_code):
            return None

        try:
            pc = int(postal_code)
        except Exception:
            return None

        if 1500 <= pc <= 1999:
            return "Vlaams-Brabant"
        if 2000 <= pc <= 2999:
            return "Antwerpen"
        if 3000 <= pc <= 3499:
            return "Vlaams-Brabant"
        if 3500 <= pc <= 3999:
            return "Limburg"
        if 8000 <= pc <= 8999:
            return "West-Vlaanderen"
        if 9000 <= pc <= 9999:
            return "Oost-Vlaanderen"

        return None

    # plaats naam halen uit counting point name
    def extract_place_from_name(name):
        txt = clean_value(name)
        if txt is None:
            return None

        if " - " in txt:
            return txt.split(" - ")[0].strip()

        txt = re.split(r"\s+(?:F|FR|R|N)\d+\b", txt, maxsplit=1)[0].strip()
        return txt or None


    def mode_or_none(series):
        s = series.dropna()
        if len(s) == 0:
            return None
        m = s.mode()
        if len(m) == 0:
            return None
        return m.iloc[0]

    # kolommen klaarmaken door ze te formatteren
    def prepare(df):
        df = df.copy()
        df.columns = [snake(c) for c in df.columns]

        rename_map = {
            "countingpointid": "counting_point_id",
            "counting_pointid_": "counting_point_id",
            "countingpointname": "counting_point_name",
            "counting_pointname": "counting_point_name",
            "name": "counting_point_name",
            "postalcode": "postal_code",
            "postcode": "postal_code",
            "zipcode": "postal_code",
            "zip_code": "postal_code",
            "gemeente": "municipality",
            "city": "municipality",
            "municipality_name": "municipality",
            "hoofdgemeente": "main_municipality",
            "fusiegemeente": "main_municipality",
            "main_municipality_name": "main_municipality",
            "provincie": "province",
            "province_name": "province",
            "provincie_naam": "province",
            "firstdata": "first_data",
            "domainname": "domain_name",
            "domainid": "domain_id",
            "beschrijving": "description",
            "customid": "custom_id",
        }

        df = df.rename(columns=rename_map)

        needed = [
            "id",
            "counting_point_id",
            "counting_point_name",
            "latitude",
            "longitude",
            "postal_code",
            "municipality",
            "main_municipality",
            "province",
            "first_data",
            "granularity",
            "directional",
            "direction_name_in",
            "direction_name_out",
            "domain_id",
            "domain_name",
            "description",
            "custom_id",
        ]

        for col in needed:
            if col not in df.columns:
                df[col] = None

        return df
    
    # key maken gebaseerd op id             
    def build_counting_point_key(df):
        return pd.to_numeric(
            df["counting_point_id"].combine_first(df["id"]),
            errors="coerce"
        ).astype("Int64")

    main_file = "data/lijst_telpalen.csv"
    loc_file = "data/telpalen_loc.csv"

    if not os.path.exists(main_file) and not os.path.exists(loc_file):
        print("Geen telpalen bestand gevonden")
        return

    if os.path.exists(main_file):
        main = prepare(read_csv_auto(main_file))
        print(f"{len(main)} telpalen ingelezen uit {os.path.basename(main_file)}")
    else:
        main = prepare(read_csv_auto(loc_file))
        print(f"{len(main)} telpalen ingelezen uit {os.path.basename(loc_file)}")

    if os.path.exists(loc_file):
        loc = prepare(read_csv_auto(loc_file))
        print(f"{len(loc)} telpaal-locaties ingelezen uit {os.path.basename(loc_file)}")
    else:
        loc = main.copy()

    # counting point key maken
    main["counting_point_key"] = build_counting_point_key(main)
    loc["counting_point_key"] = build_counting_point_key(loc)

    main["join_key"] = main["counting_point_key"]
    loc["join_key"] = loc["counting_point_key"]

    loc_merge_cols = [
        "join_key",
        "counting_point_name",
        "latitude",
        "longitude",
        "postal_code",
        "municipality",
        "main_municipality",
        "province",
        "first_data",
        "granularity",
        "directional",
        "domain_id",
        "domain_name",
        "description",
    ]

    # combineer om dupes weg te doen
    df = main.merge(
        loc[loc_merge_cols],
        on="join_key",
        how="left",
        suffixes=("", "_loc")
    )

    
    for col in [
        "counting_point_name",
        "latitude",
        "longitude",
        "postal_code",
        "municipality",
        "main_municipality",
        "province",
        "first_data",
        "granularity",
        "directional",
        "domain_id",
        "domain_name",
        "description",
    ]:
        # als er data mist opvullen van loc
        loc_col = f"{col}_loc"
        if loc_col in df.columns:
            df[col] = df[col].combine_first(df[loc_col])
            df = df.drop(columns=[loc_col])


    telpalen_map = "data-telpalen"
    richtingen = {}

    # richtingen uit de telpalen halen 
    if os.path.exists(telpalen_map):
        telpalen_bestanden = glob.glob(os.path.join(telpalen_map, "*.csv"))
        print(f"  {len(telpalen_bestanden)} telpalen bestanden gevonden in {telpalen_map}")

        for bestand_pad in telpalen_bestanden:
            try:
                basename = os.path.basename(bestand_pad).lower()
                if "loc" in basename or "lijst" in basename:
                    continue

                df_tel = pd.read_csv(bestand_pad, nrows=1)
                if df_tel.empty:
                    continue

                name_no_ext = os.path.splitext(os.path.basename(bestand_pad))[0]
                matches = re.findall(r"\d+", name_no_ext)
                if not matches:
                    continue

                telpunt_id = matches[-1]

                lower_cols = {c.lower(): c for c in df_tel.columns}
                in_col = lower_cols.get("directionnamein")
                out_col = lower_cols.get("directionnameout")

                richtingen[telpunt_id] = {
                    "direction_name_in": df_tel[in_col].iloc[0] if in_col else None,
                    "direction_name_out": df_tel[out_col].iloc[0] if out_col else None,
                }

            except Exception as e:
                print(f"    Fout bij lezen {bestand_pad}: {e}")

        print(f"  Richtingen gevonden voor {len(richtingen)} telpalen")
    else:
        print(f"  Map {telpalen_map} niet gevonden")

    df["counting_point_key"] = build_counting_point_key(df)

    # richtingen toevoegen aan df als ze gevonden zijn 
    if richtingen:
        df["direction_name_in"] = df["counting_point_key"].astype("Int64").astype(str).map(
            {k: v["direction_name_in"] for k, v in richtingen.items()}
        )
        df["direction_name_out"] = df["counting_point_key"].astype("Int64").astype(str).map(
            {k: v["direction_name_out"] for k, v in richtingen.items()}
        )

    # data schoonmaken en formatteren 
    for col in [
        "counting_point_name",
        "first_data",
        "granularity",
        "domain_name",
        "description",
        "municipality",
        "main_municipality",
        "province",
        "direction_name_in",
        "direction_name_out",
    ]:
        if col in df.columns:
            df[col] = clean_series(df[col])



    df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce").round(6)
    df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce").round(6)
    df["postal_code"] = pd.to_numeric(df["postal_code"], errors="coerce").astype("Int64")
    df["directional"] = pd.to_numeric(df["directional"], errors="coerce")
    df["domain_id"] = pd.to_numeric(df["domain_id"], errors="coerce").astype("Int64")


    df["counting_point_name"] = df["counting_point_name"].combine_first(df["description"])
    df["description"] = df["description"].combine_first(df["counting_point_name"])

    # pak de bestaande locaties uit DimLocation 
    try:
        dim_loc = pd.read_sql(
            """
            SELECT
                location_key,
                latitude,
                longitude,
                postal_code,
                municipality,
                main_municipality,
                province
            FROM DimLocation
            """,
            engine,
        )
    except Exception:
        dim_loc = pd.DataFrame(columns=[
            "location_key",
            "latitude",
            "longitude",
            "postal_code",
            "municipality",
            "main_municipality",
            "province",
        ])
        
    
    if len(dim_loc) > 0:
        dim_loc["latitude"] = pd.to_numeric(dim_loc["latitude"], errors="coerce").round(6)
        dim_loc["longitude"] = pd.to_numeric(dim_loc["longitude"], errors="coerce").round(6)
        dim_loc["postal_code"] = pd.to_numeric(dim_loc["postal_code"], errors="coerce").astype("Int64")
        dim_loc["municipality"] = clean_series(dim_loc["municipality"])
        dim_loc["main_municipality"] = clean_series(dim_loc["main_municipality"])
        dim_loc["province"] = clean_series(dim_loc["province"])

    ref = pd.concat([
        loc[["municipality", "main_municipality", "province", "postal_code"]].copy(),
        dim_loc[["municipality", "main_municipality", "province", "postal_code"]].copy(),
        df[["municipality", "main_municipality", "province", "postal_code"]].copy(),
    ], ignore_index=True)

    ref["municipality"] = clean_series(ref["municipality"])
    ref["main_municipality"] = clean_series(ref["main_municipality"])
    ref["province"] = ref["province"].apply(canonical_province)
    ref["province"] = ref["province"].combine_first(
        ref["postal_code"].apply(province_from_postal_code)
    )

    canonical_name_map = {}

    for col in ["municipality", "main_municipality"]:
        for val in ref[col].dropna():
            key = normalize_key(val)
            if key and key not in canonical_name_map:
                canonical_name_map[key] = clean_value(val)

    province_rows = []
    for _, row in ref.dropna(subset=["province"]).iterrows():
        for raw_name in [row["municipality"], row["main_municipality"]]:
            key = normalize_key(raw_name)
            val = clean_value(raw_name)
            if key and val:
                province_rows.append((key, val, row["province"]))

    province_ref = pd.DataFrame(
        province_rows,
        columns=["municipality_key", "municipality_name", "province"]
    )

    municipality_province_map = {}
    municipality_display_map = {}

    if len(province_ref) > 0:
        municipality_province_map = (
            province_ref
            .groupby("municipality_key")["province"]
            .agg(mode_or_none)
            .dropna()
            .to_dict()
        )

        municipality_display_map = (
            province_ref
            .groupby("municipality_key")["municipality_name"]
            .agg(mode_or_none)
            .dropna()
            .to_dict()
        )

    # zoekt de beste naam voor gemeente
    def canonical_municipality(municipality, main_municipality=None, name=None):
        name_candidate = clean_value(extract_place_from_name(name))
        municipality_candidate = clean_value(municipality)
        main_candidate = clean_value(main_municipality)

        for candidate in [name_candidate, municipality_candidate, main_candidate]:
            key = normalize_key(candidate)
            if key and key in canonical_name_map:
                return municipality_display_map.get(key, canonical_name_map[key])

        for candidate in [municipality_candidate, main_candidate, name_candidate]:
            if candidate:
                return candidate

        return None

    # zoekt provincie op basis van gemeente naam
    def province_from_municipality(name):
        key = normalize_key(name)
        if not key:
            return None
        return municipality_province_map.get(key)


    df["municipality"] = [
        canonical_municipality(m, mm, n)
        for m, mm, n in zip(df["municipality"], df["main_municipality"], df["counting_point_name"])
    ]

    df["main_municipality"] = [
        canonical_municipality(mm, m, None)
        for mm, m in zip(df["main_municipality"], df["municipality"])
    ]

    df["main_municipality"] = df["main_municipality"].combine_first(df["municipality"])
    df["municipality"] = df["municipality"].combine_first(df["main_municipality"])

    df["province"] = df["province"].apply(canonical_province)
    df["province"] = df["province"].combine_first(df["municipality"].apply(province_from_municipality))
    df["province"] = df["province"].combine_first(df["main_municipality"].apply(province_from_municipality))
    df["province"] = df["province"].combine_first(df["domain_name"].apply(canonical_province))
    df["province"] = df["province"].combine_first(df["description"].apply(canonical_province))
    df["province"] = df["province"].combine_first(df["postal_code"].apply(province_from_postal_code))

    # controleren
    df["lat_round"] = df["latitude"]
    df["lon_round"] = df["longitude"]

    if len(dim_loc) > 0:
        dim_loc["lat_round"] = dim_loc["latitude"]
        dim_loc["lon_round"] = dim_loc["longitude"]

        dim_loc_match = (
            dim_loc
            .drop_duplicates(subset=["lat_round", "lon_round"])
            .reset_index(drop=True)
        )

        df = df.merge(
            dim_loc_match[[
                "location_key",
                "postal_code",
                "municipality",
                "main_municipality",
                "province",
                "lat_round",
                "lon_round",
            ]],
            on=["lat_round", "lon_round"],
            how="left",
            suffixes=("", "_dimloc"),
        )

        for col in ["postal_code", "municipality", "main_municipality", "province"]:
            dim_col = f"{col}_dimloc"
            if dim_col in df.columns:
                if col == "province":
                    df[dim_col] = df[dim_col].apply(canonical_province)
                else:
                    df[dim_col] = clean_series(df[dim_col])
                df[col] = df[col].combine_first(df[dim_col])
                df = df.drop(columns=[dim_col])
    else:
        df["location_key"] = None

    overrides_file = "data/telpalen_overrides.csv"
    if os.path.exists(overrides_file):
        overrides = read_csv_auto(overrides_file)
        overrides.columns = [snake(c) for c in overrides.columns]

        if "counting_point_key" not in overrides.columns:
            if "counting_point_id" in overrides.columns:
                overrides["counting_point_key"] = overrides["counting_point_id"]
            elif "id" in overrides.columns:
                overrides["counting_point_key"] = overrides["id"]

        keep_cols = ["counting_point_key"]
        for col in ["municipality", "main_municipality", "province"]:
            if col in overrides.columns:
                keep_cols.append(col)

        overrides = overrides[keep_cols].copy()
        overrides["counting_point_key"] = pd.to_numeric(overrides["counting_point_key"], errors="coerce").astype("Int64")

        for col in ["municipality", "main_municipality"]:
            if col in overrides.columns:
                overrides[col] = clean_series(overrides[col])

        if "province" in overrides.columns:
            overrides["province"] = overrides["province"].apply(canonical_province)

        df = df.merge(
            overrides,
            on="counting_point_key",
            how="left",
            suffixes=("", "_override")
        )

        for col in ["municipality", "main_municipality", "province"]:
            override_col = f"{col}_override"
            if override_col in df.columns:
                df[col] = df[override_col].combine_first(df[col])
                df = df.drop(columns=[override_col])

    df = df.dropna(subset=["counting_point_key", "latitude", "longitude"]).copy()

    missing = df[df["location_key"].isna()][[
        "latitude",
        "longitude",
        "postal_code",
        "municipality",
        "main_municipality",
        "province",
        "lat_round",
        "lon_round",
    ]].drop_duplicates(subset=["lat_round", "lon_round"])

    if len(missing) > 0:
        next_key = int(dim_loc["location_key"].max()) + 1 if len(dim_loc) > 0 else 1

        df_insert = pd.DataFrame({
            "location_key": range(next_key, next_key + len(missing)),
            "latitude": missing["latitude"].values,
            "longitude": missing["longitude"].values,
            "postal_code": missing["postal_code"].values,
            "municipality": missing["municipality"].values,
            "main_municipality": missing["main_municipality"].values,
            "province": missing["province"].values,
        })

        try:
            df_insert.to_sql("DimLocation", engine, if_exists="append", index=False)
            print(f"  {len(df_insert)} nieuwe locaties toegevoegd aan DimLocation")
        except Exception as e:
            print(f"  Fout bij toevoegen locaties: {e}")
            return

    df_location = pd.read_sql(
        "SELECT location_key, latitude, longitude FROM DimLocation",
        engine
    )
    df_location["lat_round"] = pd.to_numeric(df_location["latitude"], errors="coerce").round(6)
    df_location["lon_round"] = pd.to_numeric(df_location["longitude"], errors="coerce").round(6)

    df = df.drop(columns=["location_key"], errors="ignore")
    df = df.merge(
        df_location[["location_key", "lat_round", "lon_round"]],
        on=["lat_round", "lon_round"],
        how="left"
    )

    if df["location_key"].isna().any():
        missing_count = df["location_key"].isna().sum()
        print(f"WAARSCHUWING: {missing_count} telpalen niet gekoppeld aan DimLocation")
        df = df.dropna(subset=["location_key"])

    df["location_key"] = df["location_key"].astype(int)

    try:
        db_columns = pd.read_sql(
            """
            SELECT COLUMN_NAME, DATA_TYPE
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_NAME = 'DimCountingPoint'
            """,
            engine
        )
        db_types = dict(zip(db_columns["COLUMN_NAME"], db_columns["DATA_TYPE"]))
    except Exception:
        db_types = {}

    id_col = None
    for candidate in ["counting_point_key", "counting_point_id", "id"]:
        if candidate in df.columns:
            id_col = candidate
            break

    if id_col is None:
        print(f"Geen ID kolom gevonden. Kolommen: {list(df.columns)}")
        return

    df_final = pd.DataFrame({
        "counting_point_key": pd.to_numeric(df[id_col], errors="coerce").astype("Int64"),
        "location_key": pd.to_numeric(df["location_key"], errors="coerce").astype("Int64"),
    })

    optional_mappings = {
        "counting_point_name": ["counting_point_name"],
        "first_data": ["first_data"],
        "granularity": ["granularity"],
        "directional": ["directional"],
        "direction_name_in": ["direction_name_in"],
        "direction_name_out": ["direction_name_out"],
        "domain_id": ["domain_id"],
        "domain_name": ["domain_name"],
        "description": ["description"],
        "municipality": ["municipality"],
        "province": ["province"],
    }

    for target_col, source_candidates in optional_mappings.items():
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

    for col in df_final.columns:
        if col not in db_types:
            continue

        db_type = str(db_types[col]).lower()

        if db_type in ("int", "bigint", "smallint", "tinyint"):
            df_final[col] = pd.to_numeric(df_final[col], errors="coerce").astype("Int64")
        elif db_type in ("float", "real", "decimal", "numeric"):
            df_final[col] = pd.to_numeric(df_final[col], errors="coerce")
        elif db_type in ("bit",):
            df_final[col] = pd.to_numeric(df_final[col], errors="coerce").astype("Int64")
        elif db_type in ("nvarchar", "varchar", "nchar", "char", "ntext", "text"):
            df_final[col] = clean_series(df_final[col])
        elif db_type in ("datetime", "datetime2", "date"):
            df_final[col] = pd.to_datetime(df_final[col], errors="coerce")

    df_final["municipality"] = clean_series(df_final["municipality"])
    df_final["province"] = clean_series(df_final["province"])

    df_final = df_final.dropna(subset=["counting_point_key", "location_key"]).copy()
    df_final = df_final.drop_duplicates(subset=["counting_point_key"]).reset_index(drop=True)

    print(f"  {len(df_final)} telpalen klaar om weg te schrijven")
    print(f"  NULL province: {df_final['province'].isna().sum()}")
    print(df_final["province"].value_counts(dropna=False))

    try:
        df_final.to_sql("DimCountingPoint", engine, if_exists="append", index=False)
        print(f"Gelukt! {len(df_final)} telpalen toegevoegd aan DimCountingPoint")
    except Exception as e:
        print(f"Fout bij wegschrijven DimCountingPoint: {e}")

# ===================== FACT TABLES =====================

def fill_FactMeteo(engine):
    """Vul FactMeteo met weerdata uit aws_1day.csv."""
    bestand = "data/aws_1day.csv"
    if not os.path.exists(bestand):
        print(f"Bestand niet gevonden: {bestand}")
        return

    try:
        df = pd.read_csv(bestand, sep=",")
        print(f"  {len(df)} rijen ingelezen uit {os.path.basename(bestand)}")
    except Exception as e:
        print(f"  Fout bij inlezen CSV: {e}")
        return

    # weg doen onnodige data
    df = df.drop(["FID", "the_geom", "qc_flags"], axis=1, errors="ignore")


    try: # haal data uit dim tables 
        df_weatherstation = pd.read_sql(
            "SELECT WeatherStationKey, WeatherStationID, Name FROM DimWeatherstation",
            engine
        )

        df_date = pd.read_sql(
            """
            SELECT date_key
            FROM DimDate
            WHERE date_key BETWEEN 20200101 AND 20251231
            """,
            engine
        )

        df_time = pd.read_sql("SELECT time_key FROM DimTime", engine)
    except Exception as e:
        print(f"  Fout bij ophalen dimensietabellen: {e}")
        return

    if "code" not in df.columns:
        print("  Kolom 'code' niet gevonden in aws_1day.csv")
        return

    df["code"] = df["code"].astype(str)
    df_weatherstation["WeatherStationID"] = df_weatherstation["WeatherStationID"].astype(str)

    # weatherstationID van DimWeatherstation koppelen om enkel data te hebben van stations die we in DimWeatherstation hebben staan
    df = df.merge(
        df_weatherstation,
        how="inner",
        left_on="code",
        right_on="WeatherStationID" 
    )

    print(f"  {len(df)} rijen na merge met DimWeatherstation")

    if len(df) == 0:
        print("  Geen matches met weerstations!")
        return

    if "timestamp" not in df.columns:
        print("  Kolom 'timestamp' niet gevonden in aws_1day.csv")
        return

    df["timestamp"] = df["timestamp"].astype(str)

    df["DateKey"] = (
        df["timestamp"].str[0:4] +
        df["timestamp"].str[5:7] +
        df["timestamp"].str[8:10]
    )
    df["DateKey"] = pd.to_numeric(df["DateKey"], errors="coerce")

    df["TimeKey"] = (
        df["timestamp"].str[11:13] +
        df["timestamp"].str[14:16] +
        df["timestamp"].str[17:19]
    )
    df["TimeKey"] = pd.to_numeric(df["TimeKey"], errors="coerce")

    df = df.dropna(subset=["DateKey", "TimeKey"])
    df["DateKey"] = df["DateKey"].astype(int)
    df["TimeKey"] = df["TimeKey"].astype(int)

    df = df[df["DateKey"].isin(df_date["date_key"])]
    df = df[df["TimeKey"].isin(df_time["time_key"])]

    print(f"  {len(df)} rijen na filter op geldige datum/tijd")

    if len(df) == 0:
        print("  Geen geldige meteorijen na filter")
        return

    # rename columns
    df = df.rename(columns={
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
    })

    # Bewaar enkel nuttige bronkolommen
    keep_cols = [
        "WeatherStationKey",
        "Name",
        "DateKey",
        "TimeKey",
        "PrecipQuantity",
        "TempAvg",
        "TempMax",
        "TempMin",
        "TempGrassPt100Avg",
        "TempSoilAvg",
        "TempSoilAvg5cm",
        "TempSoilAvg10cm",
        "TempSoilAvg20cm",
        "TempSoilAvg50cm",
        "WindSpeed10m",
        "WindSpeedAvg30m",
        "WindGustsSpeed",
        "HumidityRelShelterAvg",
        "Pressure",
        "SunDuration",
        "ShortWaveFromSkyAvg",
        "SunIntAvg"
    ]

    keep_cols = [c for c in keep_cols if c in df.columns]
    df = df[keep_cols].copy()

    # Zorg voor 1 rij per station per datum uit de bron
    df = df.sort_values(["WeatherStationKey", "DateKey", "TimeKey"]).reset_index(drop=True)

    agg_map = {}
    for col in df.columns:
        if col in ["WeatherStationKey", "Name", "DateKey"]:
            continue
        agg_map[col] = "first"

    df_daily = df.groupby(["WeatherStationKey", "Name", "DateKey"], as_index=False).agg(agg_map)

    # Meest voorkomende TimeKey per station bepalen
    df_time_mode = (
        df.groupby(["WeatherStationKey", "TimeKey"])
        .size()
        .reset_index(name="cnt")
        .sort_values(["WeatherStationKey", "cnt", "TimeKey"], ascending=[True, False, True])
        .drop_duplicates(subset=["WeatherStationKey"])
        [["WeatherStationKey", "TimeKey"]]
        .rename(columns={"TimeKey": "DefaultTimeKey"})
        .reset_index(drop=True)
    )

    # Datum-spine maken per station 
    all_dates = sorted(df_date["date_key"].tolist())
    stations = df_weatherstation[["WeatherStationKey", "Name"]].drop_duplicates().reset_index(drop=True)

    spine_parts = []

    for _, row in stations.iterrows():
        station_key = row["WeatherStationKey"]
        station_name = str(row["Name"])

        if "DE HAAN" in station_name.upper():
            station_dates = all_dates[:300]
        else:
            station_dates = all_dates

        spine_parts.append(pd.DataFrame({
            "WeatherStationKey": station_key,
            "Name": station_name,
            "DateKey": station_dates
        }))

    df_spine = pd.concat(spine_parts, ignore_index=True)

    # Merge spine met echte dagmetingen om volledig tabel te krijge zonder gaps
    df_full = df_spine.merge(
        df_daily,
        how="left",
        on=["WeatherStationKey", "Name", "DateKey"]
    )

    # Default TimeKey toevoegen 
    df_full = df_full.merge(df_time_mode, how="left", on="WeatherStationKey")


    if "TimeKey" in df_full.columns:
        df_full["TimeKey"] = df_full["TimeKey"].fillna(df_full["DefaultTimeKey"])
    else:
        df_full["TimeKey"] = df_full["DefaultTimeKey"]

    df_full = df_full.drop(columns=["DefaultTimeKey"], errors="ignore")
    df_full = df_full.dropna(subset=["TimeKey"])

    df_full["TimeKey"] = pd.to_numeric(df_full["TimeKey"], errors="coerce")
    df_full = df_full.dropna(subset=["TimeKey"])
    df_full["TimeKey"] = df_full["TimeKey"].astype(int)

    # Finale dataframe voor db
    df_final = pd.DataFrame({
        "DateKey": df_full["DateKey"].astype(int),
        "date_key": df_full["DateKey"].astype(int),
        "TimeKey": df_full["TimeKey"].astype(int),
        "WeatherStationKey": df_full["WeatherStationKey"].astype(int),
        "PrecipQuantity": df_full["PrecipQuantity"] if "PrecipQuantity" in df_full.columns else None,
        "TempAvg": df_full["TempAvg"] if "TempAvg" in df_full.columns else None,
        "TempMax": df_full["TempMax"] if "TempMax" in df_full.columns else None,
        "TempMin": df_full["TempMin"] if "TempMin" in df_full.columns else None,
        "TempGrassPt100Avg": df_full["TempGrassPt100Avg"] if "TempGrassPt100Avg" in df_full.columns else None,
        "TempSoilAvg": df_full["TempSoilAvg"] if "TempSoilAvg" in df_full.columns else None,
        "TempSoilAvg5cm": df_full["TempSoilAvg5cm"] if "TempSoilAvg5cm" in df_full.columns else None,
        "TempSoilAvg10cm": df_full["TempSoilAvg10cm"] if "TempSoilAvg10cm" in df_full.columns else None,
        "TempSoilAvg20cm": df_full["TempSoilAvg20cm"] if "TempSoilAvg20cm" in df_full.columns else None,
        "TempSoilAvg50cm": df_full["TempSoilAvg50cm"] if "TempSoilAvg50cm" in df_full.columns else None,
        "WindSpeed10m": df_full["WindSpeed10m"] if "WindSpeed10m" in df_full.columns else None,
        "WindSpeedAvg30m": df_full["WindSpeedAvg30m"] if "WindSpeedAvg30m" in df_full.columns else None,
        "WindGustsSpeed": df_full["WindGustsSpeed"] if "WindGustsSpeed" in df_full.columns else None,
        "HumidityRelShelterAvg": df_full["HumidityRelShelterAvg"] if "HumidityRelShelterAvg" in df_full.columns else None,
        "Pressure": df_full["Pressure"] if "Pressure" in df_full.columns else None,
        "SunDuration": df_full["SunDuration"] if "SunDuration" in df_full.columns else None,
        "ShortWaveFromSkyAvg": df_full["ShortWaveFromSkyAvg"] if "ShortWaveFromSkyAvg" in df_full.columns else None,
        "SunIntAvg": df_full["SunIntAvg"] if "SunIntAvg" in df_full.columns else None
    })

    # dedupe pk
    df_final = df_final.drop_duplicates(
        subset=["DateKey", "WeatherStationKey"]
    ).reset_index(drop=True)

    print(f"  Finale kolommen: {list(df_final.columns)}")
    print(f"  {len(df_final)} records klaar om weg te schrijven")

    try:
        df_final.to_sql("FactMeteo", engine, if_exists="append", index=False)
        print(f"Gelukt! {len(df_final)} records toegevoegd aan FactMeteo")
    except Exception as e:
        print(f"Fout bij wegschrijven FactMeteo: {e}")


def fill_FactDepartmentHeadcount(engine):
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

    try:
        df_final.to_sql('FactDepartmentHeadcount', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df_final)} records toegevoegd aan FactDepartmentHeadcount")
    except Exception as e:
        print(f"Fout bij wegschrijven FactDepartmentHeadcount: {e}")


def fill_FactBlueBikeCounts(engine):
    """Vul FactBlueBikeCounts met beschikbare fietsen per locatie per tijdstip."""
    csv_files = sorted(glob.glob("data/bluebike_locations_*.csv"))
    if not csv_files:
        print("Geen blue bike CSV bestanden gevonden")
        return

    # Haal geldige foreign keys op
    geldige_loc = pd.read_sql("SELECT blue_bikes_location_key, id FROM DimBlueBikeLocation", engine)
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

    # Filter op geldige id en foreign keys
    df = df[df['id'].isin(geldige_loc['id'])]
    df = df[df['date_key'].isin(geldige_dates['date_key'])]
    df = df[df['time_key'].isin(geldige_times['time_key'])]

    df = df.merge(
        geldige_loc[['id', 'blue_bikes_location_key']],
        on='id',
        how='left'
    )

    # Bouw de finale dataframe

    df_final = pd.DataFrame({
        'date_key': df['date_key'],
        'time_key': df['time_key'],
        'blue_bikes_location_key': df['blue_bikes_location_key'],
        'blue_bikes_available': df['blue_bikes_available'],
        'bikes_in_use': df['max_capacity'] - df['blue_bikes_available']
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


def fill_FactBikeKilometersEmployees(engine):
 
    import glob
    import re
    from calendar import monthrange

    import pandas as pd
    from sqlalchemy import inspect, text

    # =========================
    # Helpers
   

    def log(msg):
        print(msg)

    def normalize_columns(columns):
        return (
            pd.Index(columns)
            .str.strip()
            .str.lower()
            .str.replace("\ufeff", "", regex=False)
            .str.replace(" ", "_", regex=False)
        )

    def read_csv_flexible(path):
        last_error = None
        for encoding in ["utf-8-sig", "utf-8", "cp1252", "latin1"]:
            try:
                df = pd.read_csv(path, sep=";", encoding=encoding, dtype=str)
                df.columns = normalize_columns(df.columns)
                return df
            except Exception as e:
                last_error = e
        raise last_error

    def to_int_or_none(value):
        if value is None:
            return None
        s = str(value).strip()
        if s == "" or s.lower() == "nan":
            return None
        try:
            return int(float(s))
        except Exception:
            return None

    def to_float_or_none(value):
        if value is None:
            return None
        s = str(value).strip()
        if s == "" or s.lower() == "nan":
            return None
        s = s.replace(",", ".")
        try:
            return float(s)
        except Exception:
            return None

    def parse_period(periode_raw):
        """
        Verwacht bv. 'apr/25' en geeft (jaar, maand) terug als ints.
        """
        if periode_raw is None:
            return None, None

        s = str(periode_raw).strip().lower()

        month_map = {
            "jan": 1,
            "feb": 2,
            "mrt": 3,
            "apr": 4,
            "mei": 5,
            "jun": 6,
            "jul": 7,
            "aug": 8,
            "sep": 9,
            "okt": 10,
            "nov": 11,
            "dec": 12,
        }

        m = re.fullmatch(r"([a-z]{3})\s*/\s*(\d{2})", s)
        if not m:
            return None, None

        maand_txt, jaar_txt = m.groups()
        maand = month_map.get(maand_txt)
        if maand is None:
            return None, None

        jaar = 2000 + int(jaar_txt)
        return jaar, maand

    def find_postcode_column(df):
        candidates = [
            "postcode_of_postcode_groep",
            "postcode",
        ]
        for c in candidates:
            if c in df.columns:
                return c

        dynamic = [c for c in df.columns if "postcode" in c]
        return dynamic[0] if dynamic else None

    def choose_employee_source_column(engine):
        """
        Zoek in DimEmployee een kolom die overeenkomt met de CSV-ID.
        """
        inspector = inspect(engine)
        cols = [c["name"] for c in inspector.get_columns("DimEmployee")]
        lower_to_actual = {c.lower(): c for c in cols}

        preferred = [
            "source_employee_id",
            "employee_id",
            "personnel_number",
            "personeelsnummer",
            "staff_id",
            "medewerker_id",
            "id",
        ]

        for col in preferred:
            if col in lower_to_actual and lower_to_actual[col].lower() != "employee_key":
                return lower_to_actual[col]

        return None

    def build_employee_map(engine):
        """
        Geeft mapping terug:
        csv_id -> employee_key
        """
        source_col = choose_employee_source_column(engine)

        if source_col is not None:
            safe_col = source_col.replace("]", "]]")
            query = f"""
                SELECT employee_key, [{safe_col}] AS source_employee_id
                FROM DimEmployee
            """
            df_emp = pd.read_sql(query, engine)

            if df_emp.empty:
                return {}, source_col

            df_emp["employee_key"] = pd.to_numeric(df_emp["employee_key"], errors="coerce")
            df_emp["source_employee_id"] = pd.to_numeric(df_emp["source_employee_id"], errors="coerce")
            df_emp = df_emp.dropna(subset=["employee_key", "source_employee_id"]).copy()
            df_emp["employee_key"] = df_emp["employee_key"].astype(int)
            df_emp["source_employee_id"] = df_emp["source_employee_id"].astype(int)

            emp_map = dict(zip(df_emp["source_employee_id"], df_emp["employee_key"]))
            return emp_map, source_col

        # Fallback: veronderstel CSV ID == employee_key
        df_emp = pd.read_sql("SELECT employee_key FROM DimEmployee", engine)

        if df_emp.empty:
            return {}, None

        df_emp["employee_key"] = pd.to_numeric(df_emp["employee_key"], errors="coerce")
        df_emp = df_emp.dropna(subset=["employee_key"]).copy()
        df_emp["employee_key"] = df_emp["employee_key"].astype(int)

        emp_map = dict(zip(df_emp["employee_key"], df_emp["employee_key"]))
        return emp_map, None

    # =========================
    # Start
    # =========================

    log("--- Stap 14: FactBikeKilometersEmployees ---")

    csv_files = sorted(glob.glob("data/fietsvergoedingen_personeel_HOGENT_*.csv"))
    if not csv_files:
        log("Geen fietsvergoeding-bestanden gevonden.")
        return

    log(f"{len(csv_files)} bestand(en) gevonden.")

    # =========================
    # Dimensies laden
    # =========================

    df_dep = pd.read_sql(
        "SELECT department_key, entity FROM DimDepartment",
        engine
    )
    df_transport = pd.read_sql(
        "SELECT transport_mode_key, transport_mode_name FROM DimTransportMode",
        engine
    )
    df_date = pd.read_sql(
        "SELECT date_key FROM DimDate",
        engine
    )
    df_loc = pd.read_sql(
        "SELECT location_key, postal_code FROM DimLocation",
        engine
    )

    if df_transport.empty:
        raise ValueError("DimTransportMode is leeg.")

    if df_date.empty:
        raise ValueError("DimDate is leeg.")

    if df_loc.empty:
        raise ValueError("DimLocation is leeg.")

    # Employee mapping
    emp_map, emp_source_col = build_employee_map(engine)
    if not emp_map:
        raise ValueError("DimEmployee bevat geen bruikbare werknemerssleutels.")

    if emp_source_col:
        log(f"Employee mapping via DimEmployee.{emp_source_col}")
    else:
        log("Geen aparte bron-ID kolom gevonden in DimEmployee; CSV ID wordt gelijkgesteld aan employee_key.")

    # Transportmodus fiets
    df_transport["transport_mode_name_norm"] = (
        df_transport["transport_mode_name"]
        .astype(str)
        .str.strip()
        .str.lower()
    )

    bike_match = df_transport[
        df_transport["transport_mode_name_norm"].str.contains(r"fiets|bike|bicycle", na=False)
    ]

    if bike_match.empty:
        raise ValueError("Geen fiets-transportmodus gevonden in DimTransportMode.")

    transport_mode_key = int(bike_match["transport_mode_key"].iloc[0])

    # Department map
    df_dep["entity_norm"] = (
        df_dep["entity"]
        .astype(str)
        .str.strip()
        .str.upper()
    )
    dep_map = dict(zip(df_dep["entity_norm"], df_dep["department_key"]))

    # Geldige dates
    valid_date_keys = set(
        pd.to_numeric(df_date["date_key"], errors="coerce")
        .dropna()
        .astype(int)
        .tolist()
    )

    if not valid_date_keys:
        raise ValueError("DimDate bevat geen geldige date_key waarden.")

    log(f"Date range in DimDate: {min(valid_date_keys)} -> {max(valid_date_keys)}")

    # Location map
    df_loc_valid = df_loc.dropna(subset=["postal_code"]).copy()
    df_loc_valid["postal_code"] = pd.to_numeric(df_loc_valid["postal_code"], errors="coerce")
    df_loc_valid = df_loc_valid.dropna(subset=["postal_code"]).copy()
    df_loc_valid["postal_code"] = df_loc_valid["postal_code"].astype(int)

    df_loc_unique = (
        df_loc_valid
        .sort_values("location_key")
        .drop_duplicates(subset=["postal_code"], keep="first")
    )

    loc_map = dict(zip(df_loc_unique["postal_code"], df_loc_unique["location_key"]))

    # =========================
    # Scan bronbestanden op missende dimensies
    # =========================

    all_csv_postcodes = set()
    all_csv_entities = set()

    for csv_file in csv_files:
        try:
            df_temp = read_csv_flexible(csv_file)
        except Exception as e:
            log(f"Kon bestand niet lezen: {csv_file} -> {e}")
            continue

        postcode_col = find_postcode_column(df_temp)
        if postcode_col:
            pcs = pd.to_numeric(df_temp[postcode_col], errors="coerce").dropna().astype(int)
            all_csv_postcodes.update(pcs.unique().tolist())

        if "entiteit" in df_temp.columns:
            ents = (
                df_temp["entiteit"]
                .dropna()
                .astype(str)
                .str.strip()
                .str.upper()
                .unique()
                .tolist()
            )
            all_csv_entities.update(ents)

    missing_postcodes = sorted(all_csv_postcodes - set(loc_map.keys()))
    missing_entities = sorted(all_csv_entities - set(dep_map.keys()))

    if missing_postcodes:
        log(f"Ontbrekende postcodes in DimLocation: {len(missing_postcodes)}")
        log(f"Eerste 20 ontbrekende postcodes: {missing_postcodes[:20]}")

    if missing_entities:
        log(f"Ontbrekende entiteiten in DimDepartment: {len(missing_entities)}")
        log(f"Eerste 20 ontbrekende entiteiten: {missing_entities[:20]}")

    # =========================
    # Bestaande facts ophalen
    # =========================

    df_existing = pd.read_sql(
        "SELECT employee_key, date_key FROM FactBikeKilometersEmployees",
        engine
    )

    existing_keys = set()
    if not df_existing.empty:
        df_existing["employee_key"] = pd.to_numeric(df_existing["employee_key"], errors="coerce")
        df_existing["date_key"] = pd.to_numeric(df_existing["date_key"], errors="coerce")
        df_existing = df_existing.dropna(subset=["employee_key", "date_key"]).copy()
        df_existing["employee_key"] = df_existing["employee_key"].astype(int)
        df_existing["date_key"] = df_existing["date_key"].astype(int)
        existing_keys = set(zip(df_existing["employee_key"], df_existing["date_key"]))

    # =========================
    # Verwerking
    # =========================

    total_inserted_all_files = 0
    total_missing_employee = 0
    total_missing_department = 0
    total_missing_location = 0
    total_invalid_dates = 0
    total_invalid_periods = 0
    total_duplicate_conflicts = 0

    missing_employee_ids_sample = set()
    missing_department_sample = set()
    missing_postcode_sample = set()
    invalid_period_sample = set()

    batch_size = 5000

    for csv_file in csv_files:
        log(f"Verwerk bestand: {csv_file}")

        try:
            df = read_csv_flexible(csv_file)
        except Exception as e:
            log(f"Bestand overgeslagen, kon niet gelezen worden: {e}")
            continue

        df = df.drop_duplicates().copy()

        required_cols = {"id", "entiteit", "periode"}
        missing_required = [c for c in required_cols if c not in df.columns]
        if missing_required:
            log(f"Bestand overgeslagen: ontbrekende kolommen {missing_required}")
            continue

        postcode_col = find_postcode_column(df)
        if not postcode_col:
            log(f"Bestand overgeslagen: geen postcodekolom gevonden in {csv_file}")
            continue

        day_cols_present = [c for c in df.columns if re.fullmatch(r"dag_\d{1,2}", c)]
        if not day_cols_present:
            log(f"Bestand overgeslagen: geen dag-kolommen gevonden in {csv_file}")
            continue

        # Relevante velden normaliseren
        df["id_num"] = pd.to_numeric(df["id"], errors="coerce")
        df[postcode_col] = pd.to_numeric(df[postcode_col], errors="coerce")
        df["entiteit_norm"] = df["entiteit"].astype(str).str.strip().str.upper()

        df = df.dropna(subset=["id_num", "entiteit", "periode", postcode_col]).copy()
        df["id_num"] = df["id_num"].astype(int)
        df[postcode_col] = df[postcode_col].astype(int)

        if "totaal_aantal_km" not in df.columns:
            df["totaal_aantal_km"] = None

        # Aggregatie op PK (employee_key, date_key)
        # Als dezelfde werknemer meer dan 1 record heeft op dezelfde dag:
        # * kilometers worden opgeteld
        # * dimensies van het eerste record blijven behouden
        aggregated_rows = {}

        for _, row in df.iterrows():
            source_employee_id = int(row["id_num"])
            employee_key = emp_map.get(source_employee_id)

            if employee_key is None:
                total_missing_employee += 1
                if len(missing_employee_ids_sample) < 20:
                    missing_employee_ids_sample.add(source_employee_id)
                continue

            entity_norm = row["entiteit_norm"]
            department_key = dep_map.get(entity_norm)

            if department_key is None:
                total_missing_department += 1
                if len(missing_department_sample) < 20:
                    missing_department_sample.add(entity_norm)
                continue

            postcode = int(row[postcode_col])
            location_key = loc_map.get(postcode)

            if location_key is None:
                total_missing_location += 1
                if len(missing_postcode_sample) < 20:
                    missing_postcode_sample.add(postcode)
                continue

            jaar, maand = parse_period(row["periode"])
            if jaar is None or maand is None:
                total_invalid_periods += 1
                if len(invalid_period_sample) < 20:
                    invalid_period_sample.add(str(row["periode"]))
                continue

            total_kilometers = to_float_or_none(row.get("totaal_aantal_km"))
            days_in_month = monthrange(jaar, maand)[1]

            for day in range(1, days_in_month + 1):
                day_col = f"dag_{day}"
                if day_col not in df.columns:
                    continue

                km = to_float_or_none(row.get(day_col))
                if km is None or km <= 0:
                    continue

                date_key = int(f"{jaar}{maand:02d}{day:02d}")

                if date_key not in valid_date_keys:
                    total_invalid_dates += 1
                    continue

                pk = (int(employee_key), int(date_key))

                # Rerun-safe: skip bestaande facts
                if pk in existing_keys:
                    continue

                if pk not in aggregated_rows:
                    aggregated_rows[pk] = {
                        "employee_key": int(employee_key),
                        "department_key": int(department_key),
                        "date_key": int(date_key),
                        "location_key": int(location_key),
                        "transport_mode_key": int(transport_mode_key),
                        "kilometers": float(km),
                        "total_kilometers": float(total_kilometers) if total_kilometers is not None else None
                    }
                else:
                    aggregated_rows[pk]["kilometers"] += float(km)

                    existing_total = aggregated_rows[pk]["total_kilometers"]
                    if existing_total is None and total_kilometers is not None:
                        aggregated_rows[pk]["total_kilometers"] = float(total_kilometers)
                    elif existing_total is not None and total_kilometers is not None:
                        aggregated_rows[pk]["total_kilometers"] = max(existing_total, float(total_kilometers))

                    if (
                        aggregated_rows[pk]["department_key"] != int(department_key)
                        or aggregated_rows[pk]["location_key"] != int(location_key)
                        or aggregated_rows[pk]["transport_mode_key"] != int(transport_mode_key)
                    ):
                        total_duplicate_conflicts += 1

        rows_to_insert = list(aggregated_rows.values())

        if not rows_to_insert:
            log(f"Geen geldige nieuwe rijen om in te voegen uit {csv_file}")
            continue

        log(f"{len(rows_to_insert)} unieke nieuwe rijen klaar voor insert uit {csv_file}")

        inserted_this_file = 0

        for start in range(0, len(rows_to_insert), batch_size):
            batch = rows_to_insert[start:start + batch_size]

            try:
                with engine.begin() as conn:
                    conn.execute(
                        text("""
                            INSERT INTO FactBikeKilometersEmployees
                            (
                                employee_key,
                                department_key,
                                date_key,
                                location_key,
                                transport_mode_key,
                                kilometers,
                                total_kilometers
                            )
                            VALUES
                            (
                                :employee_key,
                                :department_key,
                                :date_key,
                                :location_key,
                                :transport_mode_key,
                                :kilometers,
                                :total_kilometers
                            )
                        """),
                        batch
                    )

                for r in batch:
                    existing_keys.add((r["employee_key"], r["date_key"]))

                inserted_this_file += len(batch)

            except Exception as e:
                log(f"Fout bij insert batch {start}-{start + len(batch)} uit {csv_file}: {e}")
                if batch:
                    log(f"Voorbeeld rij: {batch[0]}")
                    log(f"Types: {{k: type(v).__name__ for k, v in batch[0].items()}}")

        total_inserted_all_files += inserted_this_file
        log(f"{inserted_this_file} records toegevoegd uit {csv_file}")

  
def fill_FactCountings(engine): 
    """Vul FactCountings met telgegevens uit telpalen CSV bestanden."""
    import re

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

    # Haal geldige counting_point_keys op uit DimCountingPoint
    # zodat we bestanden kunnen matchen op ID
    geldige_palen = pd.read_sql(
        "SELECT counting_point_key, counting_point_name FROM DimCountingPoint", 
        engine
    )
    geldige_palen_set = set(geldige_palen['counting_point_key'].dropna().astype(int))
    print(f"  {len(geldige_palen_set)} geldige telpalen in DimCountingPoint")

    # Lees alle telpalen bestanden in
    dfs_met_key = []
    skipped = []
    
    for bestand in telpalen_bestanden:
        try:
            # Sla locatie/metadata bestanden over  
            basename = os.path.basename(bestand).lower()
            if 'loc' in basename or 'lijst' in basename:
                continue
            
            # Robuuste ID-extractie: zoek alle getallen in de bestandsnaam om te gebruiken als key
            bestandsnaam = os.path.basename(bestand).replace('.csv', '')
            matches = re.findall(r'\d+', bestandsnaam)
            
            if not matches:
                skipped.append((bestandsnaam, "geen numeriek ID gevonden"))
                continue
            
            # Probeer het juiste ID te vinden door te matchen met DimCountingPoint
            telpunt_id = None
            
            # Strategie 1: probeer elk gevonden getal als ID
            # Begin met het laatste getal (meest voorkomend patroon) 
            for candidate in reversed(matches):
                candidate_int = int(candidate)
                if candidate_int in geldige_palen_set:
                    telpunt_id = candidate_int
                    break
            

            # Strategie 2: als geen match, neem het laatste getal als fallback
            if telpunt_id is None:
                telpunt_id = int(matches[-1])
            

            df_temp = pd.read_csv(bestand, sep=',')
            
            if df_temp.empty:
                skipped.append((bestandsnaam, "leeg bestand"))
                continue
            
            df_temp['counting_point_key'] = telpunt_id
            dfs_met_key.append(df_temp)
            
        except Exception as e:
            print(f"  Fout bij inlezen {os.path.basename(bestand)}: {e}")

    if skipped:
        print(f"  {len(skipped)} bestanden overgeslagen:")
        for naam, reden in skipped[:10]:
            print(f"    - {naam}: {reden}")

    if not dfs_met_key:
        print("Geen bruikbare telpalen data gevonden")
        return

    # Combineer alle bestanden 
    df = pd.concat(dfs_met_key, ignore_index=True)
    print(f"Totaal: {len(df)} tellingen ingelezen")
    
    # Hernoem kolommen voor database namen
    kolom_mapping_lower = {
        'date_registration': 'date_key',
        'directionincounts': 'direction_in_counts',
        'directionoutcounts': 'direction_out_counts',
        'totalcounts': 'total_counts',
    }
    

    actual_mapping = {}
    for col in df.columns:
        col_lower = col.lower().strip()
        if col_lower in kolom_mapping_lower:
            actual_mapping[col] = kolom_mapping_lower[col_lower]
    
    df = df.rename(columns=actual_mapping)
    
    # Zoek de datum kolom en convert naar date_key
    date_col = None
    for col in df.columns:
        if col == 'date_key':
            date_col = col
            break
        elif col.lower() in ('date_registration', 'date', 'datum', 'registration_date'):
            date_col = col
            break
    
    if date_col is None:
        print("Geen datumkolom gevonden!")
        print(f"Beschikbare kolommen: {list(df.columns)}")
        return
    
    if date_col != 'date_key':
        df = df.rename(columns={date_col: 'date_key'})
    
    # Zet datum om naar het juiste formaat (YYYYMMDD) voor date_key
    df['date_key'] = pd.to_datetime(df['date_key'], errors='coerce') # coerce maakt ongeldig data NaN
    df = df.dropna(subset=['date_key'])
    df['date_key'] = df['date_key'].dt.strftime('%Y%m%d').astype(int)
    
    # Zorg dat telkolommen numeriek zijn ipv string
    for col in ['direction_in_counts', 'direction_out_counts', 'total_counts']:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
    
    # Verwijder rijen met ongeldige tellingen
    for col in ['direction_in_counts', 'direction_out_counts', 'total_counts']:
        if col in df.columns:
            df = df[df[col].isna() | (df[col] >= 0)]
    
    # Verwijder toekomstige datums
    vandaag = int(datetime.datetime.today().strftime('%Y%m%d'))
    df = df[df['date_key'] <= vandaag]
    
    # Filter op geldige foreign keys
    geldige_dates = pd.read_sql("SELECT date_key FROM DimDate", engine)
    
    df = df[df['counting_point_key'].isin(geldige_palen_set)]
    df = df[df['date_key'].isin(geldige_dates['date_key'])]
    
    print(f"  {len(df)} rijen na filter op geldige foreign keys")
    
    # Controleer welke telpalen uit DimCountingPoint NIET in FactCountings zitten
    gevonden_palen = set(df['counting_point_key'].unique())
    ontbrekend = geldige_palen_set - gevonden_palen
    if ontbrekend:
        print(f"  WAARSCHUWING: {len(ontbrekend)} telpalen uit DimCountingPoint hebben geen data")
        # Toon de namen van ontbrekende telpalen
        ontbrekend_namen = geldige_palen[
            geldige_palen['counting_point_key'].isin(ontbrekend)
        ][['counting_point_key', 'counting_point_name']]
        for _, row in ontbrekend_namen.head(20).iterrows():
            print(f"    - ID {row['counting_point_key']}: {row['counting_point_name']}")
    
    # Selecteer de relevante kolommen 
    fact_cols = ['counting_point_key', 'date_key']
    for col in ['direction_in_counts', 'direction_out_counts', 'total_counts']:
        if col in df.columns:
            fact_cols.append(col)
    
    # Verwijder eventuele duplicaten (dezelfde combinatie mag niet twee keer voorkomen)
    df_final = df[fact_cols].drop_duplicates(
        subset=['counting_point_key', 'date_key']
    ).reset_index(drop=True)

    print(f"Te schrijven kolommen: {list(df_final.columns)}")
    print(f"  {len(df_final)} unieke records klaar om weg te schrijven")
    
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

    print("\n--- Stap 6: DimDepartment ---")
    fill_DimDepartment(engine)

    print("\n--- Stap 7: DimBlueBikeLocation ---")
    fill_DimBlueBikeLocation(engine)

    print("\n--- Stap 8: DimEmployee ---")
    fill_DimEmployee(engine)

    print("\n--- Stap 9: DimCountingPoint ---")
    fill_DimCountingPoint(engine)

    print("\n--- Stap 10: DimTrainstation ---")
    fill_DimTrainstation(engine)

   

    # Stap 3: Vul de feitentabellen (afhankelijk van dimensies)
    print("\n--- Stap 11: FactMeteo ---")
    fill_FactMeteo(engine)

    print("\n--- Stap 12: FactDepartmentHeadcount ---")
    fill_FactDepartmentHeadcount(engine)

    print("\n--- Stap 13: FactBlueBikeCounts ---")
    fill_FactBlueBikeCounts(engine)

    print("\n--- Stap 14: FactBikeKilometersEmployees ---")
    fill_FactBikeKilometersEmployees(engine)

    print("\n--- Stap 15: FactCountings ---")
    fill_FactCountings(engine)

    print("\n" + "=" * 60)
    print("DATA WAREHOUSE VULLEN - VOLTOOID")
    print("=" * 60)


def main():
    run_pipeline() 

if __name__ == "__main__":
    main()