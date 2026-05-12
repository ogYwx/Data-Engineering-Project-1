# DWH – Data Warehouse opzetten, vullen en bijhouden

Deze map bevat de scripts en configuratie voor het aanmaken, initieel vullen
en incrementeel bijwerken van het Data Warehouse (DWH).

De map `Mysql` bevat een alternatieve versie van de DDL-scripts in MySQL-syntax.
In de meeste gevallen kan deze map genegeerd worden, aangezien het project
standaard werkt met SQL Server.

## Configuratie

### Verbinding met de databank

Voordat je verbinding kan maken met het DWH, moet je een SSH-tunnel opzetten:

```bash
# Op het schoolnetwerk
ssh -L 1433:localhost:1433 vicuser@10.11.2.73 -N

# Van buiten het schoolnetwerk
ssh -p 41285 -L 1433:localhost:1433 vicuser@vichogent.be -N
```

### `connection_string.json`
Bevat de connectiestring naar de SQL Server-databank (`DWH`). Dit bestand
wordt door alle scripts gebruikt om verbinding te maken met de databank.

> ⚠️ Voeg dit bestand **niet** toe aan versiebeheer (zet het in `.gitignore`).

## Scripts

### `empty_db.py`
Maakt een lege databank aan door het SQL DDL-script `Databank_Aanmaken.sql`
uit te voeren. Dient éénmalig uitgevoerd te worden vóór de initiële vulling.

### `fill_db.py`
Vult de databank **initieel** met data. De volgorde is belangrijk:
1. **Onafhankelijke dimensietabellen** eerst: `DimDate`, `DimTime`, `DimLocation`, `DimTransportMode`
2. **Afhankelijke dimensietabellen**: `DimWeatherStation`, `DimDepartment`, `DimBlueBikeLocation`, `DimEmployee`, `DimCountingPoint`, `DimTrainstation`
3. **Feitentabellen**: `FactMeteo`, `FactDepartmentHeadcount`, `FactBlueBikeCounts`, `FactBikeKilometersEmployees`, `FactCountings`, `FactMobilityEmployees`, `FactStudentMobility`

### `update_db.py`
Vult de databank **incrementeel** aan met nieuwe data (zonder alles te herladen).
Volgt dezelfde volgorde als `fill_db.py`. Bedoeld om periodiek uitgevoerd te worden.


### Docker

Er word gebruik gemaakt van volume's bij docker zodat ons data persistent blijft zelfs als het vm uit zou schakelen


Bekijken van bestaande volumes
`docker volume ls`

Inspecteren van volume
`docker volume inspect <volume_naam>`

Controleren of je docker container het volume gebruikt
`docker inspect <container_naam>`


## Typische workflow

> ⚠️ Voer deze scripts uit vanuit de projectroot:
> `~/School/data-engineering-project-i-2025-2026-dep-g20`

```
1. empty_db.py   → eenmalig: lege databank aanmaken
2. fill_db.py    → eenmalig: initiële vulling
3. update_db.py  → periodiek: nieuwe data toevoegen
```

