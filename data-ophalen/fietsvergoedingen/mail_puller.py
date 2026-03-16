from pathlib import Path
import glob
import json

folder = Path("data-fietsvergoedingen/mails_JSON")

def collect_json() -> list:
    json_files = []

    for path in folder.rglob('*.json'):
        with open(folder / path.name, 'r') as file:
            data = json.load(file)
        json_files.append(data)

    return json_files
