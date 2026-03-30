import glob
import re
import pandas as pd
from calendar import monthrange
from sqlalchemy import inspect, text

def fill_FactBikeKilometersEmployees(engine):
 
    # =========================
    # Helpers
   

    def log(msg):
        print(msg)

    def normalize_columns(columns):
        return (
            pd.Index(columns)
            .str.strip()
            .str.lower()
            .str.replace("\ufeff", "", regex=False) # verwijder Byte Order Marks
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

    # Wordt niet gebruikt
    #def to_int_or_none(value):
    #    if value is None:
    #        return None
    #    s = str(value).strip()
    #    if s == "" or s.lower() == "nan":
    #        return None
    #    try:
    #        return int(float(s))
    #    except Exception:
    #        return None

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

    #log("--- Stap 14: FactBikeKilometersEmployees ---")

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
