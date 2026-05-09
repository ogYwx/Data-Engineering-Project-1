import sys
import os
import json
from sqlalchemy import create_engine, text

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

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

def test_procedure(engine, procedure_name, params=None):
    """Test een stored procedure en print de resultaten"""
    print(f"Testen van: {procedure_name}")
    
    try:
        if params:
            # bouw de parameter string voor de EXEC call
            param_list = []
            for key, value in params.items():
                if isinstance(value, str):
                    param_list.append(f"'{value}'")
                else:
                    param_list.append(str(value))
            
            sql = f"EXEC {procedure_name} {', '.join(param_list)}"
        else:
            sql = f"EXEC {procedure_name}"
        
        print(f"Uitvoeren: {sql}")
        
        with engine.connect() as conn:
            result = conn.execute(text(sql))
            rows = result.fetchall()
            
            if rows:
                # print kolomnamen
                columns = result.keys()
                print(f"\nResultaat ({len(rows)} rij(en)):")
                print("-" * 40)
                for row in rows:
                    for i, col in enumerate(columns):
                        print(f"  {col}: {row[i]}")
                    print("-" * 40)
            else:
                print("Geen resultaten gevonden.")
                
    except Exception as e:
        print(f"FOUT: {e}")

def main():
    engine = get_engine()
    print("Verbinding met database gemaakt!")
    
    # Test 1: GetTotaalFietsersSinds met dag
    test_procedure(
        engine, 
        "GetTotaalFietsersSinds",
        {"@CountingPointName": "Oostende - Gistelsesteenweg (Oost)", "@Period": "day"}
    )
    
    # Test 2: GetTotaalFietsersSinds met week
    test_procedure(
        engine, 
        "GetTotaalFietsersSinds",
        {"@CountingPointName": "Oostende - Gistelsesteenweg (Oost)", "@Period": "week"}
    )
    
    # Test 3: GetTotaalFietsersOpDatum
    test_procedure(
        engine, 
        "GetTotaalFietsersOpDatum",
        {"@CountingPointName": "Oostende - Gistelsesteenweg (Oost)", "@Date": "2024-08-04"}
    )
    
    # Test 4: GetWindData (gebruik een bestaand weerstation)
    test_procedure(
        engine, 
        "GetWindData",
        {"@WeatherStationName": "zeebrugge", "@Date": "2024-08-04"}
    )
    
    # Test 5: GetBlueBikeStats
    test_procedure(engine, "GetBlueBikesStats", None)

if __name__ == "__main__":
    main()