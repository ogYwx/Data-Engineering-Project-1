# Data-ophalen scripts

Deze map bevat scripts voor het ophalen, verrijken en opslaan van ruwe data uit verschillende externe bronnen. De data wordt gebruikt als invoer voor het Data Warehouse (DWH).

## Scripts

### `fietsvergoedingen.py`
Orkestreert het ophalen van fietsvergoedingsdata door twee subscripts sequentieel uit te voeren: `gmailAPI.py` (ophalen via Gmail) en `langchain.py` (verwerking via LangChain).

### `nmbsdata.py`
Haalt alle NMBS-stations op via de iRail API en slaat ze op als CSV met velden zoals naam, coördinaten en land.

### `bluebike.py`
Haalt real-time locatiedata van alle Blue-bike stations op via de officiële Blue-bike API (beschikbaarheid, capaciteit, e-bikes, ...) en slaat deze op als CSV.

### `bluebikeBijNmbsStations.py`
Koppelt Blue-bike locaties aan NMBS-stations die zich binnen een straal van 500 meter bevinden. Gebruikt de Haversine-formule om afstanden te berekenen en slaat de koppelingen op als CSV.

### `weerdata.py`
Downloadt meteorologische data (dagelijkse metingen + weerstation-info) via de WFS-service van `opendata.meteo.be`. Verrijkt de stationsdata met postcode, gemeente en provincie via de Nominatim reverse geocoding API.

### `raw_to_csv.py`
Scrapt de Next.js-pagina van FietsFlow (eco-counter) en extraheert een lijst van alle fietstelpalen (id, naam, coördinaten, domein, ...) naar `data/lijst_telpalen.csv`.

### `telpalen.py`
Haalt voor elke telpaal uit `lijst_telpalen.csv` de historische dagelijkse teldata op via de FietsFlow API (vanaf 2017). Slaat per telpaal een CSV op met richting- en totaaltellingen per dag.

### `loc_telpalen.py`
Verrijkt de telpalen uit `lijst_telpalen.csv` met locatiegegevens (postcode, gemeente, provincie) via de Geopunt API en een lokaal Excel-bestand met Belgische postcodes. Slaat het resultaat op als `telpalen_loc.csv`.

### `mobiliteitsvragen_studenten.py`
Leest een Excel-bestand met mobiliteitsregistraties van studenten in, filtert de relevante kolommen en exporteert het resultaat naar een CSV.

### `mobiliteitsvragen_personeel.py`
Verwerkt een CSV-enquête over het woon-werkverkeer van personeel. Vertaalt numerieke codes naar leesbare labels via een metadata JSON-bestand en verrijkt elke rij met postcode, gemeente en provincie via de Nominatim API op basis van GPS-coördinaten.
