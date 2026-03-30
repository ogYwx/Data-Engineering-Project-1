import os
import datetime
import pandas as pd
from sqlalchemy import text

def update_DimTransportMode_SCD(engine):
    """Ik pas Slowly Changing Dimension Type 2 toe: oude data blijft, gewijzigde uitstoot krijgt een nieuwe rij."""
    bestand = "data/uitstoot_in_kg_CO2_per_km"
    if not os.path.exists(bestand):
        print(f"  Bestand niet gevonden: {bestand}")
        return

    df_new = pd.read_csv(bestand, sep=';')

    uitstoot_col = next((c for c in df_new.columns if c != 'Transportmiddel'), None)

    if uitstoot_col is None:
        print("  Geen uitstoot-kolom gevonden!")
        return

    df_new = df_new.rename(columns={
        'Transportmiddel': 'transport_mode_name',
        uitstoot_col: 'emission_of_co2_per_km'
    })

    df_new['emission_of_co2_per_km'] = (
        df_new['emission_of_co2_per_km']
        .astype(str)
        .str.replace(',', '.')
        .astype(float)
    )

    vandaag = datetime.date.today()

    # Haal bestaande actieve records op
    try:
        df_existing = pd.read_sql(
            "SELECT * FROM DimTransportMode WHERE is_current = 1", engine
        )
    except Exception:
        try:
            df_existing = pd.read_sql("SELECT * FROM DimTransportMode", engine)
            if 'is_current' not in df_existing.columns:
                with engine.connect() as conn:
                    try:
                        conn.execute(text("""
                            ALTER TABLE DimTransportMode 
                            ADD effective_date DATE DEFAULT GETDATE()
                        """))
                        conn.execute(text("""
                            ALTER TABLE DimTransportMode 
                            ADD end_date DATE NULL
                        """))
                        conn.execute(text("""
                            ALTER TABLE DimTransportMode 
                            ADD is_current BIT DEFAULT 1
                        """))
                        conn.commit()

                        conn.execute(text("""
                            UPDATE DimTransportMode 
                            SET is_current = 1, effective_date = GETDATE() 
                            WHERE is_current IS NULL
                        """))
                        conn.commit()
                        print("  SCD kolommen toegevoegd aan DimTransportMode")
                    except Exception as e2:
                        print(f"  Kon SCD kolommen niet toevoegen: {e2}")
                df_existing = pd.read_sql("SELECT * FROM DimTransportMode WHERE is_current = 1", engine)
        except Exception:
            df_existing = pd.DataFrame()

    if df_existing.empty:
        # Eerste keer vullen
        #df_new['transport_mode_key'] = range(1, len(df_new) + 1) # Wordt automatisch in de SQL server aangepast
        df_new['effective_date'] = vandaag
        df_new['end_date'] = None
        df_new['is_current'] = True
        try:
            df_new.to_sql('DimTransportMode', engine, if_exists='append', index=False)
            print(f"  Gelukt! {len(df_new)} vervoermiddelen toegevoegd (eerste keer)")
        except Exception as e:
            print(f"  Fout: {e}")
        return

    rows_to_close = []
    rows_to_insert = []

    for _, new_row in df_new.iterrows():
        name = new_row['transport_mode_name']
        new_emission = new_row['emission_of_co2_per_km']

        match = df_existing[df_existing['transport_mode_name'] == name]

        if match.empty:
            # Nieuw vervoermiddel
            rows_to_insert.append({
                'transport_mode_name': name,
                'emission_of_co2_per_km': new_emission,
                'effective_date': vandaag,
                'end_date': None,
                'is_current': True
            })
            print(f"    NIEUW: {name} (uitstoot: {new_emission})")
        else:
            existing_emission = match.iloc[0]['emission_of_co2_per_km']
            existing_key = match.iloc[0]['transport_mode_key']

            if abs(existing_emission - new_emission) > 0.0001:
                # Uitstoot gewijzigd: sluit oud af, maak nieuw aan
                rows_to_close.append(int(existing_key))
                rows_to_insert.append({
                    'transport_mode_name': name,
                    'emission_of_co2_per_km': new_emission,
                    'effective_date': vandaag,
                    'end_date': None,
                    'is_current': True
                })
                print(f"    GEWIJZIGD: {name} ({existing_emission} -> {new_emission})")

    # Sluit oude rijen af
    if rows_to_close:
        with engine.connect() as conn:
            for key in rows_to_close:
                conn.execute(text(
                    "UPDATE DimTransportMode SET is_current = 0, end_date = :end_date "
                    "WHERE transport_mode_key = :key"
                ), {'end_date': vandaag, 'key': key})
            conn.commit()
            print(f"  {len(rows_to_close)} oude records afgesloten")
    
    # Voeg nieuwe rijen toe
    if rows_to_insert:
        df_insert = pd.DataFrame(rows_to_insert)
        try:
            df_insert.to_sql('DimTransportMode', engine, if_exists='append', index=False)
            print(f"  Gelukt! {len(df_insert)} nieuwe/gewijzigde vervoermiddelen toegevoegd")
        except Exception as e:
            print(f"  Fout bij toevoegen: {e}")
    else:
        print("  Geen wijzigingen in vervoermiddelen")
