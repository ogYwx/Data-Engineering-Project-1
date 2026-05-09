from pathlib import Path
from langchain_groq import ChatGroq
from mail_puller import collect_json
from datetime import date
import os
import time
from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).resolve().parent.parent.parent / ".env")

folder = Path("data-fietsvergoedingen")
folder.mkdir(exist_ok=True)

model = ChatGroq(
    model="llama-3.1-8b-instant",
    temperature=0.0,
    max_retries=2
)

def invoke_with_retry(model, prompt, max_retries=5):
    for attempt in range(max_retries):
        try:
            time.sleep(1)
            return model.invoke(prompt)
        except Exception as e:
            if '429' in str(e) or 'rate_limit' in str(e).lower():
                wait = (attempt + 1) * 5
                print(f"  Rate limit bereikt. Wacht {wait} seconden... (poging {attempt + 1}/{max_retries})")
                time.sleep(wait)
            else:
                raise e
    raise Exception("Max retries bereikt voor Groq API")

def mail_naar_gestructureerde_csv():
    mails = collect_json()
    num_converted = 0

    if len(mails) == 0:
        print("Geen mails beschikbaar. Run het bestand data-ophalen/fietsvergoedingen/gmailAPI.py")

    else:
        for mail in mails:

            mail = mail[0]
            output_file = folder / f"output_CSV/{mail['date'].replace(' ', '_').replace(',', '').replace(':', '')}.csv"
            if os.path.exists(output_file):
                print('Mail is al geconverteerd naar CSV. Overgeslagen.')
            else:
                question = "Is deze mail een aanvraag voor een fietsvergoedering? Antwoord met 'Y' of 'N'"
                response = invoke_with_retry(model, f"{question}\n{mail}")

                if response.content[0] == 'Y':
                    print('Mail heeft betrekking tot een aanvraag voor een fietsvergoeding.')

                    question = "Structureer deze inhoud naar een CSV (geef alleen de CSV als antwoord als de inhoud data bevat dat in de CSV kan, zoniet antwoord 'N').\n" \
                                "Gebruik de headers: PersoneelsID, 'Entiteit', Vertrekplaats, Bedrag, Periode, Datum, Rit type, Afstand.\n" \
                                "'PersoneelsID', 'Entiteit', 'Vertrekplaats' en 'Bedrag' blijven hetzelfde.\n" \
                                "'Afstand' blijft ook hetzelfde met uitzondering van 'Rit type' 'heen en terug. Bij 'heen en terug' moet de afstand verdubelt worden.\n" \
                                "'Entiteit' is een string van hoofdletters van 3~5 letters (b.v.b. 'DIT')\n" \
                                "Gebruik een punt '.' voor kommagetallen.\n" \
                                f"Als 'Datum' geen geldige/mogelijke datum is, antwoord met 'N'. Het is vandaag {date.today()}, 'Datum' mag niet in de toekomst zijn.\n" \
                                "'Periode' wordt gerepresenteert in MM/YYYY. Als er een datum is die niet in die periode valt, antwoord met 'N'\n" \
                                "Als het totaal aantal dagen enkele rit en totaal aantal dagen heen-en-terug NIET overeenkomen met de meegegevende data, antwoord met 'N'\n" \
                                "Als je de inhoud niet direct kan structureren of gebruiken om een csv te genereren (of omdat er gewoon te weinig of geen data is), antwoord met 'N'"
                    response = invoke_with_retry(model, f"{question}\nInhoud:\n{mail['body']}")

                    if response.content[0] != 'N':

                        os.makedirs(folder / 'output_CSV', exist_ok=True)

                        with open(output_file, 'w') as f:
                            f.write(response.content.replace('"', ''))
                        print(f"{output_file} succesvol aangemaakt.")
                        num_converted += 1

                    else:
                        print('Mail bevat niet genoeg info voor een CSV.')
                        print(f"GROQ response: {response.content}")
                else:
                    print('Mail heeft geen betrekking tot een aanvraag voor een fietsvergoeding.')
                    print(f"GROQ response: {response.content}")

            print('---')
    print(f"{num_converted} mails geconverteerd naar CSV.")

if __name__ == '__main__':
    mail_naar_gestructureerde_csv()
