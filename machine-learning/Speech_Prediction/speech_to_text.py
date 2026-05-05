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
    
    query_telpaal = """
        SELECT DISTINCT(counting_point_name)
        FROM DimCountingPoint
    """
    fietsers = pd.read_sql_query(query_telpaal, engine)["counting_point_name"].tolist()

    return {
        "weer":       weer,
        "fietsers":   fietsers,
        "blue_bikes": [], # nog te doen
    }


def tekst_naar_intent(tekst, locaties):
    client = get_groq_client()
    
    system_prompt = f"""Je bent een intent-extractor voor een Nederlandse voorspellings-app.
Geef ALTIJD enkel een geldig JSON object terug met deze structuur:
als het vraag niet relevant is geef als values overal null
{{
  
  "intent":  "weer" | "fietsers" | "blue_bikes" | null,
  "locatie": exacte naam uit de lijst | null,
  "dagen":   geheel getal tussen 1 en 7
}}

GELDIGE LOCATIES:
- weer: {", ".join(locaties["weer"])}
- fietsers: {", ".join(locaties["fietsers"]) or "geen"}
- blue_bikes: {", ".join(locaties["blue_bikes"]) or "geen"}

REGELS:
- "morgen" / "volgende dag" → dagen = 1
- "overmorgen" → dagen = 2
- "komende week" / "7 dagen" → dagen = 7
- Geen tijdsaanduiding → dagen = 1
- Match locaties tegen de lijst, ook bij spelfouten of spraakherkenningsfouten.
- Verzin NOOIT een locatie die niet in de lijst staat. Bij twijfel: null.
- GA NOOIT BOVEN DE 7 DAGEN OOKAL WORD ER MEER GEVRAAGD
- Bij irrelevante vragen: alle velden null.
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
