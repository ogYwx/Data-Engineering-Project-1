from speech_to_text import speech_to_text, get_geldige_locaties, tekst_naar_intent, get_engine
import pandas as pd
import numpy as np
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OrdinalEncoder
from sklearn.model_selection import train_test_split
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error
from statsmodels.tsa.holtwinters import ExponentialSmoothing
import warnings

# def get_weather_data(locatie, engine):
#     query = """
#         SELECT fm.DateKey, fm.TempAvg 
#         FROM DimWeatherStation dws 
#         JOIN FactMeteo fm ON dws.WeatherStationKey = fm.WeatherStationKey 
#         WHERE dws.Name = ?
#     """
#     df = pd.read_sql_query(query, engine, params=[locatie])

#     dt = pd.to_datetime(df["DateKey"], format='%Y%m%d')
#     df["DayOfYear"] = dt.dt.dayofyear
#     df["Month"]     = dt.dt.month
#     df["Year"]      = dt.dt.year
#     df["Datum"]     = dt

#     df = df.sort_values("DateKey").reset_index(drop=True)
#     df = df.dropna(subset=["TempAvg"])

#     return df


def voorspel_weer(locatie, dagen, engine):
    # data ophalen
    query = """
        SELECT fm.DateKey, fm.TempAvg 
        FROM DimWeatherStation dws 
        JOIN FactMeteo fm ON dws.WeatherStationKey = fm.WeatherStationKey 
        WHERE dws.Name = ?
    """
    df = pd.read_sql_query(query, engine, params=(locatie,))

    dt = pd.to_datetime(df["DateKey"], format='%Y%m%d')
    df["DayOfYear"] = dt.dt.dayofyear
    df["Month"]     = dt.dt.month
    df["Year"]      = dt.dt.year
    df["Datum"]     = dt

    df = df.sort_values("DateKey").reset_index(drop=True)
    df = df.dropna(subset=["TempAvg"])


    df = df.sort_values("DateKey").reset_index(drop=True)
    df["TempAvg_vorige_week"] = df["TempAvg"].shift(7)
    df = df.dropna(subset=["TempAvg"])

    # 80/20 split
    split    = int(len(df) * 0.8)
    train_df = df.iloc[:split]
    test_df  = df.iloc[split:]

    # features en target
    x_train = train_df[["DayOfYear"]]
    y_train = train_df["TempAvg"]

    x_test  = test_df[["DayOfYear"]]
    y_test  = test_df["TempAvg"]

    # model trainen 
    model = RandomForestRegressor(random_state=42)
    model.fit(x_train, y_train)

    # MAE berekenen
    y_pred    = model.predict(x_test)
    mae_model = mean_absolute_error(y_test, y_pred)

    # toekomst voorspellen voor X dagen
    laatste_datum = df["Datum"].iloc[-1]
    voorspellingen = []

    for dag in range(1, dagen + 1):
        toekomst_datum = laatste_datum + pd.Timedelta(days=dag)

        x_future = pd.DataFrame([{
            "DayOfYear": toekomst_datum.dayofyear,
        }])

        temp_voorspelling = model.predict(x_future)[0]

        voorspellingen.append({
            "datum":        toekomst_datum.date(),
            "voorspelling": round(temp_voorspelling, 2),
            "mae":          round(mae_model, 2),
        })

    return pd.DataFrame(voorspellingen)


def train_fietsers_model(df) -> tuple: # (model, mae)
    # Splits data op in features (X) en target (y)
    X = df.drop(columns=["count", "date"])
    y = np.log1p(df["count"])

    # Identificieer str kolommen
    categorical_cols = ["counting_point_name", "province"]
    numeric_cols = [col for col in X.columns if col not in categorical_cols]

    # Preprocessing
    preprocessor = ColumnTransformer(
        transformers=[
            ("cat", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1), categorical_cols),
            ("num", "passthrough", numeric_cols)
        ]
    )

    # Splits data op in trein data (80%) en test data (20%)
    # Shuffle op False gezet om data chronoligisch te houden
    X_train, X_test, y_train, y_test = train_test_split(X, y, train_size=0.8, test_size=0.2, random_state=42, shuffle=False)

    # maak model aan
    model = Pipeline(
        steps=[
            ("preprocessing", preprocessor),
            ("regressor", HistGradientBoostingRegressor(
                    max_iter=300,
                    learning_rate=0.05,
                    max_depth=50,
                    random_state=42
                )
            )
        ]
    )

    # trein het model
    model.fit(X_train, y_train)

    # MAE berekenen
    y_pred_log = model.predict(X_test)

    y_pred = np.expm1(y_pred_log)
    y_true = np.expm1(y_test)

    mae = mean_absolute_error(y_true, y_pred)

    #y_pred = model.predict(X_test)
    #mae = mean_absolute_error(y_test, y_pred)

    return (model, mae)

