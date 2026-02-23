from pathlib import Path
from langchain_groq import ChatGroq
from mail_puller import collect_json
import os

folder = Path("langchain")
folder.mkdir(exist_ok=True)

model = ChatGroq(
    model="llama-3.1-8b-instant",
    temperature=0.0,
    max_retries=2,
    api_key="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" # env var werkt niet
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

    #        if response.content == 'Y':
    #            question = "Bevat deze inhoud echter correcte data (bijvoorbeeld: is de datum mogelijk)? Je mag de datum bij 'Periode' negeren. Antwoord met 'Y' of 'N'. Als het 'N' is, geef ook waarom."
    #            response = model.invoke(f"{question}\n{mail["body"]}")
    #
    #            if response.content == 'Y':
    #                question = "Structureer deze inhoud naar een CSV (geef alleen de CSV als antwoord) met als headers:"
    #                headers = "PersoneelsID, Vertrekplaats, Afstand, Periode, Datum, Rit type, Totaal enkele, Totaal heen-en-terug, Bedrag, Gekozen entiteit"
    #                response = model.invoke(f"{question}\n{headers}\n\nInhoud:\n{mail["body"]}")
    #                with open(output_file, 'w') as f:
    #                    f.write(f"{response.content.replace('"', '')}")
    #            else:
    #                print('Mail bevat foutieve data.')
    #                print(f"GROQ response: {response.content}")
    #        else:
    #            print('Mail heeft geen betrokking tot een aanvraag voor een fietsvergoeding.')
    #            print(f"GROQ response: {response.content}")
    #        print('-')

            if response.content == 'Y':
                question = "Structureer deze inhoud naar een CSV (geef alleen de CSV als antwoord als de inhoud data bevat dat in de CSV kan, zoniet antwoord 'N').\n" \
                            "Gebruik de headers: PersoneelsID, Vertrekplaats, Afstand, Periode, Datum, Rit type, Totaal enkele, Totaal heen-en-terug, Bedrag, Gekozen entiteit.\n" \
                            "Als het 'Rit type' 'heen-en-terug' is, dan moet de 'Afstand' verdubbelt worden."
                response = model.invoke(f"{question}\nInhoud:\n{mail["body"]}")
                if response.content != 'N':
                    os.makedirs(folder / 'output', exist_ok=True) # Checkt of output folder bestaat. Zoniet, maak het aan
                    with open(output_file, 'w') as f:
                        f.write(f"{response.content.replace('"', '')}")
                    print(f"{output_file} succesvol aangemaakt.")
                else:
                    print('Mail bevat niet genoeg info voor een CSV.')
                    print(f"GROQ response: {response.content}")
            else:
                print('Mail heeft geen betrokking tot een aanvraag voor een fietsvergoeding.')
                print(f"GROQ response: {response.content}")
            print('-')

if __name__ == '__main__':
    mail_naar_gestructureerde_csv()