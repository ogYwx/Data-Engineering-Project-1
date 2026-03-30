import os
import pandas as pd

def fill_DimDepartment(engine):    
    bestand = "data/20260209_Veerle_Depestele_Aantallen_per_Entiteit.xlsx"
    if not os.path.exists(bestand):
        print(f"Bestand niet gevonden: {bestand}")
        return
    
    # lees bestand in
    try:
        df = pd.read_excel(bestand)
        print(f"Excel ingelezen: {len(df)} rijen")
        print(f"Kolommen: {list(df.columns)}")
    except Exception as e:
        print(f"Fout bij inlezen Excel: {e}")
        return
    
    df = df.drop(['aantal'], axis = 1)
    df_unique = df[['Entiteit']].drop_duplicates().reset_index(drop=True)
    df_unique = df_unique.rename(columns={'Entiteit': 'entity'})

    # Voeg department_key toe als auto-increment (startend vanaf 1)
    df_unique['department_key'] = range(1, len(df_unique) + 1)
    
    # Data in database steken
    try:
        df_unique.to_sql('DimDepartment', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df_unique)} departmenten toegevoegd")
    except Exception as e:
        print(f"Fout bij wegschrijven: {e}")
