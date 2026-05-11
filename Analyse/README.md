# G20 - Analyse project

Dit bevat data-analyses uitgevoerd door drie studenten (Oguzcan Celikoz, Joeri Vermeulen en Arthur Billiau) met gegevens uit een Data Warehouse (DWH)
## Structuur

Elke student heeft drie analyses uitgewerkt in een Jupyter Notebook en geëxporteerd als PDF. 

## Analyses

### Oguzcan Celikoz
- **Reeks 1 – Analyse 1:** Welk is de sportiefste faculteit van HOGENT?, Bereken hoeveel kilometers gemiddeld door de werknemers werden gefietst per faculteit. Maak
een plot.
- **Reeks 2 – Analyse 3:** Verdeling van gemiddelde wekelijkse Blue-bike uitleningen per station (histogram).
- **Reeks 3 – Analyse 2:** Vergelijking van de gemiddelde geschatte CO₂-uitstoot per persoon tussen personeel en studenten (staafdiagram).

### Joeri Vermeulen
- **Reeks 1 – Analyse 3:** Fietsuitleningen per uur en per dag voor een specifiek Blue-bike station, opgesplitst in weekdagen vs. weekend.
- **Reeks 2 – Analyse 2:** Correlatie tussen weersomstandigheden (temperatuur, neerslag, wind, zon) en het aantal uitgeleende Blue-bikes (correlatiematrix + scatterplots).
- **Reeks 3 – Analyse 1:** Aantal regendagen per provincie, visualiseerd als gestapeld staafdiagram.

### Arthur Billiau
- **Reeks 1 – Analyse 2:** Gemiddeld aantal fietsers per weekdag over alle telpalen, en vergelijking weekend vs. weekdag per telpunt.
- **Reeks 2 – Analyse 1:** Gemiddeld aantal fietsers per seizoen en per dag doorheen het jaar (lijn- en seizoensgrafiek).
- **Reeks 3 – Analyse 3:** Evolutie van het totale aantal fietsers per jaar (2020–2026), inclusief procentuele jaarlijkse verandering.

## Technische vereisten

- Python 3.x
- Bibliotheken: `pandas`, `matplotlib`, `sqlalchemy`, `numpy`
- Verbinding met de DWH via `../DWH/connection_string.json` 
