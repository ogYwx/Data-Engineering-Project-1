import glob
import os
import pandas as pd
from sqlalchemy import text

def fill_DimEmployee(engine):
    """Vul DimEmployee met werknemers uit het mobiliteitsbestand."""
    bestanden = glob.glob("data/fietsvergoedingen_personeel_HOGENT_*.csv")
    if not bestanden:
        print("Geen werknemersbestand gevonden")
        return

    # haal meest recent bestand op
    bestand = max(bestanden, key=os.path.getctime)
    print(f"Bestand gevonden: {os.path.basename(bestand)}")


    df = pd.read_csv(bestand, sep=";")
    print(f"{len(df)} rijen ingelezen, kolommen: {list(df.columns)}")

    if "ID" not in df.columns:
        print(f"Kolom 'ID' niet gevonden. Kolommen: {list(df.columns)}")
        return

    # Zoek de postcode kolom
    zip_col = None
    for c in df.columns:
        if "postcode" in c.lower():
            zip_col = c
            break

    if zip_col is None:
        print(f"Geen postcode kolom gevonden. Kolommen: {list(df.columns)}")
        return

    # Province uit postcode berekenen
    def province_from_postal_code(pc):
        try:
            pc = int(pc) # pc naar int
        except Exception:
            return None
        if 1000 <= pc <= 1299: return "Brussel"
        if 1300 <= pc <= 1499: return "Waals-Brabant"
        if 1500 <= pc <= 1999: return "Vlaams-Brabant"
        if 2000 <= pc <= 2999: return "Antwerpen"
        if 3000 <= pc <= 3499: return "Vlaams-Brabant"
        if 3500 <= pc <= 3999: return "Limburg"
        if 4000 <= pc <= 4999: return "Luik"
        if 5000 <= pc <= 5999: return "Namen"
        if 6000 <= pc <= 6599: return "Henegouwen"
        if 6600 <= pc <= 6999: return "Luxemburg"
        if 7000 <= pc <= 7999: return "Henegouwen"
        if 8000 <= pc <= 8999: return "West-Vlaanderen"
        if 9000 <= pc <= 9999: return "Oost-Vlaanderen"
        return None

    # Bouw de employee tabel
    df_emp = pd.DataFrame({
        "employee_id": pd.to_numeric(df["ID"], errors="coerce"),
        "department_name": df["Entiteit"] if "Entiteit" in df.columns else None,
        "zipcode": pd.to_numeric(df[zip_col], errors="coerce"),
        "entity": df["Entiteit"] if "Entiteit" in df.columns else None,
        "head_campus": df["Hoofdcampus"] if "Hoofdcampus" in df.columns else None,
    })

    # Drop rijen zonder key of zipcode zorgt dat er geen null values in de db komen 
    df_emp = df_emp.dropna(subset=["employee_id", "zipcode"])
    df_emp["employee_id"] = df_emp["employee_id"].astype(int)
    df_emp["zipcode"] = df_emp["zipcode"].astype(int)

    # Province berekenen uit postcode
    df_emp["province"] = df_emp["zipcode"].apply(province_from_postal_code)

    # max characters plaatsen 
    df_emp["department_name"] = df_emp["department_name"].astype(str).str[:100]
    df_emp["entity"] = df_emp["entity"].astype(str).str[:100]
    df_emp["head_campus"] = df_emp["head_campus"].astype(str).str[:50]

    # Dedupliceer: 1 rij per werknemer (eerste voorkomen)
    df_emp = df_emp.drop_duplicates(subset=["employee_id"]).reset_index(drop=True)
    df_emp = df_emp.dropna(subset=["employee_id"])
    df_emp = df_emp[df_emp["employee_id"] > 0]

    print(f"{len(df_emp)} unieke werknemers gevonden")
    print(f"NULL employee_ids: {df_emp['employee_id'].isna().sum()}")
    print(f"Duplicate employee_ids: {df_emp['employee_id'].duplicated().sum()}")

    try:
        # Verwijder eerst fact data (FK constraint), dan dimensie en voeg nieuwe data toe erna
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM FactBikeKilometersEmployees"))
            conn.execute(text("DELETE FROM DimEmployee"))

        df_emp.to_sql("DimEmployee", engine, if_exists="append", index=False)
        print(f"Gelukt! {len(df_emp)} werknemers toegevoegd aan DimEmployee")
    except Exception as e:
        print(f"Fout bij wegschrijven DimEmployee: {e}")
