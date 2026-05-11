# Machine Learning – Analyses en voorspellingen

Deze map bevat machine learning analyses en een interactief dashboard voor
voorspellingen op basis van data uit het DWH.

## Analyses per student

### Arthur Billiau
- **Reeks 1 – Analyse 3:** KMeans clusteranalyse van Blue-bike stations op basis van gemiddeld gebruik per dag van de week.
- **Reeks 2 – Analyse 3:** Tijdreeksvoorspelling van uitgeleende fietsen per Blue-bike station via Holt-Winters en een naïeve voorspeller.

### Joeri Vermeulen
- **Reeks 1 – Analyse 1:** Anomaliedetectie op telpaaldata gecombineerd met weerdata per provincie.
- **Reeks 2 – Analyse 1:** Voorspelling van het aantal fietsers per telpaal via een `HistGradientBoostingRegressor` voor de komende 1–7 dagen.

### Oguzcan Celikoz
- **Reeks 1 – Analyse 2:** Classificatie van de maand op basis van weerdata via een `RandomForestClassifier`.
- **Reeks 2 – Analyse 2:** Temperatuurvoorspelling via een `RandomForestRegressor`.


## Interactief dashboard

### `dashboard.py`
Streamlit-dashboard waarmee gebruikers via **spraak of tekst** een
voorspelling kunnen opvragen. Het dashboard:
1. Zet spraak om naar tekst via `speech_to_text.py`
2. Extraheert de intent (weer / fietsers / blue_bikes) en locatie via een
   LLM (Groq)
3. Voert de bijhorende voorspelling uit en toont een interactieve grafiek op de dashboard in de browser


### `intention.py`
Bevat de voorspellingsfuncties die door het dashboard worden aangeroepen:
* `voorspel_weer()` – temperatuurvoorspelling via Random Forest
* `voorspel_fietsers()` – fietstelling voorspelling via HistGradientBoosting
* `voorspel_bluebikes()` – Blue-bike uitleningen via Holt-Winters

### `speech_to_text.py`
Verwerkt audio-input Recognition en stuurt de tekst naar de LLM voor intentieherkenning.

## Vereisten

* Een geldige `GROQ_API_KEY` in een `.env` bestand
* Verbinding met het DWH via `../DWH/connection_string.json` om de data te gebruiken voor bewerking
