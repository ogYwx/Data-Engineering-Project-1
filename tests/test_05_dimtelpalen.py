import pytest
from conftest import run_check, run_custom_check, run_tolerance_check
from validation_utils import table

# Pas aan
TABLE = 'DimCountingPoint'
COLUMNS = {
    "counting_point_key": "counting_point_key",
    "counting_point_name": "counting_point_name",
    "zipcode": "zipcode",
    "municipality": "municipality",
    "province": "province",
    "latitude": "latitude",
    "longitude": "longitude"    
}

check = table(TABLE)

CHECKS = [
    check("row_count", 356),
    check("not_null", COLUMNS['province']),
    check("no_empty", COLUMNS['province']),
    # check("unique_key", [COLUMNS["latitude"], COLUMNS["longitude"]]),
    check("unique", COLUMNS["counting_point_key"]),
]


@pytest.mark.parametrize("check_def", CHECKS, ids=[c["name"] for c in CHECKS])
def test_countingpoints_locaties(db, check_def):
    run_check(db, check_def)

@pytest.mark.parametrize(
    "province, expected_count",
    [
        ("Antwerpen", 105),
        ("West-Vlaanderen", 53),
        ("Oost-Vlaanderen", 53),
        ("Vlaams-Brabant", 67),
        ("Limburg", 77),        
    ],
    ids=lambda x: str(x),
)


def test_countingpoints_locations_count_per_province(db, province, expected_count):
    sql = f"""
        SELECT COUNT(*)
        FROM {TABLE}
        WHERE {COLUMNS['province']} = ?
    """

    run_tolerance_check(
        db=db,
        table=TABLE,
        name=f"aantal records voor provincie {province}",
        sql=sql,
        expected=expected_count,
        tolerance=2,        
        params=(province,),
    )

@pytest.mark.parametrize(
    "municipality, expected_count",
    [
        ("%Wervik%", 2),
        ("%Ieper%", 3),
        ("%Lokeren%", 3),  
        ("%Lanaken%", 2),  
        ("%Sint-Martens-Latem%",0),         
        ("Mechelen",8),                  
    ],
    ids=lambda x: str(x),
)

def test_countingpoint_locations_count_in_municipality(db, municipality, expected_count):
    sql = f"""
        SELECT COUNT(*)
        FROM {TABLE}
        WHERE {COLUMNS['municipality']} LIKE ?
    """

    run_custom_check(
        db=db,
        table=TABLE,
        name=f"aantal records voor telpalen in {municipality}",
        sql=sql,
        expected=expected_count,
        params=(municipality,), 
    )

