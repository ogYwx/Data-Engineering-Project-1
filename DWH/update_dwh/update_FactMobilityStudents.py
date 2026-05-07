import os
import glob
import datetime
import pandas as pd

def update_FactMobilityStudents(engine):
    """Ik voeg nieuwe mobiliteitsdata van studenten toe met checks op duplicaten, toekomst en negatieve waarden."""
    bestand = "data/DEPI_HOGENT_mobiliteitsbevraging_2024.csv"
    if not os.path.exists(bestand):
        mogelijke = glob.glob("data/*mobiliteitsbevraging*.csv")
        if not mogelijke:
            print("  Geen mobiliteitsbevraging studenten bestand gevonden")
            return
        bestand = mogelijke[0]

    try:
        df = pd.read_csv(bestand, sep=',', encoding='latin1')
    except Exception:
        df = pd.read_csv(bestand, sep=';', encoding='latin1')
    print(f"  {len(df)} rijen ingelezen uit {os.path.basename(bestand)}")

    # Negatieve numerieke waarden filteren
    numeric_cols = df.select_dtypes(include='number').columns
    for col in numeric_cols:
        df = df[df[col].isna() | (df[col] >= 0)]

    # Toekomstige datums filteren
    vandaag = datetime.datetime.today()
    for col in df.columns:
        if 'date' in col.lower() or 'datum' in col.lower():
            try:
                df[col] = pd.to_datetime(df[col], errors='coerce')
                df = df[df[col].isna() | (df[col] <= vandaag)]
            except Exception:
                pass

    # Duplicaat check
    table_name = 'FactMobilityStudents'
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
        print("  Geen nieuwe studentenmobiliteitsdata om toe te voegen")
        return

    try:
        df.to_sql(table_name, engine, if_exists='append', index=False)
        print(f"  Gelukt! {len(df)} rijen toegevoegd aan {table_name}")
    except Exception as e:
        print(f"  Fout bij wegschrijven {table_name}: {e}")
