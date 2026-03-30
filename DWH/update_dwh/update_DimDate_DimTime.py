from sqlalchemy import text

def update_DimDate(engine):
    try:
        with engine.connect() as conn:

            # truncate table and run procedure
            conn.execute(text("EXEC Populate_DimDate"))
            print("DimDate succesvol opgevult")

            conn.commit()

    except Exception as e:
        print(f"Fout bij wegschrijven DimDate: {e}")

def update_DimTime(engine): 
    try:
        with engine.connect() as conn:

            # truncate table and run procedure
            conn.execute(text("EXEC Populate_DimTime"))
            print("DimTime succesvol opgevult")

            conn.commit()

    except Exception as e:
        print(f"Fout bij wegschrijven DimDate: {e}")
