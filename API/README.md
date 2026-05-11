# REST API — DEP-G20

REST API voor fietsdata, telpalen data, weerdata en BlueBike data.

De volledige OpenAPI 3.0 specificatie staat in [`openapi.yml`](./openapi.yml).

## Toegang via SSH tunnel

De API draait op de VM en is **niet rechtstreeks bereikbaar** van buiten. Maak eerst een SSH tunnel aan:

```bash
# Op het schoolnetwerk
ssh -L 5000:localhost:5000 vicuser@10.11.2.73 -N

# Van buiten het schoolnetwerk
ssh -p 41285 -L 5000:localhost:5000 vicuser@vichogent.be -N
```

De API is daarna bereikbaar op `http://localhost:5000`.

---

## Endpoints

### Algemeen

| Method | Endpoint | Beschrijving |
|:---|:---|:---|
| GET | `/health` | Controleer of de API actief is |
| GET | `/api/stats` | gegevens per endpoint |

### Telpalen

| Method | Endpoint | Beschrijving |
|:---|:---|:---|
| GET | `/api/countingpoints` | Lijst van telpalen |
| GET | `/api/countingpoints/{name}/total?period=day` | Totaal fietsers vandaag |
| GET | `/api/countingpoints/{name}/total?period=week` | Totaal fietsers deze week |
| GET | `/api/countingpoints/{name}/total?period=month` | Totaal fietsers deze maand |
| GET | `/api/countingpoints/{name}/total?period=year` | Totaal fietsers dit jaar |
| GET | `/api/countingpoints/{name}/total/{date}` | Totaal fietsers op een specifieke datum |


### Weerstations

| Method | Endpoint | Beschrijving |
|:---|:---|:---|
| GET | `/api/weatherstations/{name}/wind/{date}` | Windsnelheid en windstoten op een datum |


### BlueBikes

| Method | Endpoint | Beschrijving |
|:---|:---|:---|
| GET | `/api/bluebikes/stats` | Min/max beschikbare fietsen per station (laatste 7 dagen) |

### Beheer

| Method | Endpoint | Beschrijving |
|:---|:---|:---|
| POST | `/api/dwh/update` | Forceer een DWH update door nieuwe data in de dwh te laden |

---

## Voorbeelden om te testen

```bash
# Health check
curl http://localhost:5000/health

# API statistieken
curl http://localhost:5000/api/stats

# BlueBike statistieken
curl http://localhost:5000/api/bluebikes/stats

# Alle telpalen ophalen
curl http://localhost:5000/api/countingpoints

# Telpaal: totaal vandaag
curl "http://localhost:5000/api/countingpoints/Oostende%20-%20Gistelsesteenweg%20(Oost)/total?period=day"

# Telpaal: totaal deze week
curl "http://localhost:5000/api/countingpoints/Oostende%20-%20Gistelsesteenweg%20(Oost)/total?period=week"

# Telpaal: totaal deze maand
curl "http://localhost:5000/api/countingpoints/Oostende%20-%20Gistelsesteenweg%20(Oost)/total?period=month"

# Telpaal: totaal dit jaar
curl "http://localhost:5000/api/countingpoints/Oostende%20-%20Gistelsesteenweg%20(Oost)/total?period=year"

# Telpaal: totaal op datum
curl "http://localhost:5000/api/countingpoints/Oostende%20-%20Gistelsesteenweg%20(Oost)/total/2024-08-04"

# Winddata
curl "http://localhost:5000/api/weatherstations/zeebrugge/wind/2024-08-04"

# DWH update forceren
curl -X POST http://localhost:5000/api/dwh/update
```

---

## Notities

* Alle datums gebruiken het formaat `YYYY-MM-DD`
* Toekomstige datums worden geweigerd met een `400` foutmelding
* De API slaat gebruiksstatistieken op per endpoint, raadpleegbaar via `/api/stats`

