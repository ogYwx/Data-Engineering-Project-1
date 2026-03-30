from sqlalchemy import text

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
        print(f"Fout bij wegschrijven DimTime: {e}")
