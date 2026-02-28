import pandas as pd
import glob
import os

def run_pipeline():
    engine = get_engine()
    fill_DimLocation(engine)
    fill_DimTransportMode(engine)
    fill_DimWeatherStation(engine)
    fill_FactMeteo(engine)
    fill_DimDepartment(engine)
    fill_FactDepartmentHeadCount(engine)
    fill_DimBlueBikeLocation(engine)
    fill_FactBlueBikeCounts(engine)
    fill_DimEmployee(engine)
    fill_FactBikeKilometersEmployee(engine)

def main():
    run_pipeline()

if __name__ == "__main__":
    main()

def get_engine():
    #TO DO
    pass

def fill_DimLocation(engine):
    # TO DO
    pass

def fill_DimTransportMode(engine):

    bestand = "data/uitstoot_in_kg_CO2_per_km.csv"
    
    if not os.path.exists(bestand):
        print(f"Bestand niet gevonden: {bestand}")
        return
    
    # bestand inlezen en kolom '0' wijzigen in 'uitstoot'
    df = pd.read_csv(bestand, sep=';')
    df = df.rename(columns={'0': 'uitstoot'})
    df = df[['Transportmiddel', 'uitstoot']]
    
    # Data in database steken
    try:
        df.to_sql('DimTransportMode', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df)} transportmiddelen toegevoegd")
    except Exception as e:
        print(f"Fout bij wegschrijven: {e}")

def fill_DimWeatherStation(engine):

    # Zoek het CSV bestand met weerstations
    csv_files = glob.glob("data/aws_station.csv")
    if not csv_files:
        print("Geen weerstations CSV bestand gevonden")
        return
    
    # Gebruik het meest recente bestand
    bestand = max(csv_files, key=os.path.getctime)
    print(f"Bestand gevonden: {os.path.basename(bestand)}")
    
    # Lees CSV in
    df = pd.read_csv(bestand)
    print(f"{len(df)} weerstations ingelezen")
    kolommen = ['WeatherStationKey', 'Name', 'Latitude', 'Longitude', 
                'altitude', 'postcode', 'gemeente', 'provincie']
    
    # Controleer welke kolommen echt bestaan in de CSV
    bestaande_kolommen = [k for k in kolommen if k in df.columns]
    df = df[bestaande_kolommen]
    
    # Data in database steken
    try:
        df.to_sql('DimWeatherStation', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df)} weerstations toegevoegd")
    except Exception as e:
        print(f"Fout bij wegschrijven: {e}")

def fill_DimEmployee(engine):

    bestand = "data/fietsvergoeding_personeel_HOGENT_2024_2025.csv"
    if not os.path.exists(bestand):
        print(f"Bestand niet gevonden: {bestand}")
        return
    
    # Lees CSV in
    df = pd.read_csv(bestand, sep=';')
    kolommen = ['ID', 'Entiteit', 'Hoofdcampus']

    # controleer of deze kolommen bestaan
    missend = [k for k in kolommen if k not in df.columns]
    if missend:
        print(f"Deze kolommen ontbreken: {missend}")
        print(f"Beschikbare kolommen: {list(df.columns)}")
        return
    
    # Houd alleen de gewenste kolommen over
    df = df[kolommen]
    
    # Data in database steken
    try:
        df.to_sql('DimEmployee', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df)} werknemers toegevoegd")
    except Exception as e:
        print(f"Fout bij wegschrijven: {e}")

def fill_DimBlueBikeLocation(engine):

    # Zoek het CSV bestand met blue bike locaties
    csv_files = glob.glob("data/bluebike_locations_*.csv")
    if not csv_files:
        print("Geen blue bike CSV bestand gevonden")
        return
    
    # Gebruik het meest recente bestand
    bestand = max(csv_files, key=os.path.getctime)
    print(f"Bestand gevonden: {os.path.basename(bestand)}")
    
    # Lees CSV in
    df = pd.read_csv(bestand)
    print(f"{len(df)} blue bike locaties ingelezen")
    kolommen = ['id','type','name','state','latitude','longitude',
                'radius','zone','bikes_available','slug']
    
    # Controleer welke kolommen echt bestaan in de CSV
    bestaande_kolommen = [k for k in kolommen if k in df.columns]
    df = df[bestaande_kolommen]
    
    # Data in database steken
    try:
        df.to_sql('DimBlueBikeLocation', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df)} blue bike locaties toegevoegd")
    except Exception as e:
        print(f"Fout bij wegschrijven: {e}")

def fill_DimDepartment(engine):
    # TO DO
    pass
def fill_FactMeteo(engine):
    # TO DO
    pass

def fill_FactDepartmentHeadCount(engine):
    # TO DO
    pass

def fill_FactBlueBikeCounts(engine):
    # TO DO
    pass

def fill_FactBikeKilometersEmployee(engine):
    # TO DO
    pass