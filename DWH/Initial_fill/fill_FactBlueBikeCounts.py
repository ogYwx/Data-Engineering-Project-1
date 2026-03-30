import glob
import os
import pandas as pd

def fill_FactBlueBikeCounts(engine):
    """Vul FactBlueBikeCounts met beschikbare fietsen per locatie per tijdstip."""
    csv_files = sorted(glob.glob("data/bluebike_locations_*.csv"))
    if not csv_files:
        print("Geen blue bike CSV bestanden gevonden")
        return

    # Haal geldige foreign keys op
    geldige_loc = pd.read_sql("SELECT blue_bikes_location_key, id FROM DimBlueBikeLocation", engine)
    geldige_dates = pd.read_sql("SELECT date_key FROM DimDate", engine)
    geldige_times = pd.read_sql("SELECT time_key FROM DimTime", engine)

    dfs = []
    for f in csv_files:
        try:
            df_temp = pd.read_csv(f)
            # Parse datum en tijd uit bestandsnaam: bluebike_locations_YYYYMMDD_HHMMSS.csv
            filename = os.path.basename(f).replace("bluebike_locations_", "").replace(".csv", "")
            parts = filename.split("_")
            date_key = int(parts[0])
            time_key = int(parts[1][:2]) * 100 + int(parts[1][2:4])
            df_temp['date_key'] = date_key
            df_temp['time_key'] = time_key
            dfs.append(df_temp)
        except Exception as e:
            print(f"Fout bij inlezen {os.path.basename(f)}: {e}")

    if not dfs:
        return

    df = pd.concat(dfs, ignore_index=True)

    # Filter op geldige id en foreign keys
    df = df[df['id'].isin(geldige_loc['id'])]
    df = df[df['date_key'].isin(geldige_dates['date_key'])]
    df = df[df['time_key'].isin(geldige_times['time_key'])]

    df = df.merge(
        geldige_loc[['id', 'blue_bikes_location_key']],
        on='id',
        how='left'
    )

    # Bouw de finale dataframe

    df_final = pd.DataFrame({
        'date_key': df['date_key'],
        'time_key': df['time_key'],
        'blue_bikes_location_key': df['blue_bikes_location_key'],
        'blue_bikes_available': df['blue_bikes_available'],
        'e_bikes_available': df['e_bikes_available'],
        'total_bikes_available': df['total_bikes_available'],
        'bikes_in_use': df['max_capacity'] - df['blue_bikes_available']
    })

    # Dedupliceer
    df_final = df_final.drop_duplicates(
        subset=['blue_bikes_location_key', 'date_key', 'time_key']
    ).reset_index(drop=True)

    try:
        df_final.to_sql('FactBlueBikeCounts', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df_final)} blue bike counts toegevoegd aan FactBlueBikeCounts")
    except Exception as e:
        print(f"Fout bij wegschrijven FactBlueBikeCounts: {e}")
