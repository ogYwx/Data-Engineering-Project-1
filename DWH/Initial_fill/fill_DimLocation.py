import time
import os
import urllib.parse
import urllib.request
import pandas as pd
import re
import json  
import glob
from sqlalchemy import text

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
