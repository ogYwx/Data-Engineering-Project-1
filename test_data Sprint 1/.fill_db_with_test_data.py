import json
from sqlalchemy import create_engine, text, Engine
from pathlib import Path
import pandas as pd

folder = Path("test_data Sprint 1")

def get_engine() -> Engine:
    with open('DWH/connection_string.json', 'r') as file:
        data = json.load(file)
    return create_engine(data["connection_string"])


# --- Dim Tables ---
def fill_DimTrainstation(engine:Engine):
    print("Begin fill_DimTrainstation()")
    try:
        df = pd.read_csv(folder / "nieuwe_treinstations.csv")

        with engine.begin() as conn:

            # Clear DimTrainstation
            conn.execute(text("""DROP TABLE IF EXISTS DimTrainstation"""))
            conn.execute(
                text("""
                    CREATE TABLE DimTrainstation (
                        trainstation_key INT IDENTITY(1,1) PRIMARY KEY,
                        trainstation_id VARCHAR(50),
                        trainstation_name VARCHAR(100) NOT NULL,
                        zipcode INT,
                        latitude FLOAT NOT NULL,
                        longitude FLOAT NOT NULL,
                        municipality VARCHAR(100),
                        province VARCHAR(100)
                    )
                """)
            )
            print("DimTrainstation cleaned")

            # Start fill
            rows_to_insert = []

            for _, row in df.iterrows():

                #trainstation_key = 0
                trainstation_name = row["naam_station"]

                df_loc = conn.execute(
                    text("""
                        SELECT location_key, latitude, longitude, postal_code, municipality, province
                        FROM DimLocation
                        WHERE municipality LIKE :trainstation_name
                    """),
                    {"trainstation_name": f"{str(trainstation_name).upper()}"}
                ).mappings().fetchone()

                print(f'Location "{df_loc["municipality"]}" found.')

                trainstation_id = df_loc["location_key"] # test data heeft geen trein id
                zipcode = df_loc["postal_code"]
                municipality = df_loc["municipality"]
                province = df_loc["province"]
                latitude = df_loc["latitude"]
                longitude = df_loc["longitude"]

                rows_to_insert.append({
                    #"trainstation_key": trainstation_key,
                    "trainstation_id": trainstation_id,
                    "trainstation_name": trainstation_name,
                    "zipcode": zipcode,
                    "latitude": latitude,
                    "longitude": longitude,
                    "municipality": municipality,
                    "province": province
                })

                print("Values appended and ready for insert.")

            # --- Bulk Insert ---
            conn.execute(
                text("""
                    IF NOT EXISTS (
                        SELECT 1 FROM DimTrainstation
                        WHERE trainstation_id = :trainstation_id
                    )
                    BEGIN
                        INSERT INTO DimTrainstation
                        (trainstation_id, trainstation_name, zipcode, latitude, longitude, municipality, province)
                        VALUES (
                            :trainstation_id,
                            :trainstation_name,
                            :zipcode,
                            :latitude,
                            :longitude,
                            :municipality,
                            :province
                        )
                    END
                """),
                rows_to_insert
            )
        print("DimTrainstation succesvol opgevuld.")
    except Exception as e:
        print(f"fill_DimTrainstation() gefaald:\n{e}")

# --- Fact Tables ---

# --- Main Pipeline ---
def pipeline():
    engine = get_engine()
    fill_DimTrainstation(engine)

if __name__ == "__main__":
    pipeline()