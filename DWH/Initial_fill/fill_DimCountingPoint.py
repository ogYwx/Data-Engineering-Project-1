import re
import os
import glob
import pandas as pd

def fill_DimCountingPoint(engine):


    """Vul DimCountingPoint met telpalen, gekoppeld aan DimLocation."""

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


    telpalen_map = "/home/vicuser/School/data-engineering-project-i-2025-2026-dep-g20/data-ophalen/data-telpalen"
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
