# Data Engineering Project I — Groep 20 (2025-2026)

## Groepsleden

| Naam            | GitHub username                                       |
| :-------------- | :---------------------------------------------------- |
| Oguzcan Celikoz | [OguzcanHogent](https://github.com/OguzcanHogent)     |
| Joeri Vermeulen | [Joeri-Vermeulen](https://github.com/Joeri-Vermeulen) |
| Arthur Billiau  | [Arthurgit4](https://github.com/Arthurgit4)           |

## Projectstructuur

```
├── DWH/                  → Data Warehouse: aanmaken, vullen en bijhouden
├── data-ophalen/         → Scripts voor het ophalen van ruwe data uit externe bronnen
├── analyses/             → Pandas-analyses per student
├── machine-learning/     → Machine learning analyses + interactief dashboard
├── powerbi/              → Power BI rapporten en analyses
```
Elke map bevat een eigen `README.md` met meer uitleg.


## Python Virtual Environment

We maken gebruik van een Python virtual environment (`venv`).  
Maak de virtual environment aan in de root directory van het project.

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Windows (Command Prompt)

```cmd
python -m venv .venv
.venv\Scripts\activate
```


Als de virtual environment actief is, zie je `(.venv)` helemaal vooraan in de terminal.

## Requirements installeren

Installeer alle vereiste packages terwijl de `.venv` actief is om conflicten met globale Python packages te voorkomen.

```bash
pip install -r requirements.txt # terwijl je in root folder zit /home/vicuser/School/data-engineering-project-i-2025-2026-dep-g20 
```

## Verbinding met de databank

Voordat je verbinding kan maken met het DWH, moet je een SSH-tunnel opzetten:

```bash
# Op het schoolnetwerk
ssh -L 1433:localhost:1433 vicuser@10.11.2.73 -N

# Van buiten het schoolnetwerk
ssh -p 41285 -L 1433:localhost:1433 vicuser@vichogent.be -N
```

## Verbinding met de API

De API draait op de VM en om te gebruiken maak je eerst een SSH tunnel aan:

```bash
# Op het schoolnetwerk
ssh -L 5000:localhost:5000 vicuser@10.11.2.73 -N

# Van buiten het schoolnetwerk
ssh -p 41285 -L 5000:localhost:5000 vicuser@vichogent.be -N
```

Vervolgens stel je de connectiestring in via `DWH/connection_string.json`.
Zie de `DWH/README.md` voor meer details.


### Backups en automatisatie


Het ophalen en verwerken van de data loopt automatisch op de VM. De output en foutmeldingen worden bijgehouden in de map logs.

    BlueBike data: Elke 5 minuten tijdens de ochtend  en avondspits op weekdagen (07:00-10:00 & 16:00-19:00).

    Weerdata: Dagelijks om 06:00.

    Telpalen (Fietsdata): Wekelijks op maandagochtend om 07:00.

    Fietsvergoedingen (via Gmail): Wekelijks op zondagavond om 17:00.

    Database (DWH) Update: Dagelijks om 20:00.

    DWH Back-ups: Elke nacht om 02:00. Back-ups (.bak) worden maximaal 7 dagen bewaard.

    API: Start automatisch weer op wanneer de VM herstart of crasht voor constante beschikbaarheid.


