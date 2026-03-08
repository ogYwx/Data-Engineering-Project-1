import datetime
import pandas as pd
import glob
import os
import json
#import pymysql # Import niet nodig maar module is well nodig voor de connection_string
from sqlalchemy import create_engine

def get_engine():
    with open('DWH/connection_string.json', 'r') as file:
        data = json.load(file)

    return create_engine(data["connection_string"])

def fill_DimDate(engine):
    with open('DWH/DimDate_Procedure.sql', 'r') as file:
        sql_queries = file.read()

    queries = sql_queries.split(';')

    for query in queries:
        try:
            if query.strip() != '':
                cursor.execute(query)
                conn.commit()
                print("Query executed successfully!")
        except Exception as e:
            print("Error executing query:", str(e))

def fill_DimTime(engine):
    with open('DWH/DimTime_Procedure.sql', 'r') as file:
        sql_queries = file.read()

def fill_DimLocation(engine):
    # Code to fill the DimLocation table

    bestand = ""
    pass

def fill_DimTransportMode(engine):
    # Code to fill the DimTransportMode table

    bestand = "data/uitstoot_in_kg_CO2_per_km"
    if not os.path.exists(bestand):
        print(f"Bestand niet gevonden: {bestand}")
        return
    
    # bestand inlezen en kolom '0' wijzigen in 'uitstoot'
    df = pd.read_csv(bestand, sep=';')
    df = df.rename(columns={'0': 'uitstoot'})
    
    # Selecteer en hernoem kolommen naar database namen
    df = df[['Transportmiddel', 'uitstoot']]
    df = df.rename(columns={
        'Transportmiddel': 'transport_mode_name',
        'uitstoot': 'emission_of_co2_per_km'
    })

    # Voeg transport_mode_key toe (primary key)
    df['transport_mode_key'] = range(1, len(df) + 1)

    # Data in database steken
    try:
        df.to_sql('DimTransportMode', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df)} transportmiddelen toegevoegd")
    except Exception as e:
        print(f"Fout bij wegschrijven: {e}")

def fill_DimWeatherStation(engine):
    # Code to fill the DimWeatherStation table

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
    kolommen = ['WeatherStationKey', 'Name', 'point', 'Latitude', 'Longitude', 'altitude']
    
    # Controleer welke kolommen bestaan
    bestaande_kolommen = [k for k in kolommen if k in df.columns]
    if not bestaande_kolommen:
        print("Geen bruikbare kolommen gevonden!")
        return
    
    df = df[bestaande_kolommen]
    df = df.rename(columns={'altitude': 'Altitude', 'point': 'Point'})

    # Data in database steken
    try:
        df.to_sql('DimWeatherStation', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df)} weerstations toegevoegd")
    except Exception as e:
        print(f"Fout bij wegschrijven: {e}")

def fill_DimDepartment(engine):
    # Code to fill the DimDepartment table
    
    bestand = "data/20260209_Veerle_Depestele_Aantallen_per_Entiteit.xlsx"
    if not os.path.exists(bestand):
        print(f"Bestand niet gevonden: {bestand}")
        return
    
    # lees bestand in
    try:
        df = pd.read_excel(bestand)
        print(f"Excel ingelezen: {len(df)} rijen")
        print(f"Kolommen: {list(df.columns)}")
    except Exception as e:
        print(f"Fout bij inlezen Excel: {e}")
        return
    
    df = df.drop(['aantal'], axis = 1)
    df_unique = df[['Entiteit']].drop_duplicates().reset_index(drop=True)
    df_unique = df_unique.rename(columns={'Entiteit': 'entity'})

    # Voeg departement_key toe
    df_unique['departement_key'] = range(1, len(df_unique) + 1)
    
    # Data in database steken
    try:
        df_unique.to_sql('DimDepartement', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df_unique)} departementen toegevoegd")
    except Exception as e:
        print(f"Fout bij wegschrijven: {e}")