def voorspel_fietsers(locatie:str, dagen:int, engine):
    assert 1 <= dagen <= 7, "dagen moet tussen 1 of 7 dagen zitten"
    
    def get_telpaal_data(location:str) -> pd.DataFrame:

        # haal telpaal data op
        df_fact_countings = pd.read_sql(
            f"""
                SELECT
                    fc.date_key as date,
                    dc.counting_point_name,
                    dc.province,
                    fc.direction_in_counts,
                    fc.direction_out_counts,
                    fc.total_counts as count
                FROM FactCountings fc
                JOIN DimCountingPoint dc on dc.counting_point_key = fc.counting_point_key
                WHERE dc.counting_point_name = '{location}'
            """,
            engine
        )

        # haal weer data op
        df_weather = pd.read_sql(
            f"""
                SELECT
                    fm.DateKey as date,
                    dw.province,
                    fm.PrecipQuantity as precip_quantity,
                    fm.TempAvg as temp_avg,
                    fm.TempMax as temp_max,
                    fm.TempMin as temp_min,
                    fm.TempGrassPt100Avg as temp_grass_pt_100_avg,
                    fm.TempSoilAvg as temp_soil_avg,
                    fm.TempSoilAvg5cm as temp_soil_avg_5_cm,
                    fm.TempSoilAvg10cm as temp_soil_avg_10_cm,
                    fm.TempSoilAvg20cm as temp_soil_avg_20_cm,
                    fm.TempSoilAvg50cm as temp_soil_avg_50_cm,
                    fm.WindSpeed10m as wind_speed_10_m,
                    fm.WindGustsSpeed as wind_gusts_speed,
                    fm.HumidityRelShelterAvg as humidity_rel_shelter_avg,
                    fm.Pressure as pressure,
                    fm.SunDuration as sun_duration,
                    fm.ShortWaveFromSkyAvg as short_wave_from_sky_avg,
                    fm.SunIntAvg as sun_int_avg
                FROM FactMeteo fm
                JOIN DimWeatherStation dw on dw.WeatherStationKey = fm.WeatherStationKey
            """,
            engine
        )

        # groepeer weer data op datum en provincie en vind het gemiddelde van de rest
        df_weather_grouped = (
            df_weather
            .groupby(["date", "province"], as_index=False)
            .mean(numeric_only=True)
        )

        # zet alle provincie data in kleine letters om zeker te zijn dat de merge werkt
        df_fact_countings["province"] = df_fact_countings["province"].str.strip().str.lower()
        df_weather_grouped["province"] = df_weather_grouped["province"].str.strip().str.lower()

        # merge het weer data op de telpalen op datum en provincie
        df_merged = pd.merge(
            left=df_fact_countings,
            right=df_weather_grouped,
            how="left",
            on=["date", "province"]
        )

        df_merged = df_merged.sort_values(["counting_point_name", "date"])

        df_merged["lag_1"] = df_merged.groupby("counting_point_name")["count"].shift(1)
        df_merged["lag_7"] = df_merged.groupby("counting_point_name")["count"].shift(7)

        df_merged["lag_diff"] = df_merged["lag_1"] - df_merged["lag_7"]

        df_merged["rolling_mean_7"] = (
            df_merged.groupby("counting_point_name")["count"]
            .shift(1)
            .rolling(7)
            .mean()
        )

        df_merged = df_merged.dropna(subset=["lag_1", "lag_7", "rolling_mean_7"])

        weather_cols = [
            col for col in df_merged.columns
            if col not in [
                "date", "counting_point_name", "province",
                "count", "direction_in_counts", "direction_out_counts"
            ]
        ]

        df_merged = df_merged.sort_values(["date"])

        df_merged[weather_cols] = df_merged[weather_cols].ffill().bfill()

        # drop missende data
        df_cleaned = df_merged.copy()#.dropna()

        df_cleaned[weather_cols] = df_cleaned[weather_cols].fillna(
            df_cleaned[weather_cols].median()
        )

        df_cleaned["date"] = pd.to_datetime(df_cleaned["date"], format="%Y%m%d")

        
        df_cleaned["day_of_month"] = df_cleaned["date"].dt.day
        df_cleaned["month"] = df_cleaned["date"].dt.month
        df_cleaned["year"] = df_cleaned["date"].dt.year

        df_cleaned["day_of_week"] = df_cleaned["date"].dt.dayofweek # weekend vs weekday
        df_cleaned["is_weekend"] = (df_cleaned["day_of_week"] >= 5).astype(int)
        df_cleaned["is_summer"] = df_cleaned["month"].isin([6, 7, 8]).astype(int)

        # sorteer op datum
        df_final = df_cleaned.sort_values(by=["date", "counting_point_name"])

        # --- verifieert of data wel klopt ---
        data = df_final.copy()

        # Check alleen data waar in en out counts bestaan
        mask = data["direction_in_counts"].notna() & data["direction_out_counts"].notna()

        data["expected_total"] = (
            data["direction_in_counts"] +
            data["direction_out_counts"]
        )

        df_incorrect = data[mask & (data["count"] != data["expected_total"])]

        if not df_incorrect.empty:
            print("Er is foutieve data...")
            print(df_incorrect)
        else:
            return data.drop(
                ["direction_in_counts", "direction_out_counts", "expected_total"],
                axis=1
            )
    
    df = get_telpaal_data(location=locatie)
    (model, mae) = train_fietsers_model(df)

    df_loc = df.copy() #df[df["counting_point_name"].str.lower() == locatie.lower()].copy()
    df_loc = df_loc.sort_values("date")

    laatste_n_dagen = df_loc[["date", "count"]].tail(7).copy()
    laatste_n_dagen.rename(columns={"count": "observed_count"}, inplace=True)

    weather_cols = [
        "precip_quantity",
        "temp_avg",
        "temp_max",
        "temp_min",
        "temp_grass_pt_100_avg",
        "temp_soil_avg",
        "temp_soil_avg_5_cm",
        "temp_soil_avg_10_cm",
        "temp_soil_avg_20_cm",
        "temp_soil_avg_50_cm",
        "wind_speed_10_m",
        "wind_gusts_speed",
        "humidity_rel_shelter_avg",
        "pressure",
        "sun_duration",
        "short_wave_from_sky_avg",
        "sun_int_avg"
    ]
    weather_mean = df[weather_cols].mean()

    past = df_loc.copy()
    predictions = []

    for i in range(dagen):
        last_row = past.iloc[-1:].copy()

        # Volgende datum
        next_date = pd.to_datetime(last_row["date"].iloc[0]) + pd.Timedelta(days=1)
        new_row = last_row.copy()
        new_row["date"] = next_date

        # Volgend weer
        new_row.loc[:, weather_cols] = weather_mean.values

        # Nieuwe features
        new_row["day_of_week"] = pd.to_datetime(next_date).dayofweek
        new_row["month"] = pd.to_datetime(next_date).month
        new_row["day_of_month"] = pd.to_datetime(next_date).day

        # Update lag features
        new_row["lag_1"] = past.iloc[-1]["count"]
        new_row["lag_7"] = past.iloc[-7]["count"]

        new_row["rolling_mean_7"] = past["count"].tail(7).mean()
        new_row["lag_diff"] = new_row["lag_1"] - new_row["lag_7"]

        # Model input
        X_new = new_row.drop(columns=["count", "date"])

        # Predict (log → echt)
        pred_log = model.predict(X_new)
        pred = np.expm1(pred_log)[0]

        # Clipping (geen negatieve counts)
        pred = max(0, pred)

        new_row["count"] = pred

        # Sla de voorspelling op
        predictions.append({
            "date": next_date,
            "predicted_count": round(pred, 2),
            "mean absolute error": round(mae, 2)
        })

        # Append de voorspelling aan het verleden (past) voor de volgende iteratie
        past = pd.concat([past, new_row], ignore_index=True)

    df_prediction = pd.DataFrame(predictions)

    laatste_n_dagen["predicted_count"] = None
    df_prediction["observed_count"] = None

    df_final = pd.concat([laatste_n_dagen, df_prediction])
    df_final = df_final.sort_values("date").reset_index(drop=True)
    df_final["date"] = pd.to_datetime(df_final["date"]).dt.normalize()

    return df_final

