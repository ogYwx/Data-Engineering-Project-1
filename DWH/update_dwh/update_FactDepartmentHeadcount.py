import glob
import os
import pandas as pd

def update_FactDepartmentHeadcount(engine):
    """Vul FactDepartmentHeadcount met headcount per department per maand."""
    mogelijke_bestanden = glob.glob("data/*Aantallen_per_Entiteit*")
    if not mogelijke_bestanden:
        print("Geen headcount bestand gevonden")
        return

    bestand = mogelijke_bestanden[0]
    print(f"Bestand gevonden: {os.path.basename(bestand)}")

    try:
        df = pd.read_excel(bestand)
    except Exception:
        df = pd.read_csv(bestand, sep=';')

    print(f"{len(df)} rijen ingelezen, kolommen: {list(df.columns)}")

    # Dimensie tabellen ophalen
    df_dep = pd.read_sql("SELECT department_key, entity FROM DimDepartment", engine)
    df_date = pd.read_sql("SELECT date_key, year, month FROM DimDate", engine)
    df_existing_headcounts = pd.read_sql("SELECT date_key, department_key FROM FactDepartmentHeadcount", engine)

    # Zoek de juiste kolommen in het bronbestand
    jaar_col = None
    maand_col = None
    entiteit_col = None
    aantal_col = None

    for col in df.columns:
        col_lower = col.lower()
        if col_lower in ('jaar', 'year'):
            jaar_col = col
        elif col_lower in ('maand', 'month'):
            maand_col = col
        elif col_lower in ('entiteit', 'entity'):
            entiteit_col = col
        elif col_lower in ('aantal', 'count'):
            aantal_col = col

    if not all([jaar_col, maand_col, entiteit_col, aantal_col]):
        print(f"Niet alle kolommen gevonden. Gevonden: jaar={jaar_col}, maand={maand_col}, entiteit={entiteit_col}, aantal={aantal_col}")
        return

    # Merge met departmenten
    df = df.merge(df_dep, how='inner', left_on=entiteit_col, right_on='entity')

    # We nemen de eerste dag van de maand als date_key
    # Eerst: maak unieke date_keys per jaar/maand (neem de eerste)
    df_date_first = df_date.groupby(['year', 'month'])['date_key'].first().reset_index()
    df = df.merge(df_date_first, how='inner', left_on=[jaar_col, maand_col], right_on=['year', 'month'])

    df_final = pd.DataFrame({
        'date_key': df['date_key'],
        'department_key': df['department_key'],
        'count': df[aantal_col]
    })

    # Dedupliceer
    df_final = df_final.drop_duplicates(subset=['date_key', 'department_key']).reset_index(drop=True)

    # Drop duplicaten die al in de databank zitten
    df_final = df_final.merge(
        df_existing_headcounts,
        on=['date_key', 'department_key'],
        how='left',
        indicator=True
    )

    # Bewaar alleen rijen die NIET in bestaande data zijn gevonden
    df_final = df_final[df_final['_merge'] == 'left_only']

    # Drop helper kolom
    df_final = df_final.drop(columns=['_merge'])

    try:
        if not df_final.empty:
            df_final.to_sql('FactDepartmentHeadcount', engine, if_exists='append', index=False)
            print(f"Gelukt! {len(df_final)} records toegevoegd aan FactDepartmentHeadcount")
        else:
            print(f"Geen nieuwe data gevonden in {os.path.basename(bestand)}")
    except Exception as e:
        print(f"Fout bij wegschrijven FactDepartmentHeadcount: {e}")