def fill_DimBlueBikeLocation(engine):
    # Code to fill the DimBlueBikeLocation table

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
    
     # Haal DimLocation op uit database
    df_location = pd.read_sql("SELECT location_key, latitude, longitude FROM DimLocation", engine)
    print(f"{len(df_location)} locaties gevonden in DimLocation")
    
    # Voeg de location_key toe via een merge op basis van coordinaten
    df_merged = df.merge(
        df_location[['location_key', 'latitude', 'longitude']],
        how='inner',
        on=['latitude', 'longitude']
    )
    
    print(f"{len(df_merged)} blue-bike locaties konden gekoppeld worden")
    
    # Maak de definitieve dataframe voor DimBlueBikeLocation
    df_final = pd.DataFrame({
        'blue_bikes_location_key': df_merged['id'],
        'location_key': df_merged['location_key'],  # Deze komt uit DimLocation
        'slot_type': 'blue-bike',
        'location_name': df_merged['name'],
        'location_description': df_merged['name']
    })
    
    # Data in database steken
    try:
        df.to_sql('DimBlueBikeLocation', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df)} blue bike locaties toegevoegd")
    except Exception as e:
        print(f"Fout bij wegschrijven: {e}")

def fill_DimEmployee(engine):
    # Code to fill the DimEmployee table

    bestand = "data/fietsvergoeding_personeel_HOGENT_2024_2025.csv"
    if not os.path.exists(bestand):
        print(f"Bestand niet gevonden: {bestand}")
        return
    
    # Lees CSV in
    df = pd.read_csv(bestand, sep=';')
    
    # Selecteer en hernoem kolommen
    df = df[['ID', 'Entiteit', 'Hoofdcampus']].rename(columns={
        'ID': 'employee_key',
        'Entiteit': 'entity',
        'Hoofdcampus': 'head_campus'
    })
    
    # Data in database steken
    try:
        df.to_sql('DimEmployee', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df)} werknemers toegevoegd")
    except Exception as e:
        print(f"Fout bij wegschrijven: {e}")

def fill_DimCountingPoint(engine):
    # Code to fill the DimCountingPoint table

    bestand = "data/telpalen_loc.csv"
    
    if not os.path.exists(bestand):
        print(f"Bestand niet gevonden: {bestand}")
        return
    
    df = pd.read_csv(bestand, sep=';')
    
    # Hernoem kolommen
    df = df.rename(columns={
        'counting_point_id': 'counting_point_key',
        'counting_point_name': 'counting_point_name',
        'first_data': 'first_data',
        'postalcode': 'postal_code',
    })
    
    # Voeg ontbrekende kolommen toe
    df['direction_name'] = None
    df['direction_name_in'] = None
    df['direction_name_out'] = None
    
    # Selecteer juiste kolommen
    kolommen = [
        'counting_point_key', 'counting_point_name', 'latitude', 'longitude',
        'first_data', 'granularity', 'directional', 'direction_name',
        'direction_name_in', 'direction_name_out', 'domain_id', 'domain_name',
        'description', 'postal_code', 'municipality', 'main_municipality', 'province'
    ]
    
    df = df[[k for k in kolommen if k in df.columns]]
    
    try:
        df.to_sql('DimCountingPoint', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df)} telpalen toegevoegd")
    except Exception as e:
        print(f"Fout bij wegschrijven: {e}")

def fill_FactDepartmentHeadCount(engine):
    # Code to fill the FactDepartmentHeadCount table
    bestand = 'data/20260209_Veerle_Depestele_Aantallen_per_Entiteit.xlsx'
    if not os.path.exists(bestand):
        print(f"Bestand niet gevonden: {bestand}")
        return
    
    # excel bestand inlezen
    df = pd.read_excel(bestand)
    print(f"Bestand ingelezen: {len(df)} rijen en {len(df.columns)} kolommen")
    
    # dimensie tabellen van foreign keys ophalen
    df_departement = pd.read_sql("SELECT departement_key, entity FROM DimDepartement", engine)
    df_date = pd.read_sql("SELECT date_key, year, month FROM DimDate", engine)

    # merge FactDepartmentHeadCount met de dimensietabellen
    df = df.merge(df_departement, how = 'inner', left_on = 'Entiteit', right_on = 'entity')
    df = df.merge(df_date, how = 'inner', left_on = ['JAAR', 'MAAND'], right_on = ['year', 'month'])

    # verwijder de onnodige kolommen en hernoem de 'aantal'-kolom
    df = df.drop(['JAAR', 'MAAND', 'year', 'month', 'Entiteit', 'entity'], axis = 1)
    df = df.rename(columns = {'aantal': 'count'})

    try:
        df.to_sql('FactDepartmentHeadCount', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df)} records toegevoegd aan FactDepartmentHeadCount")
    except Exception as e:
        print(f"Fout bij wegschrijven: {e}")

