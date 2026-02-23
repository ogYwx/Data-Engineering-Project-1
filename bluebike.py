from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
import pandas as pd
import os
import time
import re

# 🔹 Setup data map
data_folder = "data"
os.makedirs(data_folder, exist_ok=True)
csv_path = os.path.join(data_folder, "bluebike_locations.csv")

# 🔹 Chrome opties
options = webdriver.ChromeOptions()
options.add_argument("--headless=new")
prefs = {"profile.managed_default_content_settings.images": 2}
options.add_experimental_option("prefs", prefs)
options.add_argument("--start-maximized")
options.add_argument("--no-sandbox")
options.add_argument("--disable-dev-shm-usage")

# 🔹 Selenium driver
driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)

# 🔹 Open overzichtspagina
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
    if link and link not in links and "blue-bike.be" in link:
        links.append(link)

print("Aantal locaties gevonden:", len(links))

locations = []

# 🔹 Bezoek elke detailpagina
for i, link in enumerate(links, 1):
    print(f"\n--- Locatie {i}/{len(links)} ---")
    driver.get(link)
    
    # Wacht tot de pagina geladen is
    time.sleep(2)
    
    # 🔹 Naam vinden
    name = ""
    try:
        name_element = wait.until(EC.presence_of_element_located(
            (By.CSS_SELECTOR, "div.map-modal__title")
        ))
        name = name_element.text.strip()
        print(f"Gevonden naam: {name}")
    except Exception as e:
        print(f"Naam niet gevonden: {e}")
    
    # 🔹 Adres vinden
    address = ""
    try:
        spans = driver.find_elements(By.CSS_SELECTOR, "span.text")
        for span in spans:
            text = span.text.strip()
            if text and len(text) > 10 and any(char.isdigit() for char in text):
                if re.search(r'\d{4}', text) or re.search(r'straat|laan|weg|plein|markt', text.lower()):
                    address = text
                    print(f"Gevonden adres: {address}")
                    break
    except Exception as e:
        print(f"Adres niet gevonden: {e}")
    
    # 🔹 Aantal beschikbare fietsen - SPECIFIEKE KLASSE
    available_bikes = ""
    try:
        # Zoek naar div elements met de specifieke klasse
        description_divs = driver.find_elements(By.CSS_SELECTOR, "div.map-modal__description.text.text_default-16-regular")
        
        for div in description_divs:
            text = div.text.strip()
            print(f"Gevonden description div: {text}")
            
            # Check of "beschikbaar" in de tekst staat
            if "beschikbaar" in text.lower():
                print(f"Tekst met 'beschikbaar' gevonden: {text}")
                
                # Haal het getal eruit
                numbers = re.findall(r'\d+', text)
                if numbers:
                    available_bikes = numbers[0]
                    print(f"Aantal fietsen: {available_bikes}")
                else:
                    # Als er geen getal is, sla dan de hele tekst op
                    available_bikes = text
                break
    except Exception as e:
        print(f"Fout bij ophalen beschikbare fietsen: {e}")
    
    print(f"✅ Resultaat - Naam: {name}")
    print(f"✅ Resultaat - Adres: {address}")
    print(f"✅ Resultaat - Beschikbaar: {available_bikes}")
    
    locations.append([name, address, available_bikes])
    
    # Korte pauze tussen verzoeken
    time.sleep(1)

# 🔹 Opslaan naar CSV
df = pd.DataFrame(locations, columns=["Naam", "Adres", "beschikbare fietsen"])
df.to_csv(csv_path, index=False, encoding="utf-8-sig")
print(f"\n✅ CSV succesvol aangemaakt in map: {csv_path}")
print(f"Totaal {len(locations)} locaties opgeslagen")

# Toon samenvatting
print("\n📊 Samenvatting van de eerste 5 locaties:")
print(df.head())

# 🔹 Driver afsluiten
driver.quit()