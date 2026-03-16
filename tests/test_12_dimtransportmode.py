import pytest
from conftest import run_check, run_custom_check, run_tolerance_check
from validation_utils import table

# Pas aan
TABLE = 'DimTransportMode'
COLUMNS = {
    "transport_mode": "transport_mode",
    "emission_CO2_per_km": "emission_CO2_per_km"
}

check = table(TABLE)

CHECKS = [
    check("row_count_at_least", 0),
    check("not_null", COLUMNS['transport_mode']),
    check("unique", COLUMNS['transport_mode']),
]


@pytest.mark.parametrize("check_def", CHECKS, ids=[c["name"] for c in CHECKS])
def test_DimTransportMode(db, check_def):
    run_check(db, check_def)


@pytest.mark.parametrize(
    "transport_mode, emission_CO2_per_km",
    [
        ("Train", 0.02),
        ("Bus", 0.03),
        ("Car", 0.15),
        ("Airplane - 700 km", 0.2),
        ("Airplane + 700 km", 0.3),
        ("Airplane + 2500 km", 0.4),                     
        ("Bicycle", 0),       
        ("Boat", 0)               
    ]
)

def test_time_attributes(db, transport_mode, emission_CO2_per_km):

    sql = f"""
        SELECT COUNT(*)
        FROM {TABLE}
        WHERE {COLUMNS['transport_mode']} = ?
        AND {COLUMNS['emission_CO2_per_km']} = ?
    """

    run_custom_check(
        db=db,
        table=TABLE,
        name=f"controle transport_mode {transport_mode}",
        sql=sql,
        expected=1,
        params=(transport_mode, emission_CO2_per_km),
    )