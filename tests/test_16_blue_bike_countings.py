import pytest
from conftest import run_check, run_custom_check, run_range_check
from validation_utils import table, join_avg_sql_like

# Pas aan
TABLE_LEFT = 'DimBlueBikeLocation'
TABLE_RIGHT = 'FactBlueBikeCounts'

COLUMNS_LEFT = {
    "bluebikelocation_key": "blue_bikes_location_key",
    "id": "id",
    "name": "name",
    "province": "province",
    "municipality": "municipality",
    "zipcode": "zipcode",
    "latitude": "latitude",
    "longitude": "longitude"
}

COLUMNS_RIGHT = {
    "date_key": "date_key",
    "time_key": "time_key",
    "bluebikelocation_key": "blue_bikes_location_key",
    "bikes_available": "blue_bikes_available",
    "bikes_in_use": "bikes_in_use"
}

check = table(TABLE_RIGHT)

CHECKS = [
    check("row_count_at_least", 0),
    check("not_null_all", [COLUMNS_RIGHT["date_key"], COLUMNS_RIGHT["time_key"], COLUMNS_RIGHT['bluebikelocation_key']]),
    check("no_empty_all", [COLUMNS_RIGHT["date_key"], COLUMNS_RIGHT["time_key"], COLUMNS_RIGHT['bluebikelocation_key']]),
    check("unique_key", [COLUMNS_RIGHT["date_key"], COLUMNS_RIGHT["time_key"], COLUMNS_RIGHT['bluebikelocation_key']]),
]


@pytest.mark.parametrize("check_def", CHECKS, ids=[c["name"] for c in CHECKS])
def test_blue_bike_locaties(db, check_def):
    run_check(db, check_def)

@pytest.mark.parametrize(
    "location, min_count, max_count",
    [
        ("%Oostende%", 70, 80),
        ("%Deinze station%", 100, 110),
        ("%Ieper%", 5, 10),
        ("%Machelen%", 5, 15),
    ],
)
def test_locations_range(db, location, min_count, max_count):


    sql = join_avg_sql_like(
        COLUMNS_RIGHT["bikes_available"],
        TABLE_RIGHT,
        TABLE_LEFT,
        COLUMNS_RIGHT["bluebikelocation_key"],
        COLUMNS_LEFT["bluebikelocation_key"],
        COLUMNS_LEFT["name"],
    )

    run_range_check(
        db=db,
        table=TABLE_RIGHT,
        name=f"gemiddeld aantal beschikbare fietsen in {location}",
        sql=sql,
        min_expected=min_count,
        max_expected=max_count,
        params=(location,),
    )

