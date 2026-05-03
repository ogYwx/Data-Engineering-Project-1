from speech_to_text import speech_to_text, get_geldige_locaties, tekst_naar_intent, get_engine
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error

def get_weather_data(locatie, engine):
    query = """
        SELECT fm.DateKey, fm.TempAvg 
        FROM DimWeatherStation dws 
        JOIN FactMeteo fm ON dws.WeatherStationKey = fm.WeatherStationKey 
        WHERE dws.Name = ?
    """
    df = pd.read_sql_query(query, engine, params=[locatie])

    dt = pd.to_datetime(df["DateKey"], format='%Y%m%d')
    df["DayOfYear"] = dt.dt.dayofyear
    df["Month"]     = dt.dt.month
    df["Year"]      = dt.dt.year
    df["Datum"]     = dt

    df = df.sort_values("DateKey").reset_index(drop=True)
    df = df.dropna(subset=["TempAvg"])

    return df


def voorspel_weer(locatie, dagen, engine):
    # data ophalen 
    df = get_weather_data(locatie, engine)

    voorspellingen = []
    laatste_datum = df["Datum"].iloc[-1]

    for dag in range(1, dagen + 1):
        # Target: temperatuur X dagen in de toekomst
        df[f"target"] = df["TempAvg"].shift(-dag)
        df_clean = df.dropna(subset=["target"])

        # Tijdreeks split: eerste 80% train, laatste 20% test
        split    = int(len(df_clean) * 0.8)
        train_df = df_clean.iloc[:split]
        test_df  = df_clean.iloc[split:]

        features = ["DayOfYear", "Month", "Year"]

        x_train = train_df[features]
        y_train = train_df["target"]
        x_test  = test_df[features]
        y_test  = test_df["target"]

        # Model trainen
        model = RandomForestRegressor(random_state=42)
        model.fit(x_train, y_train)

        # MAE berekenen
        y_pred    = model.predict(x_test)
        mae_model = mean_absolute_error(y_test, y_pred)

        # Voorspelling maken voor de toekomst
        toekomst_datum = laatste_datum + pd.Timedelta(days=dag)
        x_future = pd.DataFrame([{
            "DayOfYear": toekomst_datum.dayofyear,
            "Month":     toekomst_datum.month,
            "Year":      toekomst_datum.year,
        }])

        temp_voorspelling = model.predict(x_future)[0]

        voorspellingen.append({
            "datum":       toekomst_datum.date(),
            "voorspelling": round(temp_voorspelling, 2),
            "mae":          round(mae_model, 2),
        })

        # Cleanup voor volgende iteratie
        df.drop(columns=["target"], inplace=True)

    return pd.DataFrame(voorspellingen)



def voorspel_fietsers(locatie, dagen, engine):
    pass

def voorspel_bluebikes(locatie, dagen, engine):
    pass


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

