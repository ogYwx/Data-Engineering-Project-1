import json
from sqlalchemy import create_engine, text

def get_engine():
    with open('DWH/connection_string.json', 'r') as file:
        data = json.load(file)
    return create_engine(data["connection_string"])

def create_tables(engine):

    try:
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:

            # read and create procedure
            with open("DWH/Databank_Aanmaken.sql", "r", encoding="utf-8") as file:
                sql_queries = file.read().split(';')
            
            print("--- Begin aanmaken van lege databank 'DEPI_DWH' ---")
            count = 1
            for query in sql_queries:
                print(f"   Uitvoeren van query {count}/{len(sql_queries)}...")
                print(text(query))
                if query.strip(): # removes empty queries
                    conn.execute(text(query))
                    print("      Success!")
                else: print("      Query is leeg; overgeslagen.")
                count += 1
            print(" --- Databank succesvol aangemaakt ---")

    except Exception as e:
        print(f"Fout bij wegschrijven DimDate: {e}")

if __name__ == "__main__":
    engine = get_engine()
    create_tables(engine)