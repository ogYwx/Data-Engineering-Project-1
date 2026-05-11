import sys
import os
import json
from sqlalchemy import create_engine, text

def get_engine():
    """Maak verbinding met de database via connection_string.json"""

    script_dir = os.path.dirname(os.path.abspath(__file__))

    json_path = os.path.join(script_dir, '..', 'DWH', 'connection_string.json')
    json_path = os.path.normpath(json_path)
    
    print(f"Zoeken naar: {json_path}")
    
    if not os.path.exists(json_path):
        print(f"Bestand niet gevonden!")
        print(f"Huidige map: {os.getcwd()}")
        print(f"Bestanden in DWH map:")
        dwh_path = os.path.join(script_dir, '..', 'DWH')
        if os.path.exists(dwh_path):
            print(os.listdir(dwh_path))
        raise FileNotFoundError(f"Kan connection_string.json niet vinden op {json_path}")
    
    with open(json_path, 'r') as file:
        data = json.load(file)
    
    print(f"Verbinding maken met database...")
    return create_engine(data["connection_string"])

def run_sql_file(engine, filepath):
    """Voer een SQL bestand uit op de database"""
    print(f"Uitvoeren: {filepath}")
    
    with open(filepath, 'r', encoding='utf-8') as f:
        sql_content = f.read()
    
    # split op GO statements
    statements = sql_content.split('GO')
    
    with engine.connect() as conn:
        for statement in statements:
            if statement.strip():
                try:
                    conn.execute(text(statement))
                    conn.commit()
                    print(f"  ✓ Statement uitgevoerd")
                except Exception as e:
                    print(f"  ✗ Fout: {e}")
    
    print(f"Klaar met {filepath}\n")

def main():
    engine = get_engine()
    
    # bepaal de juiste map voor stored procedures
    script_dir = os.path.dirname(os.path.abspath(__file__))
    proc_dir = os.path.join(script_dir, 'stored_procedures')
    
    print(f"Zoeken naar procedures in: {proc_dir}")
    
    # controleer of de map bestaat
    if not os.path.exists(proc_dir):
        print(f"FOUT: Map niet gevonden: {proc_dir}")
        print(f"Bestaande mappen in {script_dir}:")
        print(os.listdir(script_dir))
        return
    
    # lijst van SQL bestanden
    sql_files = [
        "01_GetTotaalFietsersSinds.sql",
        "02_GetTotaalFietsersOpDatum.sql", 
        "03_GetWindData.sql",
        "04_GetBlueBikesStats.sql",
        "05_GetAllCountingPoints.sql"
    ]
    
    for sql_file in sql_files:
        filepath = os.path.join(proc_dir, sql_file)
        if os.path.exists(filepath):
            run_sql_file(engine, filepath)
        else:
            print(f"Bestand niet gevonden: {filepath}")

if __name__ == "__main__":
    main()