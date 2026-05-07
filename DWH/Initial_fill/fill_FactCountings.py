import re
import os
import glob
import datetime
import pandas as pd

def fill_FactCountings(engine): 
    """Vul FactCountings met telgegevens uit telpalen CSV bestanden."""

    telpalen_map = "data-ophalen/data-telpalen"
    
    # Controleer of de map bestaat
    if not os.path.exists(telpalen_map):
        print(f"Map {telpalen_map} niet gevonden")
        return
    
    # Vind alle CSV bestanden in de map
    telpalen_bestanden = glob.glob(os.path.join(telpalen_map, "*.csv"))
    print(f"{len(telpalen_bestanden)} telpalen bestanden gevonden in {telpalen_map}")
    
    if not telpalen_bestanden:
        print("Geen telpalen data bestanden gevonden")
        return

    # Haal geldige counting_point_keys op uit DimCountingPoint
    # zodat we bestanden kunnen matchen op ID
    geldige_palen = pd.read_sql(
        "SELECT counting_point_key, counting_point_name FROM DimCountingPoint", 
        engine
    )
    geldige_palen_set = set(geldige_palen['counting_point_key'].dropna().astype(int))
    print(f"  {len(geldige_palen_set)} geldige telpalen in DimCountingPoint")

    # Lees alle telpalen bestanden in
    dfs_met_key = []
    skipped = []
    
    for bestand in telpalen_bestanden:
        try:
            # Sla locatie/metadata bestanden over  
            basename = os.path.basename(bestand).lower()
            if 'loc' in basename or 'lijst' in basename:
                continue
            
            # Robuuste ID-extractie: zoek alle getallen in de bestandsnaam om te gebruiken als key
            bestandsnaam = os.path.basename(bestand).replace('.csv', '')
            matches = re.findall(r'\d+', bestandsnaam)
            
            if not matches:
                skipped.append((bestandsnaam, "geen numeriek ID gevonden"))
                continue
            
            # Probeer het juiste ID te vinden door te matchen met DimCountingPoint
            telpunt_id = None
            
            # Strategie 1: probeer elk gevonden getal als ID
            # Begin met het laatste getal (meest voorkomend patroon) 
            for candidate in reversed(matches):
                candidate_int = int(candidate)
                if candidate_int in geldige_palen_set:
                    telpunt_id = candidate_int
                    break
            

            # Strategie 2: als geen match, neem het laatste getal als fallback
            if telpunt_id is None:
                telpunt_id = int(matches[-1])
            

            df_temp = pd.read_csv(bestand, sep=',')
            
            if df_temp.empty:
                skipped.append((bestandsnaam, "leeg bestand"))
                continue
            
            df_temp['counting_point_key'] = telpunt_id
            dfs_met_key.append(df_temp)
            
        except Exception as e:
            print(f"  Fout bij inlezen {os.path.basename(bestand)}: {e}")

    if skipped:
        print(f"  {len(skipped)} bestanden overgeslagen:")
        for naam, reden in skipped[:10]:
            print(f"    - {naam}: {reden}")

    if not dfs_met_key:
        print("Geen bruikbare telpalen data gevonden")
        return

    # Combineer alle bestanden 
    df = pd.concat(dfs_met_key, ignore_index=True)
    print(f"Totaal: {len(df)} tellingen ingelezen")
    
    # Hernoem kolommen voor database namen
    kolom_mapping_lower = {
        'date_registration': 'date_key',
        'directionincounts': 'direction_in_counts',
        'directionoutcounts': 'direction_out_counts',
        'totalcounts': 'total_counts',
    }
    

    actual_mapping = {}
    for col in df.columns:
        col_lower = col.lower().strip()
        if col_lower in kolom_mapping_lower:
            actual_mapping[col] = kolom_mapping_lower[col_lower]
    
    df = df.rename(columns=actual_mapping)
    
    # Zoek de datum kolom en convert naar date_key
    date_col = None
    for col in df.columns:
        if col == 'date_key':
            date_col = col
            break
        elif col.lower() in ('date_registration', 'date', 'datum', 'registration_date'):
            date_col = col
            break
    
    if date_col is None:
        print("Geen datumkolom gevonden!")
        print(f"Beschikbare kolommen: {list(df.columns)}")
        return
    
    if date_col != 'date_key':
        df = df.rename(columns={date_col: 'date_key'})
    
    # Zet datum om naar het juiste formaat (YYYYMMDD) voor date_key
    df['date_key'] = pd.to_datetime(df['date_key'], errors='coerce') # coerce maakt ongeldig data NaN
    df = df.dropna(subset=['date_key'])
    df['date_key'] = df['date_key'].dt.strftime('%Y%m%d').astype(int)
    
    # Zorg dat telkolommen numeriek zijn ipv string
    for col in ['direction_in_counts', 'direction_out_counts', 'total_counts']:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
    
    # Verwijder rijen met ongeldige tellingen
    for col in ['direction_in_counts', 'direction_out_counts', 'total_counts']:
        if col in df.columns:
            df = df[df[col].isna() | (df[col] >= 0)]
    
    # Verwijder toekomstige datums
    vandaag = int(datetime.datetime.today().strftime('%Y%m%d'))
    df = df[df['date_key'] <= vandaag]
    
    # Filter op geldige foreign keys
    geldige_dates = pd.read_sql("SELECT date_key FROM DimDate", engine)
    
    df = df[df['counting_point_key'].isin(geldige_palen_set)]
    df = df[df['date_key'].isin(geldige_dates['date_key'])]
    
    print(f"  {len(df)} rijen na filter op geldige foreign keys")
    
    # Controleer welke telpalen uit DimCountingPoint NIET in FactCountings zitten
    gevonden_palen = set(df['counting_point_key'].unique())
    ontbrekend = geldige_palen_set - gevonden_palen
    if ontbrekend:
        print(f"  WAARSCHUWING: {len(ontbrekend)} telpalen uit DimCountingPoint hebben geen data")
        # Toon de namen van ontbrekende telpalen
        ontbrekend_namen = geldige_palen[
            geldige_palen['counting_point_key'].isin(ontbrekend)
        ][['counting_point_key', 'counting_point_name']]
        for _, row in ontbrekend_namen.head(20).iterrows():
            print(f"    - ID {row['counting_point_key']}: {row['counting_point_name']}")
    
    # Selecteer de relevante kolommen 
    fact_cols = ['counting_point_key', 'date_key']
    for col in ['direction_in_counts', 'direction_out_counts', 'total_counts']:
        if col in df.columns:
            fact_cols.append(col)
    
    # Verwijder eventuele duplicaten (dezelfde combinatie mag niet twee keer voorkomen)
    df_final = df[fact_cols].drop_duplicates(
        subset=['counting_point_key', 'date_key']
    ).reset_index(drop=True)

    print(f"Te schrijven kolommen: {list(df_final.columns)}")
    print(f"  {len(df_final)} unieke records klaar om weg te schrijven")
    
    # Schrijf de data weg naar de database
    try:
        df_final.to_sql('FactCountings', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df_final)} tellingen toegevoegd aan FactCountings")
    except Exception as e:
        print(f"Fout bij wegschrijven FactCountings: {e}")
