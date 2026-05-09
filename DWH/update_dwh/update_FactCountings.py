import os
import glob
import datetime
import pandas as pd

def get_existing_keys(engine, table, column):
    try:
        df = pd.read_sql(f"SELECT {column} FROM {table}", engine)
        return set(df[column].tolist())
    except Exception:
        return set()

def update_FactCountings(engine):
    bestanden = sorted(
        glob.glob('/home/vicuser/School/data-engineering-project-i-2025-2026-dep-g20/data-ophalen/data-telpalen/*.csv') +
        glob.glob('data/data-telpalen/*.csv')
    )
    if not bestanden:
        print("  Geen telpalen data bestanden gevonden")
        return

    dfs = []
    for f in bestanden:
        basename = os.path.basename(f).lower()
        if 'loc' in basename or 'lijst' in basename:
            continue
        try:
            df_temp = pd.read_csv(f, sep=',', encoding='utf-8-sig')
            df_temp.columns = df_temp.columns.str.strip()

            # ✅ counting_point_key uit bestandsnaam halen (getal achter laatste _)
            naam_zonder_ext = os.path.splitext(os.path.basename(f))[0]
            counting_point_key = int(naam_zonder_ext.split('_')[-1])
            df_temp['counting_point_key'] = counting_point_key

            # ✅ Kolomnamen correct mappen
            df_temp = df_temp.rename(columns={
                'date_registration': 'date_key',
                'directionINCounts': 'direction_in_counts',
                'directionOUTCounts': 'direction_out_counts',
                'totalCounts': 'total_counts'
            })

            # ✅ date_key omzetten van datum naar YYYYMMDD integer
            df_temp['date_key'] = pd.to_datetime(
                df_temp['date_key'], errors='coerce'
            ).dt.strftime('%Y%m%d').astype('Int64')

            dfs.append(df_temp)
            print(f"    - {len(df_temp)} rijen uit {os.path.basename(f)}")
        except Exception as e:
            print(f"    Fout bij inlezen {os.path.basename(f)}: {e}")

    if not dfs:
        print("  Geen bruikbare telpalen data gevonden")
        return

    df = pd.concat(dfs, ignore_index=True)
    print(f"  Totaal: {len(df)} tellingen ingelezen")

    if 'counting_point_key' not in df.columns or 'date_key' not in df.columns:
        print(f"  Verplichte kolommen ontbreken. Beschikbaar: {list(df.columns)}")
        return

    # Negatieve waarden filteren + naar integer
    for count_col in ['direction_in_counts', 'direction_out_counts', 'total_counts']:
        if count_col in df.columns:
            df[count_col] = pd.to_numeric(df[count_col], errors='coerce')
            df = df[df[count_col].isna() | (df[count_col] >= 0)]
            df[count_col] = df[count_col].round(0).astype('Int64')

    # Geen toekomstige datums
    vandaag = int(datetime.datetime.today().strftime('%Y%m%d'))
    df['date_key'] = pd.to_numeric(df['date_key'], errors='coerce')
    df = df.dropna(subset=['date_key'])
    df['date_key'] = df['date_key'].astype(int)
    df = df[df['date_key'] <= vandaag]

    # Foreign key checks
    geldige_palen = get_existing_keys(engine, 'DimCountingPoint', 'counting_point_key')
    df['counting_point_key'] = pd.to_numeric(df['counting_point_key'], errors='coerce')
    df = df[df['counting_point_key'].isin(geldige_palen)]
    print(f"  {len(df)} tellingen na FK filter (telpalen)")

    geldige_dates = get_existing_keys(engine, 'DimDate', 'date_key')
    df = df[df['date_key'].isin(geldige_dates)]
    print(f"  {len(df)} tellingen na FK filter (datums)")

    # Duplicaten verwijderen
    try:
        df_existing = pd.read_sql("SELECT counting_point_key, date_key FROM FactCountings", engine)
        existing_pairs = set(zip(df_existing['counting_point_key'], df_existing['date_key']))
        df = df[
            df.apply(lambda r: (r['counting_point_key'], int(r['date_key'])) not in existing_pairs, axis=1)
        ]
        print(f"  {len(df)} tellingen na duplicaat filter")
    except Exception:
        print("  FactCountings tabel nog leeg, alle data is nieuw")

    if len(df) == 0:
        print("  Geen nieuwe tellingen om toe te voegen")
        return

    fact_cols = ['counting_point_key', 'date_key']
    for optional in ['direction_in_counts', 'direction_out_counts', 'total_counts']:
        if optional not in df.columns:
            df[optional] = None
        fact_cols.append(optional)

    df_final = df[fact_cols].drop_duplicates(
        subset=['counting_point_key', 'date_key']
    ).reset_index(drop=True)

    try:
        df_final.to_sql('FactCountings', engine, if_exists='append', index=False)
        print(f"  Gelukt! {len(df_final)} nieuwe tellingen toegevoegd aan FactCountings")
    except Exception as e:
        print(f"  Fout bij wegschrijven FactCountings: {e}")
