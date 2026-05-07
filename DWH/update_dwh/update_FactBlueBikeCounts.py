import os
import glob
import datetime
import pandas as pd

def update_FactBlueBikeCounts(engine):
    """Voeg nieuwe blue-bike tellingen toe met controles op dubbels, foreign keys en toekomstige datums."""
    
    # Zoek naar nieuwe blue-bike CSV bestanden
    csv_files = sorted(glob.glob("data/bluebike_data/bluebike_locations_*.csv"))
    if not csv_files:
        print("  Geen blue bike CSV bestanden gevonden")
        return

    # Haal geldige foreign keys op
    try:
        geldige_loc = pd.read_sql("SELECT blue_bikes_location_key FROM DimBlueBikeLocation", engine)
        geldige_dates = pd.read_sql("SELECT date_key FROM DimDate", engine)
        geldige_times = pd.read_sql("SELECT time_key FROM DimTime", engine)
        print(f"  {len(geldige_loc)} geldige blue-bike locaties in DWH")
        print(f"  {len(geldige_dates)} geldige datums in DWH")
        print(f"  {len(geldige_times)} geldige tijden in DWH")
    except Exception as e:
        print(f"  Fout bij ophalen foreign keys: {e}")
        return

    # Haal bestaande tellingen op om dubbels te voorkomen
    try:
        df_bestaand = pd.read_sql(
            "SELECT blue_bikes_location_key, date_key, time_key FROM FactBlueBikeCounts", 
            engine
        )
        bestaande_combinaties = set(
            zip(df_bestaand['blue_bikes_location_key'], df_bestaand['date_key'], df_bestaand['time_key'])
        )
        print(f"  {len(df_bestaand)} bestaande tellingen in DWH")
    except Exception as e:
        print(f"  Fout bij ophalen bestaande data: {e}")
        bestaande_combinaties = set()

    vandaag = int(datetime.datetime.today().strftime('%Y%m%d'))
    dfs_nieuw = []

    for f in csv_files:
        try:
            df_temp = pd.read_csv(f)
            
            # Parse datum en tijd uit bestandsnaam: bluebike_locations_YYYYMMDD_HHMMSS.csv
            filename = os.path.basename(f).replace("bluebike_locations_", "").replace(".csv", "")
            parts = filename.split("_")
            date_key = int(parts[0])
            
            # Controleer op toekomstige datums
            if date_key > vandaag:
                print(f"  Bestand {os.path.basename(f)} overgeslagen (toekomstige datum: {date_key})")
                continue
                
            time_key = int(parts[1][:2]) * 100 + int(parts[1][2:4])
            
            df_temp['date_key'] = date_key
            df_temp['time_key'] = time_key
            dfs_nieuw.append(df_temp)
            print(f"  {len(df_temp)} rijen uit {os.path.basename(f)}")
            
        except Exception as e:
            print(f"  Fout bij inlezen {os.path.basename(f)}: {e}")

    if not dfs_nieuw:
        print("  Geen nieuwe blue-bike tellingen om te verwerken")
        return

    df = pd.concat(dfs_nieuw, ignore_index=True)
    print(f"  Totaal {len(df)} nieuwe tellingen ingelezen")

    # Filter negatieve waarden
    for col in ['blue_bikes_available', 'e_bikes_available', 'total_bikes_available']:
        if col in df.columns:
            voor_filter = len(df)
            df = df[df[col] >= 0]
            if voor_filter - len(df) > 0:
                print(f"  {voor_filter - len(df)} rijen met negatieve {col} verwijderd")

    # Filter op geldige foreign keys
    voor_filter = len(df)
    df = df[df['id'].isin(geldige_loc['blue_bikes_location_key'])]
    print(f"  {voor_filter - len(df)} rijen verwijderd (ongeldige blue-bike locatie)")

    voor_filter = len(df)
    df = df[df['date_key'].isin(geldige_dates['date_key'])]
    print(f"  {voor_filter - len(df)} rijen verwijderd (ongeldige datum)")

    voor_filter = len(df)
    df = df[df['time_key'].isin(geldige_times['time_key'])]
    print(f"  {voor_filter - len(df)} rijen verwijderd (ongeldige tijd)")

    # Verwijder dubbels op basis van bestaande combinaties
    if bestaande_combinaties:
        voor_filter = len(df)
        df['combinatie'] = list(zip(df['id'], df['date_key'], df['time_key']))
        df = df[~df['combinatie'].isin(bestaande_combinaties)]
        df = df.drop('combinatie', axis=1)
        print(f"  {voor_filter - len(df)} dubbele tellingen verwijderd")

    # Verwijder ook dubbels binnen de nieuwe data zelf
    voor_filter = len(df)
    df = df.drop_duplicates(subset=['id', 'date_key', 'time_key'])
    print(f"  {voor_filter - len(df)} dubbele tellingen binnen nieuwe data verwijderd")

    if len(df) == 0:
        print("  Geen nieuwe blue-bike tellingen om toe te voegen")
        return

    # Bouw de finale dataframe
    df_final = pd.DataFrame({
        'date_key': df['date_key'],
        'time_key': df['time_key'],
        'blue_bikes_location_key': df['id'],
        'blue_bikes_available': df['blue_bikes_available'] if 'blue_bikes_available' in df.columns else None,
        'e_bikes_available': df['e_bikes_available'] if 'e_bikes_available' in df.columns else None,
        'total_bikes_available': df['total_bikes_available'] if 'total_bikes_available' in df.columns else None,
        'bikes_in_use': df['max_capacity'] - df['blue_bikes_available']
    })

    # Schrijf weg naar database
    try:
        df_final.to_sql('FactBlueBikeCounts', engine, if_exists='append', index=False)
        print(f"  Gelukt! {len(df_final)} nieuwe blue-bike tellingen toegevoegd aan FactBlueBikeCounts")
    except Exception as e:
        print(f"  Fout bij wegschrijven FactBlueBikeCounts: {e}")
