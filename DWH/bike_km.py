# --- Imports ---
from pathlib import Path
import os
import pandas as pd
import json             
from sqlalchemy import create_engine, text
from math import isnan

# --- Database Connection ---
def get_engine():
    with open('DWH/connection_string.json', 'r') as file:
        data = json.load(file)
    return create_engine(data["connection_string"])

# --- Empty Table ---
def empty_FactBikeKilometersEmployees(engine):
    try:
        with engine.begin() as conn:
            conn.execute(text("DROP TABLE IF EXISTS FactBikeKilometersEmployees;"))
            conn.execute(
                text("""
                    CREATE TABLE FactBikeKilometersEmployees (
                        employee_key INT NOT NULL,
                        department_key INT NOT NULL,
                        date_key INT NOT NULL,
                        location_key INT NOT NULL,
                        transport_mode_key INT NOT NULL,
                        kilometers FLOAT,
                        total_kilometers FLOAT,
                        PRIMARY KEY (employee_key, date_key),
                        FOREIGN KEY (employee_key) REFERENCES DimEmployee(employee_key),
                        FOREIGN KEY (department_key) REFERENCES DimDepartment(department_key),
                        FOREIGN KEY (date_key) REFERENCES DimDate(date_key),
                        FOREIGN KEY (location_key) REFERENCES DimLocation(location_key),
                        FOREIGN KEY (transport_mode_key) REFERENCES DimTransportMode(transport_mode_key)
                    )
                """)
            )
        print("FactBikeKilometersEmployee emptied succesfully.")
    except Exception as e:
        print(f"Empty failed due to:\n{e}")

# --- TODO Fill Table ---
def fill_FactBikeKilometersEmployees(engine):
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

            rows_to_insert = []

            # --- Process CSV files ---
            for path in folder.rglob("*.csv"):
                print(f"CSV {path} gevonden.")

                df = pd.read_csv(path)

                total_distance = 0

                for _, row in df.iterrows():
                    total_distance += int(float(row["Afstand"]))

                for _, row in df.iterrows():

                    employee_key = int(row["PersoneelsID"])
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
            
            print("Total rows:", len(rows_to_insert))

            # --- Bulk insert ---
            if len(rows_to_insert) > 0:
                conn.execute(
                    text("""
                        IF NOT EXISTS (
                            SELECT 1 FROM FactBikeKilometersEmployees
                            WHERE employee_key = :employee_key 
                            AND department_key = :department_key 
                            AND date_key = :date_key 
                            AND location_key = :location_key 
                            AND transport_mode_key = :transport_mode_key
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

# --- Run ---
if __name__ == "__main__":
    engine = get_engine()
    empty_FactBikeKilometersEmployees(engine)
    fill_FactBikeKilometersEmployees(engine)