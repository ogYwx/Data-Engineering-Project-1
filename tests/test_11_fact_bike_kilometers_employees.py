import pytest
from conftest import run_check, run_custom_check, run_tolerance_check
from validation_utils import table

# Pas aan
TABLE = 'FactBikeKilometersEmployees'
COLUMNS = {
    "date_key": "date_key",
    "employee_key": "employee_key",
    "kilometers": "total_kilometers"
}

check = table(TABLE)

CHECKS = [
    check("row_count_at_least", 0),
    check("not_null_all", [COLUMNS["date_key"], COLUMNS["employee_key"]]),
    check("no_empty_all", [COLUMNS["date_key"], COLUMNS["employee_key"]]),
    check("unique_key", [COLUMNS["date_key"], COLUMNS["employee_key"]]),
]

@pytest.mark.parametrize("check_def", CHECKS, ids=[c["name"] for c in CHECKS])
def test_FactBikeKilometersEmployees(db, check_def):
    run_check(db, check_def)


@pytest.mark.parametrize(
    "date_key, expected_count",
    [
        (20240108, 1993),
        (20240304, 2316),
        (20240607, 1672),  
        (20250219, 3427.7),  
        (20250510, 2.8),         
        (20251112, 1446.4),                  
    ],
    ids=lambda x: str(x),
)

def test_trainstations_locations_count_in_municipality(db, date_key, expected_count):
    sql = f"""
        SELECT SUM({COLUMNS['kilometers']})
        FROM {TABLE}
        WHERE {COLUMNS['date_key']} = ?
    """

    run_tolerance_check(
        db=db,
        table=TABLE,
        name=f"totaal aantal gefietste kilometers op dag {date_key}",
        sql=sql,
        expected=expected_count,
        tolerance=0.1,
        params=(date_key),
    )