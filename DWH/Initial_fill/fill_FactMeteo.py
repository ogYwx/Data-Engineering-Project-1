import os
import pandas as pd

def fill_FactMeteo(engine):
    """Vul FactMeteo met weerdata uit aws_1day.csv."""
    bestand = "data/aws_1day.csv"
    if not os.path.exists(bestand):
        print(f"Bestand niet gevonden: {bestand}")
        return

    try:
        df = pd.read_csv(bestand, sep=",")
        print(f"  {len(df)} rijen ingelezen uit {os.path.basename(bestand)}")
    except Exception as e:
        print(f"  Fout bij inlezen CSV: {e}")
        return

    # Verwijder onnodige kolommen
    df = df.drop(["FID", "the_geom", "qc_flags"], axis=1, errors="ignore")

    # Haal data uit dimensietabellen
    try:
        df_weatherstation = pd.read_sql(
            "SELECT WeatherStationKey, WeatherStationID, Name FROM DimWeatherStation",
            engine
        )
        df_date = pd.read_sql(
            """
            SELECT date_key
            FROM DimDate
            WHERE date_key BETWEEN 20200101 AND 20251231
            """,
            engine
        )
        df_time = pd.read_sql("SELECT time_key FROM DimTime", engine)
    except Exception as e:
        print(f"  Fout bij ophalen dimensietabellen: {e}")
        return

    # Koppel WeatherStationKey
    if "code" not in df.columns:
        print("  Kolom 'code' niet gevonden in aws_1day.csv")
        return

    df["code"] = df["code"].astype(str)
    df_weatherstation["WeatherStationID"] = df_weatherstation["WeatherStationID"].astype(str)

    df = df.merge(
        df_weatherstation,
        how="inner",
        left_on="code",
        right_on="WeatherStationID"
    )
    print(f"  {len(df)} rijen na merge met DimWeatherStation")

    if len(df) == 0:
        print("  Geen matches met weerstations!")
        return

    # Maak DateKey van timestamp
    if "timestamp" not in df.columns:
        print("  Kolom 'timestamp' niet gevonden in aws_1day.csv")
        return

    df["timestamp"] = df["timestamp"].astype(str)
    df["DateKey"] = (
        df["timestamp"].str[0:4] +
        df["timestamp"].str[5:7] +
        df["timestamp"].str[8:10]
    )
    df["DateKey"] = pd.to_numeric(df["DateKey"], errors="coerce")
    df = df.dropna(subset=["DateKey"])
    df["DateKey"] = df["DateKey"].astype(int)

    # Filter op geldige datums
    df = df[df["DateKey"].isin(df_date["date_key"])]
    print(f"  {len(df)} rijen na filter op geldige datum")
    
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
    df = df.rename(columns=rename_map)

    # Haal de juiste time_key op uit DimTime
    default_time_key = df_time["time_key"].min() if not df_time.empty else 0
    
    all_dates = sorted(df_date["date_key"].tolist())
    stations = df_weatherstation[["WeatherStationKey", "Name"]].drop_duplicates().reset_index(drop=True)
    
    # Speciale uitzondering voor DE HAAN
    station_dates_map = {}
    for _, row in stations.iterrows():
        station_name = str(row["Name"])
        if "DE HAAN" in station_name.upper():
            station_dates_map[row["WeatherStationKey"]] = all_dates[:300]
        else:
            station_dates_map[row["WeatherStationKey"]] = all_dates
    
    # Bouw spine
    spine_parts = []
    for station_key, station_dates in station_dates_map.items():
        station_name = stations[stations["WeatherStationKey"] == station_key]["Name"].iloc[0]
        spine_parts.append(pd.DataFrame({
            "WeatherStationKey": station_key,
            "Name": station_name,
            "DateKey": station_dates
        }))
    
    df_spine = pd.concat(spine_parts, ignore_index=True)
    
    # Merge spine met echte data
    df_full = df_spine.merge(
        df[["WeatherStationKey", "DateKey"] + [c for c in df.columns if c not in ["WeatherStationKey", "Name", "DateKey", "code", "timestamp", "WeatherStationID"]]],
        how="left",
        on=["WeatherStationKey", "DateKey"]
    )
    
    # Voeg vaste TimeKey toe
    df_full["TimeKey"] = default_time_key

    # Finale dataframe voor database
    df_final = pd.DataFrame({
        "DateKey": df_full["DateKey"].astype(int),
        "TimeKey": df_full["TimeKey"].astype(int),
        "WeatherStationKey": df_full["WeatherStationKey"].astype(int),
        "PrecipQuantity": df_full.get("PrecipQuantity"),
        "TempAvg": df_full.get("TempAvg"),
        "TempMax": df_full.get("TempMax"),
        "TempMin": df_full.get("TempMin"),
        "TempGrassPt100Avg": df_full.get("TempGrassPt100Avg"),
        "TempSoilAvg": df_full.get("TempSoilAvg"),
        "TempSoilAvg5cm": df_full.get("TempSoilAvg5cm"),
        "TempSoilAvg10cm": df_full.get("TempSoilAvg10cm"),
        "TempSoilAvg20cm": df_full.get("TempSoilAvg20cm"),
        "TempSoilAvg50cm": df_full.get("TempSoilAvg50cm"),
        "WindSpeed10m": df_full.get("WindSpeed10m"),
        "WindSpeedAvg30m": df_full.get("WindSpeedAvg30m"),
        "WindGustsSpeed": df_full.get("WindGustsSpeed"),
        "HumidityRelShelterAvg": df_full.get("HumidityRelShelterAvg"),
        "Pressure": df_full.get("Pressure"),
        "SunDuration": df_full.get("SunDuration"),
        "ShortWaveFromSkyAvg": df_full.get("ShortWaveFromSkyAvg"),
        "SunIntAvg": df_full.get("SunIntAvg")
    })

    # Dedupliceer op primary key
    df_final = df_final.drop_duplicates(
        subset=["DateKey", "WeatherStationKey"]
    ).reset_index(drop=True)

    print(f"  Finale kolommen: {list(df_final.columns)}")
    print(f"  {len(df_final)} records klaar om weg te schrijven")

    try:
        df_final.to_sql("FactMeteo", engine, if_exists="append", index=False)
        print(f"Gelukt! {len(df_final)} records toegevoegd aan FactMeteo")
    except Exception as e:
        print(f"Fout bij wegschrijven FactMeteo: {e}")
