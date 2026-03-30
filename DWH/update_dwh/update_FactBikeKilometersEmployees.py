import pandas as pd
from pathlib import Path
from sqlalchemy import text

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
