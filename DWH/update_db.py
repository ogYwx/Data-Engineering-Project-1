import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from log import log_start, log_success, log_error

# --- Import Dim Table Updates ---
from update_dwh.update_DimDate_DimTime import update_DimDate, update_DimTime
from update_dwh.update_DimTransportMode import update_DimTransportMode_SCD
from update_dwh.update_DimWeatherStation import update_DimWeatherStation
from update_dwh.update_DimEmployee import update_DimEmployee
from update_dwh.update_DimBlueBikeLocation import update_DimBlueBikeLocation
from update_dwh.update_DimCountingPoint import update_DimCountingPoint

# --- Import Fact Table Updates ---
from update_dwh.update_FactMeteo import update_FactMeteo
from update_dwh.update_FactDepartmentHeadcount import update_FactDepartmentHeadcount
from update_dwh.update_FactBlueBikeCounts import update_FactBlueBikeCounts
from update_dwh.update_FactBikeKilometersEmployees import update_FactBikeKilometersEmployees
from update_dwh.update_FactCountings import update_FactCountings
from update_dwh.update_FactMobilityStudents import update_FactMobilityStudents
from update_dwh.update_FactStudentTransportMode import update_FactStudentTransportMode


def get_engine():
    import json
    from sqlalchemy import create_engine
    
    # Bepaal het juiste pad
    current_dir = os.path.dirname(os.path.abspath(__file__))
    config_path = os.path.join(current_dir, 'connection_string.json')
    
    if not os.path.exists(config_path):
        # Probeer alternatief pad
        config_path = os.path.join(os.path.dirname(current_dir), 'DWH', 'connection_string.json')
    
    with open(config_path, 'r') as file:
        data = json.load(file)
    return create_engine(data["connection_string"])


def run_incremental_pipeline():
    import datetime

    engine = get_engine()

    print("=" * 60)
    print("DWH INCREMENTEEL AANVULLEN - START")
    print(f"Datum: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    # Stap 1: Dimensie tabellen
    print("\n--- Stap 1: DimDate ---")
    update_DimDate(engine)

    print("\n--- Stap 2: DimTime ---")
    update_DimTime(engine)

    print("\n--- Stap 3: DimTransportMode (SCD Type 2) ---")
    update_DimTransportMode_SCD(engine)

    print("\n--- Stap 4: DimWeatherStation ---")
    update_DimWeatherStation(engine)

    print("\n--- Stap 5: DimEmployee ---")
    update_DimEmployee(engine)

    print("\n--- Stap 6: DimBlueBikeLocation ---")
    update_DimBlueBikeLocation(engine)

    print("\n--- Stap 7: DimCountingPoint (+ DimLocation) ---")
    update_DimCountingPoint(engine)

    # Stap 2: Feit tabellen
    print("\n--- Stap 8: FactMeteo ---")
    update_FactMeteo(engine)

    print("\n--- Stap 9: FactDepartmentHeadcount ---")
    update_FactDepartmentHeadcount(engine)

    print("\n--- Stap 10: FactBlueBikeCounts ---")
    update_FactBlueBikeCounts(engine)

    print("\n--- Stap 11: FactBikeKilometersEmployees ---")
    update_FactBikeKilometersEmployees(engine)

    print("\n--- Stap 12: FactCountings ---")
    update_FactCountings(engine)

    print("\n--- Stap 13: FactMobilityStudents ---")
    update_FactMobilityStudents(engine)

    print("\n--- Stap 14: FactStudentTransportMode ---")
    update_FactStudentTransportMode(engine)

    print("\n" + "=" * 60)
    print("DWH INCREMENTEEL AANVULLEN - VOLTOOID")
    print(f"Datum: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)


def main():
    script_name = "DWH Update Pipeline"
    log_start(script_name)
    
    try:
        run_incremental_pipeline()
        log_success(script_name, "Alle tabellen zijn bijgewerkt met nieuwe data.")
    except Exception as e:
        log_error(script_name, str(e))
        raise 

if __name__ == "__main__":
    main()
