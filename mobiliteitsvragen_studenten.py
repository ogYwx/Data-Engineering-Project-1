import pandas as pd

# 1. Lees het Excel-bestand in
df = pd.read_excel('C:\\School\\DEP\\data-engineering-project-i-2025-2026-dep-g20\\data\\Registratie_vervoermiddel_studenten_DEPI(1-38).xlsx')

# 2. Definieer de exacte kolommen uit de opdracht
verwachte_kolommen = [
    'ID', 'Start time', 'Completion time', 'Email', 'Name', 
    'Last modified time', 'Datum (format: YYYYMMDD)', 
    'Vervoermiddel', 'Aantal km'
]

# 3. Filter de data op deze specifieke kolommen
df_gefilterd = df[verwachte_kolommen]

# 4. Sla alle enkele reizen op in een CSV-bestand
df_gefilterd.to_csv('data/vervoermiddel_studenten.csv', index=False, encoding='utf-8')

print("Alle vervoermiddelgegevens succesvol geëxporteerd naar CSV!")