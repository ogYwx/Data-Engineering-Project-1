import os
import pandas as pd

def fill_DimTransportMode(engine):
    """Vul DimTransportMode met transportmiddelen en hun CO2-uitstoot."""
    bestand = "data/uitstoot_in_kg_CO2_per_km"
    if not os.path.exists(bestand):
        print(f"Bestand niet gevonden: {bestand}")
        return

    df = pd.read_csv(bestand, sep=';')

    # Zoek de uitstoot-kolom behalve transportmiddel kolom
    uitstoot_col = None
    for col in df.columns:
        if col != 'Transportmiddel':
            uitstoot_col = col
            break

    if uitstoot_col is None:
        print("Geen uitstoot-kolom gevonden!")
        return

    df = df.rename(columns={
        'Transportmiddel': 'transport_mode_name',
        uitstoot_col: 'emission_of_co2_per_km'
    })

    # Zorg dat de uitstoot numeriek is (komma → punt)
    df['emission_of_co2_per_km'] = (
        df['emission_of_co2_per_km']
        .astype(str)
        .str.replace(',', '.')
        .astype(float)
    )

    # primary key toevoegen als auto-increment 
    #df['transport_mode_key'] = range(1, len(df) + 1) # wordt automatisch toegekent in de SQL server

    try:
        df.to_sql('DimTransportMode', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df)} transportmiddelen toegevoegd aan DimTransportMode")
    except Exception as e:
        print(f"Fout bij wegschrijven DimTransportMode: {e}")
