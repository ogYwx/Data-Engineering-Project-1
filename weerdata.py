import requests
import os

# Basis WFS endpoint
base_url = "https://opendata.meteo.be/service/wfs"

# Map aanmaken (indien nog niet bestaat)
data_folder = "data"
os.makedirs(data_folder, exist_ok=True)

# Bestandsnamen die we willen opslaan (in de map data)
output_files = {
    "aws_1day": os.path.join(data_folder, "aws_1day.csv"),
    "aws_station": os.path.join(data_folder, "aws_station.csv")
}

def download_wfs_csv(layer_name, filename):
    """
    Download een laag van de WFS als CSV en sla het lokaal op.
    layer_name: de naam van de dataset (bijv. "aws_1day")
    filename: volledig pad van het CSV-bestand
    """
    params = {
        "service": "WFS",
        "request": "GetFeature",
        "typeName": layer_name,
        "outputFormat": "csv"
    }
    
    print(f"Downloading {layer_name} …")
    response = requests.get(base_url, params=params)
    
    if response.status_code == 200:
        with open(filename, "wb") as f:
            f.write(response.content)
        print(f"Saved: {filename}")
    else:
        print(f"Error {response.status_code} bij download van {layer_name}")

# Download beide datasets
for layer, file in output_files.items():
    download_wfs_csv(layer, file)
