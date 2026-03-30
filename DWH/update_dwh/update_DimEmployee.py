import glob
import os
import datetime
import pandas as pd
from sqlalchemy import text

def update_DimEmployee(engine):
    
    bestanden = glob.glob("data/fietsvergoedingen_personeel_HOGENT_*.csv")
    if not bestanden:
        print("  Geen werknemersbestand gevonden")
        return

    bestand = max(bestanden, key=os.path.getctime)
    print(f"  Bestand gevonden: {os.path.basename(bestand)}")

    df_new = pd.read_csv(bestand, sep=";")
    print(f"  {len(df_new)} rijen ingelezen uit CSV")

    if "ID" not in df_new.columns:
        print("  Kolom 'ID' niet gevonden in CSV!")
        return

    # Zoek de postcode kolom
    zip_col = None
    for c in df_new.columns:
        if "postcode" in c.lower():
            zip_col = c
            break

    if zip_col is None:
        print("  Geen postcode kolom gevonden in CSV!")
        return

    def province_from_postal_code(pc):
        try:
            pc = int(pc)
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

    # Bereid de nieuwe data voor
    df_new_clean = pd.DataFrame({
        "employee_id": pd.to_numeric(df_new["ID"], errors="coerce"),  # ← employee_id, niet employee_key!
        "entity": df_new["Entiteit"] if "Entiteit" in df_new.columns else None,
        "head_campus": df_new["Hoofdcampus"] if "Hoofdcampus" in df_new.columns else None,
        "zipcode": pd.to_numeric(df_new[zip_col], errors="coerce"),
    })

    df_new_clean["department_name"] = df_new_clean["entity"]
    df_new_clean["province"] = df_new_clean["zipcode"].apply(province_from_postal_code)

    # Drop rijen zonder geldige employee_id
    df_new_clean = df_new_clean.dropna(subset=["employee_id"])
    df_new_clean["employee_id"] = df_new_clean["employee_id"].astype(int)
    df_new_clean = df_new_clean[df_new_clean["employee_id"] > 0]

    # Limiteer tekstlengtes
    df_new_clean["entity"] = df_new_clean["entity"].astype(str).str[:100]
    df_new_clean["head_campus"] = df_new_clean["head_campus"].astype(str).str[:50]
    df_new_clean["department_name"] = df_new_clean["department_name"].astype(str).str[:100]

    # Verwijder duplicaten binnen de nieuwe data (op employee_id)
    df_new_clean = df_new_clean.drop_duplicates(subset=["employee_id"]).reset_index(drop=True)
    print(f"  {len(df_new_clean)} unieke werknemers in nieuwe CSV")

    # ===== STAP 1: SCD kolommen toevoegen als ze ontbreken =====
    try:
        check_cols = pd.read_sql(
            "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = 'DimEmployee'",
            engine
        )
        bestaande_kolommen = set(check_cols['COLUMN_NAME'].values)
        
        heeft_scd = 'is_current' in bestaande_kolommen
        
        if not heeft_scd:
            print("  SCD kolommen ontbreken, voeg ze toe...")
            with engine.begin() as conn:
                conn.execute(text("""
                    ALTER TABLE DimEmployee
                    ADD effective_date DATE DEFAULT GETDATE(),
                        end_date DATE NULL,
                        is_current TINYINT DEFAULT 1
                """))
                print("  SCD kolommen toegevoegd aan DimEmployee")
                
            # Update bestaande records
            vandaag = datetime.date.today()
            with engine.begin() as conn:
                conn.execute(text("""
                    UPDATE DimEmployee 
                    SET is_current = 1, effective_date = :vandaag 
                    WHERE is_current IS NULL
                """), {'vandaag': vandaag})
                print(f"  Bestaande records geüpdatet met is_current = 1")
        
        # Haal actieve records op (op basis van employee_id!)
        df_existing = pd.read_sql(
            "SELECT employee_id, entity, head_campus, zipcode, province, department_name, "
            "is_current, effective_date FROM DimEmployee WHERE is_current = 1",
            engine
        )
        print(f"  {len(df_existing)} actieve werknemers in DWH")
        
    except Exception as e:
        print(f"  Fout bij SCD kolommen: {e}")
        df_existing = pd.DataFrame()

    vandaag = datetime.date.today()

    # Als er nog geen actieve data is, gewoon alles toevoegen
    if df_existing.empty and len(df_new_clean) > 0:
        df_new_clean['effective_date'] = vandaag
        df_new_clean['end_date'] = None
        df_new_clean['is_current'] = 1
        
        # employee_key wordt NIET meestuurd
        try:
            df_new_clean.to_sql('DimEmployee', engine, if_exists='append', index=False)
            print(f"  Gelukt! {len(df_new_clean)} werknemers toegevoegd")
        except Exception as e:
            print(f"  Fout bij wegschrijven: {e}")
        return

    if df_existing.empty:
        print("  Geen actieve werknemers gevonden in DWH")
        return

    rows_to_close = []
    rows_to_insert = []

    for _, new_row in df_new_clean.iterrows():
        emp_id = new_row['employee_id']
        
        # Zoek bestaande actieve record voor deze employee_id
        match = df_existing[df_existing['employee_id'] == emp_id]
        
        if match.empty:
            # Nieuwe werknemer
            rows_to_insert.append({
                'employee_id': emp_id,
                'entity': new_row['entity'],
                'head_campus': new_row['head_campus'],
                'zipcode': new_row['zipcode'],
                'province': new_row['province'],
                'department_name': new_row['department_name'],
                'effective_date': vandaag,
                'end_date': None,
                'is_current': 1
            })
            print(f"    NIEUW: werknemer {emp_id}")
        else:
            # Bestaande werknemer: check op wijzigingen
            existing = match.iloc[0]
            
            wijzigingen = []
            if existing['entity'] != new_row['entity']:
                wijzigingen.append(f"entity: {existing['entity']} -> {new_row['entity']}")
            if existing['head_campus'] != new_row['head_campus']:
                wijzigingen.append(f"campus: {existing['head_campus']} -> {new_row['head_campus']}")
            if existing['zipcode'] != new_row['zipcode']:
                wijzigingen.append(f"postcode: {existing['zipcode']} -> {new_row['zipcode']}")
            if existing['province'] != new_row['province']:
                wijzigingen.append(f"provincie: {existing['province']} -> {new_row['province']}")
            
            if wijzigingen:
                # Wijziging: sluit oud af, maak nieuw aan
                rows_to_close.append(int(existing['employee_id']))  # Op employee_id, niet key!
                rows_to_insert.append({
                    'employee_id': emp_id,  # Zelfde employee_id behouden
                    'entity': new_row['entity'],
                    'head_campus': new_row['head_campus'],
                    'zipcode': new_row['zipcode'],
                    'province': new_row['province'],
                    'department_name': new_row['department_name'],
                    'effective_date': vandaag,
                    'end_date': None,
                    'is_current': 1
                })
                print(f"    GEWIJZIGD: werknemer {emp_id} ({', '.join(wijzigingen)})")

    # Sluit oude records af (op employee_id)
    if rows_to_close:
        with engine.begin() as conn:
            for emp_id in rows_to_close:
                conn.execute(text("""
                    UPDATE DimEmployee 
                    SET is_current = 0, end_date = :end_date 
                    WHERE employee_id = :emp_id AND is_current = 1
                """), {'end_date': vandaag, 'emp_id': emp_id})
            conn.commit()
            print(f"  {len(rows_to_close)} oude werknemers records afgesloten")

    # Voeg nieuwe records toe (zonder employee_key!)
    if rows_to_insert:
        df_insert = pd.DataFrame(rows_to_insert)
        try:
            df_insert.to_sql('DimEmployee', engine, if_exists='append', index=False)
            print(f"  Gelukt! {len(df_insert)} nieuwe/gewijzigde werknemers toegevoegd")
        except Exception as e:
            print(f"  Fout bij toevoegen: {e}")
    else:
        print("  Geen wijzigingen in werknemersgegevens")
     