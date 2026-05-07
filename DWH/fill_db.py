import os
# --- Import Dim Table Fills ---
from Initial_fill.fill_DimDate_DimTime import fill_DimDate, fill_DimTime
from Initial_fill.fill_DimLocation import fill_DimLocation
from Initial_fill.fill_DimTransportMode import fill_DimTransportMode
from Initial_fill.fill_DimWeatherStation import fill_DimWeatherStation
from Initial_fill.fill_DimDepartment import fill_DimDepartment
from Initial_fill.fill_DimBlueBikeLocation import fill_DimBlueBikeLocation
from Initial_fill.fill_DimEmployee import fill_DimEmployee
from Initial_fill.fill_DimCountingPoint import fill_DimCountingPoint
from Initial_fill.fill_DimTrainstation import fill_DimTrainstation

# --- Import Fact Table Fills ---
from Initial_fill.fill_FactMeteo import fill_FactMeteo
from Initial_fill.fill_FactDepartmentHeadcount import fill_FactDepartmentHeadcount
from Initial_fill.fill_FactBlueBikeCounts import fill_FactBlueBikeCounts
from Initial_fill.fill_FactBikeKilometersEmployees import fill_FactBikeKilometersEmployees
from Initial_fill.fill_FactCountings import fill_FactCountings
from Initial_fill.fill_FactMobiliteitPersoneel import fill_FactMobiliteitPersoneel
from Initial_fill.fill_FactStudentTransportMode import fill_FactStudentTransportMode


def get_engine():
    import json
    from sqlalchemy import create_engine

    with open('/home/vicuser/School/data-engineering-project-i-2025-2026-dep-g20/DWH/connection_string.json', 'r') as file:
        data = json.load(file)
    return create_engine(data["connection_string"])


def run_pipeline():
    engine = get_engine()
    print("=" * 60)
    print("DATA WAREHOUSE VULLEN - START")
    print("=" * 60)


    # Stap 1: Vul de onafhankelijke dimensietabellen eerst
    print("\n--- Stap 1: DimDate ---")
    fill_DimDate(engine)

    print("\n--- Stap 2: DimTime ---")
    fill_DimTime(engine)

    print("\n--- Stap 3: DimLocation ---")
    fill_DimLocation(engine)

    print("\n--- Stap 4: DimTransportMode ---")
    fill_DimTransportMode(engine)


    # Stap 2: Vul dimensietabellen die afhankelijk zijn van DimLocation
    print("\n--- Stap 5: DimWeatherStation ---")
    fill_DimWeatherStation(engine)

    print("\n--- Stap 6: DimDepartment ---")
    fill_DimDepartment(engine)

    print("\n--- Stap 7: DimBlueBikeLocation ---")
    fill_DimBlueBikeLocation(engine)

    print("\n--- Stap 8: DimEmployee ---")
    fill_DimEmployee(engine)

    print("\n--- Stap 9: DimCountingPoint ---")
    fill_DimCountingPoint(engine)

    print("\n--- Stap 10: DimTrainstation ---")
    fill_DimTrainstation(engine)

   
    # Stap 3: Vul de feitentabellen (afhankelijk van dimensies)
    print("\n--- Stap 11: FactMeteo ---")
    fill_FactMeteo(engine)

    print("\n--- Stap 12: FactDepartmentHeadcount ---")
    fill_FactDepartmentHeadcount(engine)

    print("\n--- Stap 13: FactBlueBikeCounts ---")
    fill_FactBlueBikeCounts(engine)

    print("\n--- Stap 14: FactBikeKilometersEmployees ---")
    fill_FactBikeKilometersEmployees(engine)

    print("\n--- Stap 15: FactCountings ---")
    fill_FactCountings(engine)

    print("\n--- Stap 16: FactMobilityEmployees ---")
    fill_FactMobiliteitPersoneel(engine)

    print("\n--- Stap 17: FactStudentMobility ---")
    fill_FactStudentTransportMode(engine)


    print("\n" + "=" * 60)
    print("DATA WAREHOUSE VULLEN - VOLTOOID")
    print("=" * 60)


def main():
    run_pipeline() 
if __name__ == "__main__":
    main()
