from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
import pandas as pd
import os
import time

# 🔹 Setup data map
data_folder = "data"
os.makedirs(data_folder, exist_ok=True)
csv_path = os.path.join(data_folder, "bluebike_locations.csv")

# 🔹 Chrome opties
options = webdriver.ChromeOptions()
options.add_argument("--headless=new")  # headless mode
prefs = {"profile.managed_default_content_settings.images": 2}  # geen afbeeldingen
options.add_experimental_option("prefs", prefs)
options.add_argument("--start-maximized")  # optioneel

# 🔹 Selenium driver
driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)

# 🔹 Open overzichtspagina
base_url = "https://blue-bike.be"
url = "https://blue-bike.be/find-a-location/"
driver.get(url)

wait = WebDriverWait(driver, 10)

# 🔹 Wacht tot de locatie-links zichtbaar zijn
wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "a.map-panel__item")))

# 🔹 Alle locatie-links ophalen
location_elements = driver.find_elements(By.CSS_SELECTOR, "a.map-panel__item")

links = []
for elem in location_elements:
    link = elem.get_attribute("href")
    if link not in links:  # dubbele links vermijden
        links.append(link)

print("Aantal locaties gevonden:", len(links))

locations = []

# 🔹 Bezoek elke detailpagina
for i, link in enumerate(links, 1):
    driver.get(link)
    print(f"Processing {i}/{len(links)}: {link}")

    # Naam
    try:
        wait.until(EC.presence_of_element_located((By.TAG_NAME, "h1")))
        name = driver.find_element(By.TAG_NAME, "h1").text
    except:
        name = ""

    # Adres
    try:
        spans = driver.find_elements(By.CSS_SELECTOR, "span.text.text_default-14-light")
        address = ""
        for s in spans:
            if "," in s.text:
                address = s.text
                break
    except:
        address = ""

    # Aantal beschikbare fietsen (robust)
    try:
        elements = driver.find_elements(
            By.CSS_SELECTOR, "div.map-modal__description.text.text_default-16-regular"
        )
        available_bikes = ""
        for e in elements:
            if "beschikbaar" in e.text.lower():
                available_bikes = e.text.strip().split()[0]
                break
    except:
        available_bikes = ""

    print(name, "|", address, "|", available_bikes)
    locations.append([name, address, available_bikes])

# 🔹 Opslaan naar CSV
df = pd.DataFrame(locations, columns=["Naam", "Adres", "beschikbare fietsen"])
df.to_csv(csv_path, index=False, encoding="utf-8")

print(f"CSV succesvol aangemaakt in map: {csv_path}")

# 🔹 Driver afsluiten
driver.quit()
