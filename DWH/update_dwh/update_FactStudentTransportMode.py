import os
import pandas as pd

def update_FactStudentTransportMode(engine):
    """Ik voeg nieuwe vervoermiddel data van studenten toe, geen duplicaten en geen negatieve waarden."""
    bestand = "data/vervoermiddel_studenten.csv"
    if not os.path.exists(bestand):
        print("  Geen vervoermiddel studenten bestand gevonden")
        return

    df = pd.read_csv(bestand, sep=';')
    print(f"  {len(df)} rijen ingelezen uit {os.path.basename(bestand)}")

    # Negatieve waarden filteren
    numeric_cols = df.select_dtypes(include='number').columns
    for col in numeric_cols:
        df = df[df[col].isna() | (df[col] >= 0)]

    # Duplicaat check
    table_name = 'FactStudentTransportMode'
    try:
        df_existing = pd.read_sql(f"SELECT * FROM [{table_name}]", engine)
        if len(df_existing) > 0:
            common_cols = [c for c in df.columns if c in df_existing.columns]
            if common_cols:
                df_merged = df.merge(df_existing[common_cols], on=common_cols, how='left', indicator=True)
                df = df_merged[df_merged['_merge'] == 'left_only'].drop(columns=['_merge'])
                print(f"  {len(df)} nieuwe rijen na duplicaat filter")
    except Exception:
        print(f"  Tabel {table_name} nog leeg, alle data is nieuw")

    if len(df) == 0:
        print("  Geen nieuwe data om toe te voegen")
        return

    try:
        df.to_sql(table_name, engine, if_exists='append', index=False)
        print(f"  Gelukt! {len(df)} rijen toegevoegd aan {table_name}")
    except Exception as e:
        print(f"  Fout bij wegschrijven {table_name}: {e}")
