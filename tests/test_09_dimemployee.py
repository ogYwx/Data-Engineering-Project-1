import pytest
from conftest import run_check, run_custom_check
from validation_utils import table

# Pas aan
TABLE = 'DimEmployee'
COLUMNS = {
    "employee_key": "employee_key",
    "employee_id": "employee_id",
    "department_name": "department_name",
    "zipcode": "zipcode",
    "province": "province"
}

check = table(TABLE)

CHECKS = [
    check("not_null", COLUMNS['employee_key']),
    check("unique", COLUMNS['employee_key']),
]

@pytest.mark.parametrize("check_def", CHECKS, ids=[c["name"] for c in CHECKS])
def test_DimEmployee(db, check_def):
    run_check(db, check_def)


@pytest.mark.parametrize(
    "employee_id, department_name, zipcode, province",
    [
        (1, 'ALG', 1770, 'Vlaams-Brabant'),
        (81, 'DBT', 9720, 'Oost-Vlaanderen'),
        (194, 'DIT', 9688, 'Oost-Vlaanderen'),
        (283, 'DOWA', 9800, 'Oost-Vlaanderen'),
        (418, 'SCH', 2627, 'Antwerpen'),
        (458, 'SCH', 1730, 'Vlaams-Brabant'),                                
    ]
)
def test_employees_attributes(db, employee_id, department_name, zipcode, province ):

    sql = f"""
        SELECT COUNT(*)
        FROM {TABLE}
        WHERE {COLUMNS['employee_id']} = ?
        AND {COLUMNS['department_name']} = ?
        AND {COLUMNS['zipcode']} = ?
        AND {COLUMNS['province']} = ?      
    """

    run_custom_check(
        db=db,
        table=TABLE,
        name=f"controle personeelslid {employee_id}",
        sql=sql,
        expected=1,
        params=(employee_id, department_name, zipcode, province),
    )