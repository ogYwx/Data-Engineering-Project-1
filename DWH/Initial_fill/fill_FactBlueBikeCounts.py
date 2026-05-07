import glob
import os
import pandas as pd

def fill_FactBlueBikeCounts(engine):
    """Vul FactBlueBikeCounts met beschikbare fietsen per locatie per tijdstip.
    Ondersteunt zowel oude als nieuwe CSV-formaten.
    """

    oude_files   = sorted(glob.glob("data/bluebike_data/bluebike_locations_*.csv"))
    nieuwe_files = sorted(glob.glob("data/blue_bike_dinsdag_7_april_2026/aantal_fietsen_blue_bike_*.csv"))
    alle_files   = oude_files + nieuwe_files

    if not alle_files:
        print("Geen blue bike CSV bestanden gevonden")
        return

    print(f"Gevonden: {len(oude_files)} oude bestanden, {len(nieuwe_files)} nieuwe bestanden")

    geldige_loc   = pd.read_sql("SELECT blue_bikes_location_key, id FROM DimBlueBikeLocation", engine)
    geldige_dates = pd.read_sql("SELECT date_key FROM DimDate", engine)
    geldige_times = pd.read_sql("SELECT time_key FROM DimTime", engine)

    CHUNK_SIZE = 100
    totaal = len(alle_files)
    print(f"Verwerken van {totaal} bestanden in chunks van {CHUNK_SIZE}...")

    totaal_ingevoegd = 0

    for i in range(0, totaal, CHUNK_SIZE):
        chunk_files = alle_files[i:i + CHUNK_SIZE]
        dfs = []

        for f in chunk_files:
            try:
                df_temp = pd.read_csv(f)

                if f in oude_files:
                    filename = os.path.basename(f).replace("bluebike_locations_", "").replace(".csv", "")
                    parts    = filename.split("_")
                    date_key = int(parts[0])
                    time_key = int(parts[1][:2]) * 100 + int(parts[1][2:4])
                    df_temp['date_key'] = date_key
                    df_temp['time_key'] = time_key
                else:
                    df_temp['date_key'] = df_temp['registration_date'].astype(int)
                    df_temp['time_key'] = df_temp['registration_time'].astype(int)

                dfs.append(df_temp)

            except Exception as e:
                print(f"Fout bij inlezen {os.path.basename(f)}: {e}")

        if not dfs:
            continue

        df = pd.concat(dfs, ignore_index=True)

        df = df[df['id'].isin(geldige_loc['id'])]
        df = df[df['date_key'].isin(geldige_dates['date_key'])]
        df = df[df['time_key'].isin(geldige_times['time_key'])]

        df = df.merge(
            geldige_loc[['id', 'blue_bikes_location_key']],
            on='id',
            how='left'
        )

        df_final = pd.DataFrame({
            'date_key'               : df['date_key'],
            'time_key'               : df['time_key'],
            'blue_bikes_location_key': df['blue_bikes_location_key'],
            'blue_bikes_available'   : df['blue_bikes_available'],
            'e_bikes_available'      : df['e_bikes_available'],
            'total_bikes_available'  : df['total_bikes_available'],
            'bikes_in_use'           : df['max_capacity'] - df['blue_bikes_available']
        })

        df_final = df_final.drop_duplicates(
            subset=['blue_bikes_location_key', 'date_key', 'time_key']
        ).reset_index(drop=True)

        try:
            df_final.to_sql('FactBlueBikeCounts', engine, if_exists='append', index=False)
            totaal_ingevoegd += len(df_final)
            print(f"  Chunk {i//CHUNK_SIZE + 1}: {len(df_final)} rijen ingevoegd ({min(i+CHUNK_SIZE, totaal)}/{totaal} bestanden)")
        except Exception as e:
            print(f"Fout bij wegschrijven chunk {i//CHUNK_SIZE + 1}: {e}")

        del df, df_final, dfs  # free memory after each chunk

    print(f"Gelukt! {totaal_ingevoegd} rijen totaal toegevoegd aan FactBlueBikeCounts")
