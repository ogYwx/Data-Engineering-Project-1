from pathlib import Path
from langchain_groq import ChatGroq
from mail_puller import collect_json
import os

folder = Path("langchain")
folder.mkdir(exist_ok=True)

model = ChatGroq(
    model="llama-3.1-8b-instant",
    temperature=0.0,
    max_retries=2
)

def mail_naar_gestructureerde_csv():
    mails = collect_json()

    if len(mails) == 0:
        print("Geen mails beschikbaar. Run het bestand gmail_API/gmailAPI.py")

    else:
        for mail in mails:

            mail = mail[0]
            question = "Is deze mail een aanvraag voor een fietsvergoedering? Antwoord met 'Y' of 'N'"
            response = model.invoke(f"{question}\n{mail}")
            output_file = folder / f"output/{mail["date"].replace(' ', '_').replace(',', '').replace(':', '')}.csv"

            if response.content[0] == 'Y': # Mail is een fietsvergoeding aanvraag.

                question = "Structureer deze inhoud naar een CSV (geef alleen de CSV als antwoord als de inhoud data bevat dat in de CSV kan, zoniet antwoord 'N').\n" \
                            "Gebruik de headers: PersoneelsID, Vertrekplaats, Afstand, Periode, Datum, Rit type, Bedrag.\n" \
                            "'PersoneelsID', 'Vertrekplaats' en 'Bedrag' blijven hetzelfde.\n" \
                            "Als het 'Rit type' 'heen-en-terug' is, dan moet de bijhoorende 'Afstand' verdubbelt worden.\n" \
                            "Gebruik een punt '.' voor kommagetallen.\n" \
                            "Als 'Datum' geen geldige/mogelijke datum is, antwoord met 'N'."
                response = model.invoke(f"{question}\nInhoud:\n{mail["body"]}")

                if response.content[0] != 'N': # Mail bevat geldige informatie dat naar een CSV geconverteerd kan worden.

                    os.makedirs(folder / 'output', exist_ok=True) # Checkt of output folder bestaat. Zoniet, maak het aan
                    with open(output_file, 'w') as f:
                        f.write(f"{response.content.replace('"', '')}")
                    print(f"{output_file} succesvol aangemaakt.")

                else:
                    print('Mail bevat niet genoeg info voor een CSV.')
                    print(f"GROQ response: {response.content}")
            else:
                print('Mail heeft geen betrekking tot een aanvraag voor een fietsvergoeding.')
                print(f"GROQ response: {response.content}")

            print('________________________________________')

if __name__ == '__main__':
    mail_naar_gestructureerde_csv()
