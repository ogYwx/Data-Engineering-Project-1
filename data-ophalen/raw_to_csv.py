import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import re
import json
import csv
import requests
from log import log_start, log_success, log_error

def extract_nextjs_data(url, output_path):
    response = requests.get(url)
    content = response.text
    pattern = re.compile(r'self\.__next_f\.push\(\s*(\[.*?\])\s*\)')
    matches = pattern.findall(content)
    full_json_tree = []
    print(f"Scanning {len(matches)} data chunks...")
    for match in matches:
        try:
            chunk = json.loads(match)
            if len(chunk) >= 2 and isinstance(chunk[1], str):
                raw_str = chunk[1]
                if ':' in raw_str:
                    json_candidate = raw_str.split(':', 1)[1]
                    try:
                        parsed_fragment = json.loads(json_candidate)
                        full_json_tree.append(parsed_fragment)
                    except json.JSONDecodeError:
                        continue
        except json.JSONDecodeError:
            continue

    extracted_sites = []

    def find_key(data, target_key):
        if isinstance(data, dict):
            for key, value in data.items():
                if key == target_key and isinstance(value, list):
                    extracted_sites.extend(value)
                else:
                    find_key(value, target_key)
        elif isinstance(data, list):
            for item in data:
                find_key(item, target_key)

    find_key(full_json_tree, "sites")

    if not extracted_sites:
        raise ValueError("Could not find any 'sites' data in the file.")

    output_dir = os.path.dirname(output_path)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    headers = ["id", "customId", "name", "latitude", "longitude", "firstData", "granularity", "directional", "domain_id", "domain_name", "description"]

    with open(output_path, 'w', newline='', encoding='utf-8') as csvfile:
        writer = csv.writer(csvfile, delimiter=';')
        writer.writerow(headers)
        for site in extracted_sites:
            loc = site.get('location', {})
            dom = site.get('domain', {})
            raw_desc = site.get('description') or ''
            clean_desc = re.sub(r'<[^>]+>', '', str(raw_desc))
            row = [site.get('id', ''), site.get('customId', ''), site.get('name', ''), loc.get('lat', ''), loc.get('lon', ''), site.get('firstData', ''), site.get('granularity', ''), site.get('directional', ''), dom.get('id', ''), dom.get('name', ''), clean_desc]
            writer.writerow(row)

    print(f"Done! Data saved to: {output_path}")

try:
    log_start("raw_to_csv.py")
    extract_nextjs_data('https://fietsflow.eco-counter.com/', 'data/lijst_telpalen.csv')
    log_success("raw_to_csv.py", "lijst_telpalen.csv opgeslagen")

except Exception as e:
    log_error("raw_to_csv.py", e)
    print(f"Fout: {e}")
    raise

