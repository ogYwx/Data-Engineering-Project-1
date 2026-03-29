import pytest
from conftest import run_check, run_tolerance_check, run_custom_check
from validation_utils import table

# Pas aan
TABLE = 'DimDepartment'
COLUMNS = {
    "department_key": "department_key",
    "department_name": "entity"  
}

check = table(TABLE)

CHECKS = [
    check("row_count", 40),
    check("not_null", COLUMNS['department_name']),
    check("no_empty", COLUMNS['department_name']),
    check("unique", COLUMNS["department_name"]),
]

@pytest.mark.parametrize("check_def", CHECKS, ids=[c["name"] for c in CHECKS])
def test_countingpoints_locaties(db, check_def):
    run_check(db, check_def)


