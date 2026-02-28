import requests
import os
import csv
import time

# Basis WFS endpoint
base_url = "https://opendata.meteo.be/service/wfs"

# Map aanmaken
data_folder = "data"
os.makedirs(data_folder, exist_ok=True)

# Bestanden
output_files = {
    "aws_1day": os.path.join(data_folder, "aws_1day.csv"),
    "aws_station": os.path.join(data_folder, "aws_station.csv")
} 

def download_wfs_csv(layer_name, filename):
    """Download CSV via WFS"""
    params = {
        "service": "WFS",
        "request": "GetFeature",
        "typeName": layer_name,
        "outputFormat": "csv"
    }

    print(f"Downloading {layer_name} …")
    resp = requests.get(base_url, params=params)

    if resp.status_code == 200:
        with open(filename, "wb") as f:
            f.write(resp.content)

        print(f"Saved: {filename}")

        if layer_name == "aws_station":
            transform_aws_station(filename)
    else:
        print(f"Error {resp.status_code} bij download van {layer_name}")


def transform_aws_station(filename):
    print("Transforming aws_station …")

    with open(filename, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    new_fieldnames = [
        "WeatherStationKey",
        "WeatherStationID",
        "Name",
        "point",
        "Latitude",
        "Longitude",
        "altitude",
        "postcode",
        "gemeente",
        "provincie"
    ]

    transformed_rows = []

    for row in rows:
        geom = row.get("the_geom", "").strip()

        lon = ""
        lat = ""

        # Format: POINT (5.027 51.221)
        if geom.startswith("POINT"):
            cleaned = geom.replace("POINT", "").replace("(", "").replace(")", "").strip()
            parts = cleaned.split()

            if len(parts) == 2:
                lat = parts[0]
                lon = parts[1]
            else:
                print("⚠ Parsing probleem bij:", geom)

        print("DEBUG ->", geom, "| lat:", lat, "| lon:", lon)

        postcode = ""
        gemeente = ""
        provincie = ""

        if lat and lon:
            postcode, gemeente, provincie = get_address(lat, lon)
            time.sleep(1)  # kleine pauze tegen rate limit

        transformed_rows.append({
            "WeatherStationKey": row.get("FID", ""),
            "WeatherStationID": row.get("code", ""),
            "Name": row.get("name", ""),
            "point": geom,
            "Latitude": lat,
            "Longitude": lon,
            "altitude": row.get("altitude", ""),
            "postcode": postcode if postcode else "",
            "gemeente": gemeente if gemeente else "",
            "provincie": provincie if provincie else ""
        })

    with open(filename, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=new_fieldnames)
        writer.writeheader()
        writer.writerows(transformed_rows)

    print("aws_station succesvol getransformeerd!")


def get_address(lat, lon):
    url = "https://nominatim.openstreetmap.org/reverse"

    params = {
        "lat": lat,
        "lon": lon,
        "format": "jsonv2",
        "addressdetails": 1
    }

    headers = {
        "User-Agent": "hogent-data-engineering-project-2025 (student project)"
    }

    try:
        response = requests.get(url, params=params, headers=headers, timeout=10)

        print("STATUS:", response.status_code)

        if response.status_code == 200:
            data = response.json()
            address = data.get("address", {})

            postcode = address.get("postcode", "")

            gemeente = (
                address.get("city")
                or address.get("town")
                or address.get("village")
                or address.get("municipality")
                or ""
            )

            provincie = address.get("state", "")

            return postcode, gemeente, provincie

        elif response.status_code == 429:
            print("Rate limit geraakt. Wachten...")
            time.sleep(2)

    except Exception as e:
        print("Reverse geocode error:", e)

    return "", "", ""


# Download beide datasets
for layer, file in output_files.items():
    download_wfs_csv(layer, file)
