from pathlib import Path
from langchain_groq import ChatGroq
from mail_puller import collect_json

folder = Path("langchain")
folder.mkdir(exist_ok=True)

output_file = folder / "output.csv"

model = ChatGroq(
    model="llama-3.1-8b-instant",
    temperature=0.0,
    max_retries=2,
    api_key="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" # env var werkt niet
)

for mail in collect_json():
    question = "Heeft deze mail betrekking tot een aanvraag voor een fietsvergoedering? Antwoord met 'Y' of 'N'"
    response = model.invoke(f"{question}/n{mail}")

    if response.content == 'Y':
        question = "Is de inhoud van deze mail echterlijk correct (b.v.b. een onmogelijke datum (let op: periode mag wel in MM/YYYY zitten))? antwoord met 'Y' of 'N'"
        response = model.invoke(f"{question}/n{mail[0]["snippet"]}")

        if response.content == 'Y':
            question = "Structureer deze inhoud naar een CSV (geef alleen de CSV als antwoord):"
            response = model.invoke(f"{question}/n{mail[0]["snippet"]}")
            with open(output_file, 'w') as f:
                f.write(f"{response.content.replace('"', '')}")
        else:
            print(response.content)