import pandas as pd
from pathlib import Path
from sqlalchemy import text
import re
from datetime import date


def update_FactBikeKilometersEmployees(engine):
    try:
        folder = Path("data-fietsvergoedingen/output_CSV")

        with engine.begin() as conn:

            # --- Dimensietabellen inladen ---
            departments = {
                row.entity: row.department_key
                for row in conn.execute(text("SELECT department_key, entity FROM DimDepartment"))
            }

            # Location map op postcode + municipality → postcode
            loc_rows = conn.execute(text("""
                SELECT location_key, postal_code, municipality, province
                FROM DimLocation
                WHERE postal_code IS NOT NULL
            """))
            locations_by_postcode = {}
            municipality_to_postcode = {}
            for row in loc_rows:
                pc = int(row.postal_code)
                if pc not in locations_by_postcode:
                    locations_by_postcode[pc] = row.location_key
                if row.municipality:
                    mun_upper = row.municipality.strip().upper()
                    if mun_upper not in municipality_to_postcode:
                        municipality_to_postcode[mun_upper] = pc

            transport_mode_key = conn.execute(
                text("""
                    SELECT TOP 1 transport_mode_key
                    FROM DimTransportMode
                    WHERE transport_mode_name = 'Fiets'
                """)
            ).scalar()

            # Employees: employee_id → {employee_key, zipcode}
            def load_employees(conn):
                return {
                    row.employee_id: {
                        "employee_key": row.employee_key,
                        "zipcode": row.zipcode,
                    }
                    for row in conn.execute(text(
                        "SELECT employee_key, employee_id, zipcode FROM DimEmployee"
                    ))
                }

            employees = load_employees(conn)

            # --- Bestaande facts ophalen voor duplicate-check ---
            existing_keys = {
                (row.employee_key, row.date_key)
                for row in conn.execute(text(
                    "SELECT employee_key, date_key FROM FactBikeKilometersEmployees"
                ))
            }

            def parse_afstand(val):
                s = str(val).strip()
                s = re.sub(r"(?i)\s*km\s*$", "", s).strip()
                s = s.replace(",", ".")
                try:
                    return int(float(s))
                except Exception:
                    return None

            def ensure_employee_exists(conn, employee_id, entity, vertrekplaats):
                """
                Voegt werknemer toe aan DimEmployee als die nog niet bestaat.
                Geeft employee_key en zipcode terug.
                """
                # Zoek zipcode via gemeente naam
                zipcode = municipality_to_postcode.get(
                    str(vertrekplaats).strip().upper()
                )

                # Zoek province via zipcode
                province = None
                if zipcode:
                    prov_row = conn.execute(text("""
                        SELECT TOP 1 province
                        FROM DimLocation
                        WHERE postal_code = :pc AND province IS NOT NULL
                    """), {"pc": zipcode}).fetchone()
                    if prov_row:
                        province = prov_row[0]

                conn.execute(text("""
                    INSERT INTO DimEmployee
                        (employee_id, department_name, zipcode, province,
                         entity, head_campus, effective_date, end_date, is_current)
                    VALUES
                        (:employee_id, :department_name, :zipcode, :province,
                         :entity, NULL, :effective_date, NULL, 1)
                """), {
                    "employee_id":     employee_id,
                    "department_name": entity,
                    "zipcode":         zipcode,
                    "province":        province,
                    "entity":          entity,
                    "effective_date":  date.today().isoformat(),
                })

                # Haal de nieuwe employee_key op
                new_key = conn.execute(text("""
                    SELECT TOP 1 employee_key
                    FROM DimEmployee
                    WHERE employee_id = :eid
                    ORDER BY employee_key DESC
                """), {"eid": employee_id}).scalar()

                print(
                    f"✅ Nieuwe werknemer toegevoegd: "
                    f"employee_id={employee_id}, employee_key={new_key}, "
                    f"entity={entity}, zipcode={zipcode}, province={province}"
                )
                return new_key, zipcode

            rows_to_insert = []

            # --- CSV-bestanden verwerken ---
            for path in folder.rglob("*.csv"):
                print(f"CSV {path} gevonden.")

                try:
                    df = None
                    for encoding in ["utf-8-sig", "utf-8", "cp1252", "latin1"]:
                        try:
                            df = pd.read_csv(path, sep=",", encoding=encoding, dtype=str)
                            break
                        except Exception:
                            continue

                    if df is None:
                        print(f"Kon CSV niet lezen: {path}, overgeslagen.")
                        continue

                    df.columns = (
                        df.columns
                        .str.replace("\ufeff", "", regex=False)
                        .str.strip()
                    )

                    required_cols = {"PersoneelsID", "Entiteit", "Vertrekplaats", "Datum", "Afstand"}
                    if not required_cols.issubset(df.columns):
                        print(f"Ontbrekende kolommen in {path}: {required_cols - set(df.columns)}, overgeslagen.")
                        continue

                    df = df.dropna(subset=list(required_cols)).copy()
                    if df.empty:
                        print(f"Geen geldige rijen in {path}, overgeslagen.")
                        continue

                    total_distance = sum(
                        d for d in (parse_afstand(v) for v in df["Afstand"])
                        if d is not None
                    )

                    for _, row in df.iterrows():
                        try:
                            raw_id = row["PersoneelsID"]
                            try:
                                employee_id = int(float(str(raw_id).strip()))
                            except Exception:
                                print(f"Ongeldig PersoneelsID '{raw_id}', rij overgeslagen.")
                                continue

                            entity = str(row["Entiteit"]).strip()
                            vertrekplaats = str(row["Vertrekplaats"]).strip()

                            # --- Auto-toevoegen als werknemer niet bestaat ---
                            if employee_id not in employees:
                                new_key, new_zip = ensure_employee_exists(
                                    conn,
                                    employee_id,
                                    entity,
                                    vertrekplaats,
                                )
                                employees[employee_id] = {
                                    "employee_key": new_key,
                                    "zipcode":      new_zip,
                                }

                            emp_data     = employees[employee_id]
                            employee_key = emp_data["employee_key"]
                            zipcode      = emp_data["zipcode"]

                            distance = parse_afstand(row["Afstand"])
                            if distance is None:
                                print(f"Ongeldige afstand '{row['Afstand']}', rij overgeslagen.")
                                continue

                            date_key = int(
                                pd.to_datetime(row["Datum"], dayfirst=False).strftime("%Y%m%d")
                            )
                            department_key = departments.get(entity)
                            location_key   = locations_by_postcode.get(int(zipcode)) if zipcode else None

                            if department_key is None:
                                print(f"Geen department gevonden voor entiteit: '{entity}'")
                            if location_key is None:
                                print(f"Geen locatie gevonden voor postcode: '{zipcode}' (employee {employee_id})")

                            pk = (employee_key, date_key)
                            if pk in existing_keys:
                                continue

                            if all([
                                employee_key,
                                department_key,
                                date_key,
                                location_key,
                                transport_mode_key,
                                distance,
                                total_distance,
                            ]):
                                rows_to_insert.append({
                                    "employee_key":       employee_key,
                                    "department_key":     department_key,
                                    "date_key":           date_key,
                                    "location_key":       location_key,
                                    "transport_mode_key": transport_mode_key,
                                    "kilometers":         distance,
                                    "total_kilometers":   total_distance,
                                })
                                existing_keys.add(pk)
                            else:
                                print(
                                    f"Rij overgeslagen (ontbrekende waarden): "
                                    f"employee_key={employee_key}, department_key={department_key}, "
                                    f"date_key={date_key}, location_key={location_key}, "
                                    f"transport_mode_key={transport_mode_key}, "
                                    f"kilometers={distance}, total_kilometers={total_distance}"
                                )
                        except Exception as row_err:
                            print(f"Rij overgeslagen wegens fout: {row_err}")

                except Exception as e:
                    print(f"Kon CSV niet inlezen ({path}); overgeslagen. Fout: {e}")

            print("Total rows to insert:", len(rows_to_insert))

            # --- Bulk insert in batches ---
            batch_size    = 5000
            total_inserted = 0

            for start in range(0, len(rows_to_insert), batch_size):
                batch = rows_to_insert[start:start + batch_size]
                try:
                    conn.execute(
                        text("""
                            INSERT INTO FactBikeKilometersEmployees
                            (employee_key, department_key, date_key, location_key,
                             transport_mode_key, kilometers, total_kilometers)
                            VALUES
                            (:employee_key, :department_key, :date_key, :location_key,
                             :transport_mode_key, :kilometers, :total_kilometers)
                        """),
                        batch,
                    )
                    total_inserted += len(batch)
                except Exception as e:
                    print(f"Fout bij insert batch {start}-{start + len(batch)}: {e}")
                    if batch:
                        print(f"Voorbeeld rij: {batch[0]}")

            if total_inserted > 0:
                print(f"FactBikeKilometersEmployees succesvol opgevuld: {total_inserted} records toegevoegd.")
            else:
                print("Er is geen nieuwe data om toe te voegen.")

    except Exception as e:
        print(f"Onverwachte fout: {e}")
