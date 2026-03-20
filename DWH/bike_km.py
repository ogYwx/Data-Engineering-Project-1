# --- Imports ---
import glob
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
    """Vul FactBikeKilometersEmployees met fietskilometers per werknemer."""

    csv_files = glob.glob("data/fietsvergoedingen_personeel_HOGENT_*.csv")
    
    # Check if list is empty FIRST
    if not csv_files:
        print("Geen fietsvergoeding bestand gevonden")
        return
    
    df_dep = pd.read_sql("SELECT department_key, entity FROM DimDepartment", engine)
    df_transport = pd.read_sql("SELECT transport_mode_key, transport_mode_name FROM DimTransportMode", engine)
    df_date = pd.read_sql("SELECT DISTINCT month, month_year FROM DimDate", engine)
    df_loc = pd.read_sql("SELECT location_key, postal_code FROM DimLocation", engine)

    # Zoek de fiets transportmodus
    fiets_key = df_transport[df_transport['transport_mode_name'].str.lower().str.contains('fiets', na=False)]
    if fiets_key.empty:
        # Neem de eerste als fallback
        transport_mode_key = df_transport['transport_mode_key'].iloc[0] if not df_transport.empty else 1 # to be inserted
        print(f"WAARSCHUWING: Geen 'fiets' transportmodus gevonden, gebruik key={transport_mode_key}")
    else:
        transport_mode_key = int(fiets_key['transport_mode_key'].iloc[0]) # to be inserted
    
    # Begin connection
    with engine.begin() as conn:
        print("Please wait...")
        for csv_file in csv_files:
            df = pd.read_csv(csv_file, sep=';')
            df.columns = df.columns.str.strip().str.lower().str.replace(' ', '_') # normalize

            postcode_col = [c for c in df.columns if 'postcode' in c]
            if postcode_col:
                df[postcode_col[0]] = pd.to_numeric(df[postcode_col[0]], errors='coerce')
                df = df.dropna(subset=[postcode_col[0]])
                df[postcode_col[0]] = df[postcode_col[0]].astype(int)
                
                df_loc_valid = df_loc.dropna(subset=['postal_code']).copy()
                df_loc_valid['postal_code'] = df_loc_valid['postal_code'].astype(int)
                
                df = df.merge(df_loc_valid, how='inner', left_on=postcode_col[0], right_on='postal_code')

            for _, row in df.iterrows():

                employee_key = row["id"] # to be inserted
                entity = df_dep[df_dep["entity"].str.upper().str.contains(row["entiteit"], na=False)]
                department_key = int(entity["department_key"].iloc[0]) # to be inserted
                total_kilometers = float(str(row["totaal_aantal_km"]).replace(',', '.')) # to be inserted

                location_key = row["location_key"] # to be inserted

                period = row["periode"][0:4] + '20' + row["periode"][4:6]
                month = str(df_date[df_date["month_year"].str.lower().str.contains(period, na=False)]["month"].iloc[0])
                if int(month) < 10:
                    month = '0' + str(month)

                dates_and_kms = []
                for i in range(1, 32):
                    key = f'dag_{i}'
                    km = float(str(row[key]).replace(',', '.'))
                    if not isnan(km):
                        if i < 10:
                            dates_and_kms.append(
                                (int(period[4:8] + month + '0' + str(i)) , km)
                            )
                        else:
                            dates_and_kms.append(
                                (int(period[4:8] + month + str(i)) , km)
                            )

                rows_to_insert = [] # Done in loop to avoid cache limit
                for date_and_km in dates_and_kms: # to be inserted
                    rows_to_insert.append({
                        "employee_key": employee_key,
                        "department_key": department_key,
                        "date_key": date_and_km[0],
                        "location_key": location_key,
                        "transport_mode_key": transport_mode_key,
                        "kilometers": date_and_km[1],
                        "total_kilometers": total_kilometers
                    })
        
                # --- Bulk Insert ---
                # Done in loop to avoid rows_to_insert cache limit
                try:
                    conn.execute(
                        text("""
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
                        """),
                        rows_to_insert
                    )
                except Exception as e:
                    print(e)
    print("fill_FactBikeKilometersEmployees() done!")

# --- Run ---
if __name__ == "__main__":
    engine = get_engine()
    empty_FactBikeKilometersEmployees(engine)
    fill_FactBikeKilometersEmployees(engine)