def fill_FactBlueBikeCounts(engine):
    csv_files = sorted(glob.glob("data/bluebike_locations_*.csv"))
    if not csv_files:
        print("Geen blue bike CSV bestanden gevonden")
        return

    dfs = []
    for f in csv_files:
        try:
            df_temp = pd.read_csv(f)
            parts = os.path.basename(f).replace("bluebike_locations_", "").replace(".csv", "").split("_")
            df_temp['date_key'] = int(parts[0])
            df_temp['time_key'] = int(parts[1][:2]) * 100 + int(parts[1][2:4])
            dfs.append(df_temp)
        except Exception as e:
            print(f"Fout bij inlezen {f}: {e}")

    if not dfs:
        return

    df = pd.concat(dfs, ignore_index=True)
    df = df.rename(columns={'id': 'blue_bikes_location_key', 'bikes_available': 'amount_available'})

    # Foreign key check: controleer of blue_bikes_location_key bestaat in DimBlueBikeLocation
    geldige_loc = pd.read_sql("SELECT blue_bikes_location_key FROM DimBlueBikeLocation", engine)
    df = df[df['blue_bikes_location_key'].isin(geldige_loc['blue_bikes_location_key'])]

    # Duplicaten vermijden
    try:
        bestaand = pd.read_sql("SELECT blue_bikes_location_key, date_key, time_key FROM FactBlueBikeCounts", engine)
        if not bestaand.empty:
            df = df.merge(bestaand, on=['blue_bikes_location_key', 'date_key', 'time_key'], how='left', indicator=True)
            df = df[df['_merge'] == 'left_only'].drop(columns=['_merge'])
    except Exception:
        pass

    df_final = df[['date_key', 'time_key', 'blue_bikes_location_key', 'amount_available']]

    try:
        df_final.to_sql('FactBlueBikeCounts', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df_final)} blue bike counts toegevoegd")
    except Exception as e:
        print(f"Fout bij wegschrijven: {e}")

def fill_FactMeteo(engine):
    # Code to fill the FactMeteo table

    bestand = 'data/aws_1day.csv'
    if not os.path.exists(bestand):
        print(f"Bestand niet gevonden: {bestand}")
        return
    
    # csv bestand inlezen
    df = pd.read_csv(bestand, sep=';')

    df = df.drop(['FID', 'the_geom', 'qc_flags'], axis = 1)

    # Dimensie tabellen ophalen uit database
    df_weatherstation = pd.read_sql("SELECT WeatherStationKey, WeatherStationID FROM DimWeatherStation", engine)
    df_date = pd.read_sql("SELECT date_key FROM DimDate", engine)

    # merge factmeteo met DimWeatherStation
    df = df.merge(df_weatherstation, how='inner', left_on="code", right_on="WeatherStationID")

    # timestamp converteren naar DateKey en TimeKey
    df['DateKey'] = df['Timestamp'].str[0:4] + df['Timestamp'].str[5:7] + df['Timestamp'].str[8:10]
    df['DateKey'] = df['DateKey'].astype(int)
    df['TimeKey'] = df['Timestamp'].str[11:13] + df['Timestamp'].str[14:16] + df['Timestamp'].str[17:19]
    df['TimeKey'] = df['TimeKey'].astype(int)
    
    # merge factmeteo met DimDate
    df = df.merge(df_date, how='inner', left_on=['DateKey'], right_on=['date_key'])

    # verwijder onnodige kolommen
    df = df.drop(['Name', 'Point', 'Latitude', 'Longitude', 'Altitude', 'WeatherStationID', 'date_key'], axis = 1)

    # hernoem kolommen
    df = df.rename(columns={
        "precip_quantity": "PrecipQuantity", 
        "temp_avg": "TempAvg", 
        "temp_max": "TempMax", 
        'temp_min': 'TempMin', 
        'temp_grass_pt100_avg': 'TempGrassPt100Avg', 
        'temp_soil_avg': 'TempSoilAvg', 
        'temp_soil_avg_5cm': 'TempSoilAvg5cm', 
        'temp_soil_avg_10cm': 'TempSoilAvg10cm', 
        'temp_soil_avg_20cm': 'TempSoilAvg20cm', 
        'temp_soil_avg_50cm': 'TempSoilAvg50cm', 
        'wind_speed_avg_10m': 'WindSpeedAvg10m', 
        'wind_speed_avg_30m': 'WindSpeedAvg30m', 
        'wind_gusts_speed': 'WindGustSpeed', 
        'humidity_rel_shelter_avg': 'HumidityRelShelterAvg', 
        'sun_duration': 'SunDuration', 
        'short_wave_from_sky_avg': 'ShortWaveFromSkyAvg', 
        'sun_int_avg': 'SunIntAvg'})
    
    try:
        df.to_sql('FactMeteo', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df)} records toegevoegd aan FactMeteo")
    except Exception as e:
        print(f"Fout bij wegschrijven: {e}")