def voorspel_bluebikes(locatie, dagen, engine):
    warnings.filterwarnings('ignore')
    
    assert 1 <= dagen <= 7, "dagen moet tussen 1 en 7 liggen"
    
    # data ophalen
    query = f"""
    SELECT 
        dd.date_key,
        dd.year,
        dd.month,
        dd.day_of_week,
        CASE WHEN dd.day_of_week IN (6, 7) THEN 1 ELSE 0 END AS is_weekend,
        fbbc.bikes_in_use
    FROM FactBlueBikeCounts fbbc
    JOIN DimBlueBikeLocation dbl ON fbbc.blue_bikes_location_key = dbl.blue_bikes_location_key
    JOIN DimDate dd ON fbbc.date_key = dd.date_key
    WHERE dbl.name = '{locatie}'
      AND fbbc.bikes_in_use IS NOT NULL
      AND fbbc.bikes_in_use >= 0
    ORDER BY dd.date_key
    """
    
    df = pd.read_sql(query, engine)
    
    if len(df) == 0:
        print(f"Geen data gevonden voor station: {locatie}")
        return pd.DataFrame()
    
    # zet datum om en sorteer
    df['date'] = pd.to_datetime(df['date_key'].astype(str), format='%Y%m%d')
    df = df.sort_values('date')
    df = df.set_index('date')
    
    print(f"Data voor {locatie}: {len(df)} dagen beschikbaar")
    
    # controleer of er genoeg data is
    if len(df) < 14:
        print("Waarschuwing: minder dan 14 dagen data, voorspelling kan onnauwkeurig zijn")
    
    # split in training (80%) en test (20%) - chronologisch
    train_size = int(len(df) * 0.8)
    train = df.iloc[:train_size]
    test = df.iloc[train_size:]
    
    # triple exponential smoothing (holt-winters)
    try:
        model = ExponentialSmoothing(
            train['bikes_in_use'],
            seasonal_periods=7,
            trend='add',
            seasonal='add'
        )
        fitted_model = model.fit()
        
        # evalueer op testdata als die er is
        if len(test) > 0:
            predictions = fitted_model.forecast(len(test))
            mae = mean_absolute_error(test['bikes_in_use'], predictions)
            print(f"Holt-Winters MAE op testdata: {mae:.2f} fietsen")
        else:
            mae = None
            
    except Exception as e:
        print(f"Holt-Winters niet mogelijk: {e}")
        print("Valt terug op simpele seizoensvoorspelling")
        
        # fallback: naive seizoensvoorspelling
        fitted_model = None
        mae = None
    
    # voorspelling voor de komende dagen
    laatste_datum = df.index[-1]
    voorspelde_datums = [laatste_datum + pd.Timedelta(days=i+1) for i in range(dagen)]
    
    if fitted_model is not None:
        # gebruik holt-winters voor voorspelling
        forecast = fitted_model.forecast(dagen)
        voorspellingen = forecast.values
        mae_waarde = mae if mae is not None else fitted_model.params.get('smoothing_level', 0)
    else:
        # fallback: gebruik data van vorige week
        voorspellingen = []
        for i in range(dagen):
            vorige_week_datum = laatste_datum - pd.Timedelta(days=7 - i)
            if vorige_week_datum in df.index:
                waarde = df.loc[vorige_week_datum, 'bikes_in_use']
            else:
                waarde = df['bikes_in_use'].iloc[-7:].mean()
            voorspellingen.append(waarde)
        voorspellingen = np.array(voorspellingen)
        mae_waarde = df['bikes_in_use'].std() if len(df) > 0 else 0
    
    # resultaten als DataFrame
    resultaten = pd.DataFrame({
        'datum': voorspelde_datums,
        'voorspelling': np.round(voorspellingen, 0).astype(int),
        'mae': round(mae_waarde, 2)
    })
    
    return resultaten


def voer_voorspelling_uit(intent, engine):
    locatie = intent["locatie"]
    dagen   = intent["dagen"]

    if intent["intent"] == "weer":
        return voorspel_weer(locatie, dagen, engine)
    elif intent["intent"] == "fietsers":
        return voorspel_fietsers(locatie, dagen, engine)
    elif intent["intent"] == "blue_bikes":
        return voorspel_bluebikes(locatie, dagen, engine)
    else:
        raise ValueError("Onbekende intent")



if __name__ == "__main__":

    tekst = speech_to_text()

    if not tekst:
        print("Niet verstaan, stoppen.")
        exit()

    engine   = get_engine()
    locaties = get_geldige_locaties(engine)
    intent   = tekst_naar_intent(tekst, locaties)
    print(f"Intent: {intent}")


    if intent["intent"] and intent["locatie"]:
        result = voer_voorspelling_uit(intent, engine)
        print(result)
    else:
        print("Vraag niet begrepen, probeer opnieuw.")

