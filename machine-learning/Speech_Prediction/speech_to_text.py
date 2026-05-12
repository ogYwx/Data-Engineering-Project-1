from sqlalchemy import create_engine
import json
import speech_recognition as sr
from dotenv import load_dotenv, find_dotenv
from groq import Groq
import pandas as pd
import re
import os

load_dotenv(find_dotenv())


def get_engine():
    with open('DWH/connection_string.json', 'r') as file:
        data = json.load(file)
    return create_engine(data["connection_string"])  


def speech_to_text(audio_file_path:str=None) -> str:
    r = sr.Recognizer()

    if audio_file_path is None:
        with sr.Microphone() as source:
            print("Spreek nu:")
            audio = r.listen(source)
    else:
        with sr.AudioFile(audio_file_path) as source:
            audio = r.record(source)

    try:
        tekst = r.recognize_google(audio, language="nl-NL")
        print(f"Verstaan: {tekst}")
        return tekst
    except sr.UnknownValueError:
        print("Kon spraak niet verstaan, probeer opnieuw")
        return ""
    except sr.RequestError as e:
        print(f"Fout bij spraakherkenning probeer opnieuw {e}")
        return ""


def get_groq_client():
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("Geen api key gevonden")
    return Groq(api_key=api_key)
    
def get_geldige_locaties(engine):
    query = """--sql
    select Name
    from DimWeatherStation
    """

    weer = pd.read_sql_query(query, engine)["Name"].tolist()
    
    query_telpaal = """--sql
        SELECT DISTINCT(counting_point_name)
        FROM DimCountingPoint
    """
    fietsers = pd.read_sql_query(query_telpaal, engine)["counting_point_name"].tolist()

    query_bluebikes = """--sql
        SELECT DISTINCT(name)
        FROM DimBlueBikeLocation
    """
    blue_bikes = pd.read_sql_query(query_bluebikes, engine)["name"].tolist()

    # beperk blue-bikes locaties om token limiet te voorkomen (max 100)
    import random
    random.seed(42)
    MAX_BLUE_BIKES = 100
    
    if len(blue_bikes) > MAX_BLUE_BIKES:
        blue_bikes = random.sample(blue_bikes, MAX_BLUE_BIKES)
        print(f"Blue-bikes locaties beperkt van {len(blue_bikes)} naar {MAX_BLUE_BIKES}")

    return {
        "weer":       weer,
        "fietsers":   fietsers,
        "blue_bikes": blue_bikes,
    }


def tekst_naar_intent(tekst, locaties):
    client = get_groq_client()
    
    system_prompt = f"""
Je bent een intent-extractor.

Geef ALTIJD een JSON object:

{{
  "intent": "weer" | "fietsers" | "blue_bikes" | null,
  "locatie": string | null,
  "dagen": integer | null
}}

STAPPEN (VERPLICHT):
1. Bepaal eerst de intent.
2. Gebruik DAARNA ENKEL de locaties die bij die intent horen.
3. Kies de BESTE match uit die lijst.
4. Als geen match mogelijk is: locatie = null.

LOCATIES PER INTENT:

weer:
{", ".join(locaties["weer"])}

fietsers:
{", ".join(locaties["fietsers"])}

blue_bikes:
{", ".join(locaties["blue_bikes"]) or "geen"}

HARD REGELS:
- Gebruik NOOIT locaties uit een andere intent dan de gekozen intent.
- Als het UKKEL gebruik dan als Locatie UCCLE
- Als intent = fietsers → locatie MOET uit de fietsers lijst komen.
- Als intent = weer → locatie MOET uit de weer lijst komen.
- Als de locatie niet in de juiste lijst zit → return locatie = null.
- Hoofdletters of mooiere matches uit andere lijsten zijn VERBODEN.
- Bij twijfel: null.

TIJD:
- morgen → 1
- overmorgen → 2
- week → 7
- geen → 1
- max = 7
"""

    response = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": tekst}
        ],
        response_format={"type": "json_object"},
        temperature=0
    )
    
    content = response.choices[0].message.content
    return json.loads(content)



if __name__ == "__main__":
    engine   = get_engine()
    locaties = get_geldige_locaties(engine)
    
    tekst = speech_to_text()
    
    if not tekst:
        print("Geen tekst verstaan, programma stopt.")
        exit()
    
    intent = tekst_naar_intent(tekst, locaties)
    
    print(f"\n Doel: {intent}")
