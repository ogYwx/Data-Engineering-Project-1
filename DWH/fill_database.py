def run_pipeline():
    engine = get_engine()
    fill_DimDate(engine)
    fill_DimTime(engine)
    fill_DimLocation(engine)
    fill_DimTransportMode(engine)
    fill_DimWeatherStation(engine)
    fill_FactMeteo(engine)
    fill_DimDepartment(engine)
    fill_FactDepartmentHeadCount(engine)
    fill_DimBlueBikeLocation(engine)
    fill_FactBlueBikeCounts(engine)
    fill_DimEmployee(engine)
    fill_FactBikeKilometersEmployee(engine)
    fill_DimCountingPoint(engine)
    fill_FactCountings(engine)

def main():
    run_pipeline()

if __name__ == "__main__":
    main()
