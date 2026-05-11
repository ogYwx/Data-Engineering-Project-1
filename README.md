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


### Backups

Er wordt elke nacht om 02u een back up genomen van de DWH. Deze worden bewaard als .bak bestanden. Dit wordt 7 dagen bewaard en daarna wordt het oudste .bak bestand verwijderd. Dit zorgt ervoor dat we constant een werkende versie hebben tot op 1 week.


## Info

Voor alle info rond het project: zie Chamilo.
