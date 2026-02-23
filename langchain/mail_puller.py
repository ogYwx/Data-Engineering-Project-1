from pathlib import Path
import glob
import json

folder = Path("gmail API/mails (JSON)")

def collect_json() -> list:
    json_files = []

#    for path in folder.rglob('*.json'):
#        with open(folder / path.name, 'r') as file:
#            data = json.load(file)
#        json_files.append(data)

    with open(folder / "emails.json") as file:
        data = json.load(file)
    
    for mail in data:
        json_files.append(mail)

    return json_files