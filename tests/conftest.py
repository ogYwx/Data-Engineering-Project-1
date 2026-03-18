import pytest
import operator
from collections import defaultdict
from sqlalchemy import create_engine
import json


OPS = {
    "==": operator.eq,
    "!=": operator.ne,
    ">": operator.gt,
    "<": operator.lt,
    ">=": operator.ge,
    "<=": operator.le,
}

VALIDATION_RESULTS = []


@pytest.fixture(scope="session")
def db():
    with open("DWH/connection_string.json", "r", encoding="utf-8") as f:
        conn_str = json.load(f)["connection_string"]

    engine = create_engine(
        conn_str,
        future=True,
        pool_pre_ping=True
    )

    conn = engine.connect()
    yield conn
    conn.close()
    engine.dispose()


def record_result(table, name, expected, actual, success):
    VALIDATION_RESULTS.append({
        "table": table,
        "name": name,
        "expected": str(expected),
        "actual": actual,
        "success": success,
    })


def run_check(db, check):
    row = db.exec_driver_sql(check["sql"]).fetchone()
    actual = row[0] if row else None

    success = OPS[check["op"]](actual, check["expected"])

    record_result(
        table=check["table"],
        name=check["name"],
        expected=f"{check['op']} {check['expected']}",
        actual=actual,
        success=success,
    )

    assert success, (
        f"[{check['table']}] {check['name']} mislukt\n"
        f"SQL: {check['sql']}\n"
        f"Verwacht: {check['op']} {check['expected']}\n"
        f"Gekregen: {actual}"
    )


def run_custom_check(db, table, name, sql, expected, params=None):
    if params is None:
        row = db.exec_driver_sql(sql).fetchone()
    else:
        row = db.exec_driver_sql(sql, params).fetchone()

    actual = row[0] if row else None
    success = actual == expected

    record_result(
        table=table,
        name=name,
        expected=f"== {expected}",
        actual=actual,
        success=success,
    )

    assert success, (
        f"[{table}] {name} mislukt\n"
        f"SQL: {sql}\n"
        f"Verwacht: {expected}\n"
        f"Gekregen: {actual}"
    )


def run_range_check(db, table, name, sql, min_expected, max_expected, params=None):
    if params is None:
        row = db.exec_driver_sql(sql).fetchone()
    else:
        row = db.exec_driver_sql(sql, params).fetchone()

    actual = row[0] if row else None
    success = actual is not None and min_expected <= actual <= max_expected

    record_result(
        table=table,
        name=name,
        expected=f"{min_expected}..{max_expected}",
        actual=actual,
        success=success,
    )

    assert success, (
        f"[{table}] {name} mislukt\n"
        f"SQL: {sql}\n"
        f"Verwacht tussen {min_expected} en {max_expected}\n"
        f"Gekregen: {actual}"
    )


def run_tolerance_check(db, table, name, sql, expected, tolerance=0.01, params=None):
    if params is None:
        row = db.exec_driver_sql(sql).fetchone()
    else:
        row = db.exec_driver_sql(sql, params).fetchone()

    actual = row[0] if row else None
    success = actual is not None and abs(float(actual) - float(expected)) <= tolerance

    record_result(
        table=table,
        name=name,
        expected=f"{expected} ± {tolerance}",
        actual=actual,
        success=success,
    )

    assert success, (
        f"[{table}] {name} mislukt\n"
        f"SQL: {sql}\n"
        f"Verwacht: {expected} ± {tolerance}\n"
        f"Gekregen: {actual}"
    )


def pytest_sessionfinish(session, exitstatus):
    if not VALIDATION_RESULTS:
        return

    grouped = defaultdict(list)
    for result in VALIDATION_RESULTS:
        grouped[result["table"]].append(result)

    total_passed = 0
    total_failed = 0

    print("\n" + "=" * 70)
    print("VALIDATIERAPPORT PER TABEL")
    print("=" * 70)

    for table, results in grouped.items():
        passed = sum(r["success"] for r in results)
        failed = len(results) - passed

        total_passed += passed
        total_failed += failed

        print(f"\nTabel: {table}")
        print("-" * 70)
        print(f"Geslaagd: {passed}")
        print(f"Gefaald : {failed}")
        print(f"Totaal   : {len(results)}")

        for r in results:
            status = "OK" if r["success"] else "FAIL"
            print(
                f"  [{status}] {r['name']} | verwacht {r['expected']} | gekregen {r['actual']}"
            )

    print("\n" + "=" * 70)
    print("ALGEMENE SAMENVATTING")
    print("=" * 70)
    print(f"Totaal geslaagd: {total_passed}")
    print(f"Totaal gefaald : {total_failed}")
    print(f"Totaal checks  : {total_passed + total_failed}")
    print("=" * 70)