def fill_FactBikeKilometersEmployee(engine):
    
    bestand = 'data/fietsvergoedingen_personeel_HOGENT_2024_2025.csv'
    if not os.path.exists(bestand):
        print(f"Bestand niet gevonden: {bestand}")
        return
    
    # Lees het CSV bestand
    df = pd.read_csv(bestand, sep=';')
    print(f"Bestand ingelezen: {len(df)} rijen")

    # Dimensie tabellen ophalen uit database
    df_date = pd.read_sql("SELECT date_key, month_year FROM DimDate", engine)
    df_departement = pd.read_sql("SELECT departement_key, entity FROM DimDepartement", engine)
    df_location = pd.read_sql("SELECT location_key, postal_code FROM DimLocation", engine)
    df_employee = pd.read_sql("SELECT employee_key FROM DimEmployee", engine)

    # Foreign keys toevoegen via merges
    df = df.merge(df_departement, how='inner', left_on='Entiteit', right_on='entity')
    df = df.merge(df_location, how='inner', left_on='Postcode of postcode groep', right_on='postal_code')
    df = df.merge(df_employee, how='inner', left_on='ID', right_on='employee_key')
    df = df.merge(df_date, how='inner', left_on='periode', right_on='month_year')

    # houd alleen de nodige kolommen bij en hernoemt 'totaal aantal km'
    df = df[['employee_key', 'departement_key', 'date_key', 'location_key', 'totaal aantal km']].rename(columns={
        'totaal aantal km': 'total_kilometers'
    })

    # controleren op duplicaten
    combinaties = df.groupby(['employee_key', 'departement_key', 'location_key', 'date_key']).size()
    if (combinaties > 1).any():
        print(f"WAARSCHUWING: {len(combinaties[combinaties > 1])} dubbele combinaties gevonden")
        
        # Als er duplicaten zijn, tel de kilometers bij elkaar op
        df = df.groupby(['employee_key', 'departement_key', 'location_key', 'date_key'], 
                        as_index=False)['total_kilometers'].sum()
        print(f"Na aggregatie: {len(df)} rijen")

    # data wegschrijven naar database
    try:
        df.to_sql('FactBikeKilometersEmployee', engine, if_exists='append', index=False)
        print(f"Gelukt! {len(df)} records toegevoegd aan FactBikeKilometersEmployee")
    except Exception as e:
        print(f"Fout bij wegschrijven: {e}")

def fill_FactCountings(engine):
    bestanden = glob.glob('../data-telpalen/*.csv')
    if not bestanden:
        return
        
    # Als er geen bestanden zijn, stoppen
    df = pd.concat((pd.read_csv(f) for f in bestanden), ignore_index=True)

    # Filter negatieve waarden
    df = df[df['total_counts'] >= 0]

    # Filter datums in de toekomst
    vandaag = int(datetime.datetime.today().strftime('%Y%m%d'))
    if 'date_key' in df.columns:
        df = df[df['date_key'] <= vandaag]

    # Controleer of de telpaal bestaat in DimCountingPoint (Foreign Key)
    geldige_palen = pd.read_sql("SELECT counting_point_key FROM DimCountingPoint", engine)
    if 'counting_point_key' in df.columns:
        df = df[df['counting_point_key'].isin(geldige_palen['counting_point_key'])]

    # controleren of de telling (dag + locatie) al bestaat
    bestaand = pd.read_sql("SELECT counting_point_key, date_key FROM FactCountings", engine)
    if not bestaand.empty and 'counting_point_key' in df.columns and 'date_key' in df.columns:
        df = df.merge(bestaand, on=['counting_point_key', 'date_key'], how='left', indicator=True)
        df = df[df['_merge'] == 'left_only'].drop(columns=['_merge'])

    if not df.empty:
        df.to_sql('FactCountings', engine, if_exists='append', index=False)
        print(f"FactCountings: {len(df)} tellingen toegevoegd.")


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
    fill_DimCountingPoint(engine)
    fill_FactCountings(engine)

def main():
    run_pipeline()

if __name__ == "__main__":
    main()