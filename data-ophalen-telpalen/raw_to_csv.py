import re # For searching patterns inside the raw data
import json #
import csv # For writing data into csv files
import requests

# This script extracts data from a raw Next.js file and converts it into a structured CSV format.
def extract_nextjs_data(url, output_path):
    response = requests.get(url)
    content = response.text
    # Loads JS into string content


    # Regex to find all occurrences of self.__next_f.push([...]) and extract the JSON-like array
    pattern = re.compile(r'self\.__next_f\.push\(\s*(\[.*?\])\s*\)')
    matches = pattern.findall(content)


    full_json_tree = []
    
    print(f"Scanning {len(matches)} data chunks...")

    # Take every match and try to parse it as JSON, then look for the "sites" key in the resulting structure
    for match in matches:
        try:
            chunk = json.loads(match) # Parses the JSON string into a Python list
            if len(chunk) >= 2 and isinstance(chunk[1], str): # Checks first if there are atleast 2 elements AND Checks if the second element of the list is a string (which should contain the JSON data)
                raw_str = chunk[1]
                if ':' in raw_str: 
                    json_candidate = raw_str.split(':', 1)[1]
                    try:
                        parsed_fragment = json.loads(json_candidate)
                        full_json_tree.append(parsed_fragment) # Appends the parsed proper JSON fragment to the full_json_tree list
                    except json.JSONDecodeError: # If the JSON parsing fails, we skip this chunk and move on to the next one
                        continue
        except json.JSONDecodeError:
            continue


    # Search full_json_tree for the "sites" key and extract its value
    extracted_sites = []

    def find_key(data, target_key): #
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
        print("Error: Could not find any 'sites' data in the file.")
        return

    # Write to CSV file 
    
    # Define the headers for the CSV file based on the expected structure of the site data
    headers = [
        "id", "customId", "name", "latitude", "longitude", 
        "firstData", "granularity", "directional", 
        "domain_id", "domain_name", "description"
    ]

    # Open the output CSV file for writing and create a CSV writer object.
    # Write the headers first, then iterate through the extracted site data and write each site's information as a row in the CSV file. 
    with open(output_path, 'w', newline='', encoding='utf-8') as csvfile:
        writer = csv.writer(csvfile, delimiter=';') # writes the data into the csv file
        writer.writerow(headers) # writes the headers into the csv file

        for site in extracted_sites:
            
            loc = site.get('location', {})
            dom = site.get('domain', {})
            
            row = [
                site.get('id', ''),
                site.get('customId', ''),
                site.get('name', ''),
                loc.get('lat', ''),
                loc.get('lon', ''),
                site.get('firstData', ''),
                site.get('granularity', ''),
                site.get('directional', ''),
                dom.get('id', ''),
                dom.get('name', ''),
                site.get('description', '')
            ]
            writer.writerow(row)

    print(f"Done! Data saved to: {output_path}")

# Run the function
extract_nextjs_data('https://fietsflow.eco-counter.com/', 'data-ophalen-telpalen/lijst_telpalen.csv')