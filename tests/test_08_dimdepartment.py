import pytest
from conftest import run_check, run_tolerance_check, run_custom_check
from validation_utils import table

# Pas aan
TABLE = 'DimDepartment'
COLUMNS = {
    "department_key": "department_key",
    "department_name": "department_name"  
}

check = table(TABLE)

CHECKS = [
    check("row_count", 80),
    check("not_null", COLUMNS['department_name']),
    check("no_empty", COLUMNS['department_name']),
    check("unique", COLUMNS["department_name"]),
]
