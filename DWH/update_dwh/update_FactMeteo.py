import os
import datetime
import pandas as pd

def update_FactMeteo(engine):
    
    bestand = '/home/vicuser/School/data-engineering-project-i-2025-2026-dep-g20/data/aws_1day.csv'
    if not os.path.exists(bestand):
        print("  Geen nieuwe weerdata CSV bestand gevonden")
        return

    print(f"  Bestand gevonden: {os.path.basename(bestand)}")
    df_new = pd.read_csv(bestand, sep=',')
    print(f"  {len(df_new)} nieuwe metingen ingelezen uit CSV")

    # Verwijder onnodige kolommen
    df_new = df_new.drop(['FID', 'the_geom', 'qc_flags'], axis=1, errors='ignore')

    # Haal weerstations op voor foreign key check
    try:
        df_weerstations = pd.read_sql(
            "SELECT WeatherStationKey, WeatherStationID, Name FROM DimWeatherStation", 
            engine
        )
        print(f"  {len(df_weerstations)} weerstations gevonden in DWH")
    except Exception as e:
        print(f"  Fout bij ophalen weerstations: {e}")
        return

    # Haal DimDate en DimTime op
    try:
        df_date = pd.read_sql("SELECT date_key FROM DimDate", engine)
        df_time = pd.read_sql("SELECT time_key FROM DimTime", engine)
    except Exception as e:
        print(f"  Fout bij ophalen DimDate/DimTime: {e}")
        return

    # Controleer op kolom 'code'
    if "code" not in df_new.columns:
        print("  Kolom 'code' niet gevonden in CSV!")
        return

    # Voeg WeatherStationKey toe via merge op station code
    df_new["code"] = df_new["code"].astype(str)
    df_weerstations["WeatherStationID"] = df_weerstations["WeatherStationID"].astype(str)
    
    df_new = df_new.merge(
        df_weerstations,
        how="inner",
        left_on="code",
        right_on="WeatherStationID"
    )
    print(f"  {len(df_new)} rijen na merge met DimWeatherStation")

    if len(df_new) == 0:
        print("  Geen matches met weerstations!")
        return

    # Controleer op kolom 'timestamp'
    if "timestamp" not in df_new.columns:
        print("  Kolom 'timestamp' niet gevonden in CSV!")
        return

    # Maak DateKey van timestamp
    df_new["timestamp"] = df_new["timestamp"].astype(str)
    df_new["DateKey"] = (
        df_new["timestamp"].str[0:4] +
        df_new["timestamp"].str[5:7] +
        df_new["timestamp"].str[8:10]
    )
    df_new["DateKey"] = pd.to_numeric(df_new["DateKey"], errors="coerce")
    df_new = df_new.dropna(subset=["DateKey"])
    df_new["DateKey"] = df_new["DateKey"].astype(int)

    heeft_tijd = False
    try:
        # Check of er een niet-00:00 tijd in zit
        df_new["TimeKey_raw"] = (
            df_new["timestamp"].str[11:13] +
            df_new["timestamp"].str[14:16] +
            df_new["timestamp"].str[17:19]
        )
        df_new["TimeKey_raw"] = pd.to_numeric(df_new["TimeKey_raw"], errors="coerce")
        
        # Kijk of er tijden zijn die niet 0 zijn
        if df_new["TimeKey_raw"].notna().any() and (df_new["TimeKey_raw"] != 0).any():
            heeft_tijd = True
            df_new["TimeKey"] = df_new["TimeKey_raw"]
            print("  Tijdinformatie gedetecteerd in data")
        else:
            print("  Geen bruikbare tijdinformatie (alleen 00:00), gebruik default tijd")
    except Exception:
        # Geen tijdinformatie beschikbaar
        heeft_tijd = False
        print("  Geen tijdinformatie in timestamp, gebruik default tijd")

    # Filter toekomstige datums
    vandaag = int(datetime.datetime.today().strftime('%Y%m%d'))
    voor_filter = len(df_new)
    df_new = df_new[df_new["DateKey"] <= vandaag]
    print(f"  {voor_filter - len(df_new)} metingen verwijderd (toekomstige datums)")

    # Filter op geldige datum
    df_new = df_new[df_new["DateKey"].isin(df_date["date_key"])]
    print(f"  {len(df_new)} rijen na filter op geldige datum")

    if len(df_new) == 0:
        print("  Geen geldige meteorijen na filter")
        return

    if heeft_tijd:
        # Filter op geldige tijd
        df_new = df_new[df_new["TimeKey"].isin(df_time["time_key"])]
        print(f"  {len(df_new)} rijen na filter op geldige tijd")
        
        if len(df_new) == 0:
            print("  Geen geldige meteorijen na tijdfilter")
            return
        
        # Aggregatie naar dag-niveau (als er meerdere metingen per dag zijn)
        dag_kolommen = ['WeatherStationKey', 'Name', 'DateKey']
        meet_kolommen = [col for col in df_new.columns if col not in dag_kolommen + ['timestamp', 'code', 'WeatherStationID', 'TimeKey_raw', 'TimeKey']]
        
        # Controleer of er meerdere metingen per dag zijn
        dag_telling = df_new.groupby(dag_kolommen).size()
        if (dag_telling > 1).any():
            print("  Meerdere metingen per dag gedetecteerd, aggregeren naar dag-niveau")
            agg_map = {col: 'first' for col in meet_kolommen if col in df_new.columns}
            df_new = df_new.groupby(dag_kolommen, as_index=False).agg(agg_map)
            
            # Bepaal meest voorkomende TimeKey per station
            df_time_mode = (
                df_new.groupby(["WeatherStationKey", "TimeKey"])
                .size()
                .reset_index(name="cnt")
                .sort_values(["WeatherStationKey", "cnt", "TimeKey"], ascending=[True, False, True])
                .drop_duplicates(subset=["WeatherStationKey"])
                [["WeatherStationKey", "TimeKey"]]
                .rename(columns={"TimeKey": "DefaultTimeKey"})
            )
            df_new = df_new.merge(df_time_mode, how="left", on="WeatherStationKey")
            df_new["TimeKey"] = df_new["DefaultTimeKey"].fillna(df_new["TimeKey"])
            df_new = df_new.drop(columns=["DefaultTimeKey"], errors="ignore")
    else:
        # Geen tijdinformatie: gebruik vaste default tijd
        default_time_key = df_time["time_key"].min() if not df_time.empty else 0
        df_new["TimeKey"] = default_time_key
        print(f"  Gebruik vaste TimeKey: {default_time_key}")

    # Haal bestaande data op om dubbels te voorkomen
    try:
        df_bestaand = pd.read_sql("SELECT DateKey, WeatherStationKey FROM FactMeteo", engine)
        print(f"  {len(df_bestaand)} bestaande metingen in DWH")
        bestaande_combinaties = set(zip(df_bestaand['DateKey'], df_bestaand['WeatherStationKey']))
    except Exception as e:
        print(f"  Fout bij ophalen bestaande data: {e}")
        bestaande_combinaties = set()

    # Verwijder dubbels (bestaande combinaties)
    voor_filter = len(df_new)
    df_new['combinatie'] = list(zip(df_new['DateKey'], df_new['WeatherStationKey']))
    df_new = df_new[~df_new['combinatie'].isin(bestaande_combinaties)]
    df_new = df_new.drop('combinatie', axis=1)
    print(f"  {voor_filter - len(df_new)} dubbele metingen verwijderd")

    # Verwijder ook dubbels binnen de nieuwe data zelf
    voor_filter = len(df_new)
    df_new = df_new.drop_duplicates(subset=['DateKey', 'WeatherStationKey'])
    print(f"  {voor_filter - len(df_new)} dubbele metingen binnen nieuwe data verwijderd")

    if len(df_new) == 0:
        print("  Geen nieuwe metingen om toe te voegen")
        return

    # Hernoem meetwaarden naar database kolomnamen
    rename_map = {
        "precip_quantity": "PrecipQuantity",
        "temp_avg": "TempAvg",
        "temp_max": "TempMax",
        "temp_min": "TempMin",
        "temp_grass_pt100_avg": "TempGrassPt100Avg",
        "temp_soil_avg": "TempSoilAvg",
        "temp_soil_avg_5cm": "TempSoilAvg5cm",
        "temp_soil_avg_10cm": "TempSoilAvg10cm",
        "temp_soil_avg_20cm": "TempSoilAvg20cm",
        "temp_soil_avg_50cm": "TempSoilAvg50cm",
        "wind_speed_10m": "WindSpeed10m",
        "wind_speed_avg_30m": "WindSpeedAvg30m",
        "wind_gusts_speed": "WindGustsSpeed",
        "humidity_rel_shelter_avg": "HumidityRelShelterAvg",
        "pressure": "Pressure",
        "sun_duration": "SunDuration",
        "short_wave_from_sky_avg": "ShortWaveFromSkyAvg",
        "sun_int_avg": "SunIntAvg"
    }
    
    # Alleen kolommen hernoemen die bestaan
    for oud, nieuw in rename_map.items():
        if oud in df_new.columns:
            df_new = df_new.rename(columns={oud: nieuw})

    # Finale dataframe voor database
    df_final = pd.DataFrame({
        "DateKey": df_new["DateKey"].astype(int),
        "TimeKey": df_new["TimeKey"].astype(int),
        "WeatherStationKey": df_new["WeatherStationKey"].astype(int),
        "PrecipQuantity": df_new.get("PrecipQuantity"),
        "TempAvg": df_new.get("TempAvg"),
        "TempMax": df_new.get("TempMax"),
        "TempMin": df_new.get("TempMin"),
        "TempGrassPt100Avg": df_new.get("TempGrassPt100Avg"),
        "TempSoilAvg": df_new.get("TempSoilAvg"),
        "TempSoilAvg5cm": df_new.get("TempSoilAvg5cm"),
        "TempSoilAvg10cm": df_new.get("TempSoilAvg10cm"),
        "TempSoilAvg20cm": df_new.get("TempSoilAvg20cm"),
        "TempSoilAvg50cm": df_new.get("TempSoilAvg50cm"),
        "WindSpeed10m": df_new.get("WindSpeed10m"),
        "WindSpeedAvg30m": df_new.get("WindSpeedAvg30m"),
        "WindGustsSpeed": df_new.get("WindGustsSpeed"),
        "HumidityRelShelterAvg": df_new.get("HumidityRelShelterAvg"),
        "Pressure": df_new.get("Pressure"),
        "SunDuration": df_new.get("SunDuration"),
        "ShortWaveFromSkyAvg": df_new.get("ShortWaveFromSkyAvg"),
        "SunIntAvg": df_new.get("SunIntAvg")
    })

    print(f"  Finale kolommen: {list(df_final.columns)}")
    print(f"  {len(df_final)} metingen klaar om toe te voegen")

    # Schrijf de nieuwe metingen weg naar de database
    try:
        df_final.to_sql('FactMeteo', engine, if_exists='append', index=False)
        print(f"  Gelukt! {len(df_final)} nieuwe metingen toegevoegd aan FactMeteo")
    except Exception as e:
        print(f"  Fout bij wegschrijven FactMeteo: {e}")
