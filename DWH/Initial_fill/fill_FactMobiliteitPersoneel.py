import glob
import re
import uuid

import pandas as pd
from sqlalchemy import text


# Exact source mapping you provided
VERVOERMIDDEL_CODE_MAP = {
    "18.0": "Te voet",
    "10.0": "Fiets of elektrische fiets (speed pedelec inbegrepen)",
    "20.0": "Step (al dan niet elektrisch), monowheel, hoverboard, enz.",
    "15.0": "Trein",
    "16.0": "Bus, tram of metro",
    "19.0": "Voertuigen van commerciële deelplatformen (bluebike, cambio, ...)",
    "1.0": "Wagen, bestelwagen of vrachtwagen alleen of met familieleden",
    "17.0": "Wagen, bestelwagen of vrachtwagen, met andere werknemers (op dezelfde of een andere vestigingseenheid tewerkgesteld)",
    "7.0": "Bromfiets of motorfiets",
}

# Source label -> existing DimTransportMode name
# (DimTransportMode remains unchanged)
SOURCE_LABEL_TO_DIM_NAME = {
    "te voet": "transportmiddel",
    "fiets of elektrische fiets (speed pedelec inbegrepen)": "fiets",
    "step (al dan niet elektrisch), monowheel, hoverboard, enz.": "transportmiddel",
    "trein": "trein",
    "bus, tram of metro": "bus",
    "voertuigen van commerciële deelplatformen (bluebike, cambio, ...)": "auto",
    "wagen, bestelwagen of vrachtwagen alleen of met familieleden": "auto",
    "wagen, bestelwagen of vrachtwagen, met andere werknemers (op dezelfde of een andere vestigingseenheid tewerkgesteld)": "auto",
    "bromfiets of motorfiets": "auto",
}


def _read_csv(path: str) -> pd.DataFrame:
    return pd.read_csv(path, sep=";")


def _normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = (
        pd.Index(df.columns)
        .astype(str)
        .str.strip()
        .str.lower()
        .str.replace(r"\s+", " ", regex=True)
    )
    return df


def _normalize_text(s: str) -> str:
    s = str(s).strip().lower()
    s = re.sub(r"\s+", " ", s)
    return s


def _upsert_replace_by_keys(engine, table_name: str, df: pd.DataFrame, key_cols):
    if df.empty:
        print(f"  {table_name}: geen rijen om te laden")
        return

    stage = f"stg_{table_name}_{uuid.uuid4().hex[:8]}"
    cols = list(df.columns)
    join_cond = " AND ".join([f"T.[{k}] = S.[{k}]" for k in key_cols])
    col_list = ", ".join([f"[{c}]" for c in cols])

    sql = f"""
    DELETE T
    FROM dbo.[{table_name}] T
    INNER JOIN dbo.[{stage}] S
        ON {join_cond};

    INSERT INTO dbo.[{table_name}] ({col_list})
    SELECT {col_list}
    FROM dbo.[{stage}];
    """

    with engine.begin() as conn:
        n_cols = max(1, len(df.columns))
        safe_chunksize = max(1, 2000 // n_cols)  # SQL Server param limit

        df.to_sql(
            stage,
            conn,
            schema="dbo",
            if_exists="replace",
            index=False,
            method="multi",
            chunksize=safe_chunksize,
        )

        conn.execute(text(sql))
        conn.execute(text(f"DROP TABLE dbo.[{stage}]"))

    print(f"  {table_name}: {len(df)} rijen upserted")


def _load_tm_map_existing(engine):
    dim_tm = pd.read_sql(
        "SELECT transport_mode_key, transport_mode_name FROM DimTransportMode", engine
    )
    if dim_tm.empty:
        raise ValueError("DimTransportMode is leeg.")

    dim_tm["transport_mode_name"] = (
        dim_tm["transport_mode_name"].astype(str).str.strip().str.lower()
    )
    tm_map = dict(zip(dim_tm["transport_mode_name"], dim_tm["transport_mode_key"]))

    required_min = {"fiets", "trein", "bus", "auto"}
    missing = [m for m in required_min if m not in tm_map]
    if missing:
        raise ValueError(f"Ontbrekende verplichte waarden in DimTransportMode: {missing}")

    # Fallback without modifying dim
    if "transportmiddel" in tm_map:
        fallback_key = int(tm_map["transportmiddel"])
    elif "fiets" in tm_map:
        fallback_key = int(tm_map["fiets"])
    else:
        fallback_key = int(tm_map["auto"])

    return tm_map, fallback_key


def _extract_employee_id_from_response_id(series: pd.Series) -> pd.Series:
    # R_123 -> 123
    return pd.to_numeric(
        series.astype(str).str.extract(r"(\d+)", expand=False), errors="coerce"
    ).astype("Int64")


def _ensure_employees_exist(engine, employee_ids: pd.Series):
    ids = sorted(set(employee_ids.dropna().astype(int).tolist()))
    if not ids:
        return

    existing = pd.read_sql("SELECT employee_id FROM DimEmployee", engine)
    existing_ids = set(
        pd.to_numeric(existing["employee_id"], errors="coerce")
        .dropna()
        .astype(int)
        .tolist()
    )

    missing = [i for i in ids if i not in existing_ids]
    if not missing:
        return

    rows = pd.DataFrame(
        {
            "employee_id": missing,
            "department_name": ["Survey"] * len(missing),
            "zipcode": [pd.NA] * len(missing),
            "province": [pd.NA] * len(missing),
            "entity": ["Unknown"] * len(missing),
            "head_campus": [pd.NA] * len(missing),
        }
    )

    with engine.begin() as conn:
        rows.to_sql(
            "DimEmployee",
            conn,
            schema="dbo",
            if_exists="append",
            index=False,
            method="multi",
            chunksize=300,
        )


def _map_vervoermiddel_to_dim_name(value):
    """
    IMPORTANT: source CSV stores vervoermiddel codes scaled by 10.
    Example: CSV 10.0 means real code 1.0 (car), CSV 100.0 means real code 10.0 (bike).

    Mapping order:
    1) Numeric code mapping (try /10 first, then raw as fallback)
    2) Exact text label mapping
    3) Keyword fallback
    """
    v = str(value).strip()
    norm_label = _normalize_text(v)

    # Null/empty
    if norm_label in ["", "nan", "none", "nvt", "n.v.t.", "-", "/"]:
        return "transportmiddel"

    # A) numeric code mapping
    num = pd.to_numeric(v.replace(",", "."), errors="coerce")
    if not pd.isna(num):
        # Try scaled (/10) FIRST to avoid collisions (e.g. 10.0 could otherwise match code 10.0)
        candidates = [f"{float(num) / 10.0:.1f}", f"{float(num):.1f}"]
        for c in candidates:
            if c in VERVOERMIDDEL_CODE_MAP:
                label = _normalize_text(VERVOERMIDDEL_CODE_MAP[c])
                return SOURCE_LABEL_TO_DIM_NAME.get(label, "transportmiddel")

    # B) exact label mapping
    if norm_label in SOURCE_LABEL_TO_DIM_NAME:
        return SOURCE_LABEL_TO_DIM_NAME[norm_label]

    # C) keyword fallback
    if "fiets" in norm_label or "pedelec" in norm_label or "bike" in norm_label:
        return "fiets"
    if "trein" in norm_label or "train" in norm_label:
        return "trein"
    if "bus" in norm_label or "tram" in norm_label or "metro" in norm_label:
        return "bus"
    if (
        "wagen" in norm_label
        or "auto" in norm_label
        or "vrachtwagen" in norm_label
        or "bestelwagen" in norm_label
    ):
        return "auto"
    if (
        "carpool" in norm_label
        or "deelplatform" in norm_label
        or "cambio" in norm_label
        or "bluebike" in norm_label
    ):
        return "auto"
    if "bromfiets" in norm_label or "motorfiets" in norm_label:
        return "auto"
    if "te voet" in norm_label or "wandel" in norm_label or "step" in norm_label or "hoverboard" in norm_label:
        return "transportmiddel"

    return "transportmiddel"


def fill_FactMobiliteitPersoneel(engine):
    files = sorted(glob.glob("data/DWH_HOGENT_mobiliteit.csv"))
    if not files:
        print("  Geen personeelsmobiliteit bestand gevonden")
        return

    # DimDate
    dim_date = pd.read_sql("SELECT date_key FROM DimDate", engine)
    valid_dates = set(
        pd.to_numeric(dim_date["date_key"], errors="coerce")
        .dropna()
        .astype(int)
        .tolist()
    )

    default_date_key = 20160101
    if default_date_key not in valid_dates:
        raise ValueError("date_key 20160101 ontbreekt in DimDate.")

    # DimTransportMode (read only)
    tm_map, fallback_tm_key = _load_tm_map_existing(engine)

    # DimLocation
    dim_loc = pd.read_sql(
        "SELECT location_key, postal_code, municipality FROM DimLocation", engine
    )
    dim_loc["postal_code"] = pd.to_numeric(dim_loc["postal_code"], errors="coerce").astype(
        "Int64"
    )
    loc_by_postal = dict(
        zip(
            dim_loc.dropna(subset=["postal_code"])["postal_code"].astype(int),
            dim_loc.dropna(subset=["postal_code"])["location_key"],
        )
    )
    dim_loc["municipality_norm"] = (
        dim_loc["municipality"].astype(str).str.strip().str.lower()
    )
    loc_by_muni = dict(zip(dim_loc["municipality_norm"], dim_loc["location_key"]))

    all_out = []

    for f in files:
        df = _normalize_columns(_read_csv(f))
        print(f"  {len(df)} rijen ingelezen uit {f}")

        if "recorddate" not in df.columns or "responseid" not in df.columns:
            raise ValueError(
                "Kolommen 'RecordDate' en/of 'ResponseId' ontbreken in bronbestand."
            )

        # employee_id from ResponseId
        employee_ids = _extract_employee_id_from_response_id(df["responseid"])
        _ensure_employees_exist(engine, employee_ids)

        dim_emp = pd.read_sql("SELECT employee_key, employee_id FROM DimEmployee", engine)
        dim_emp["employee_id"] = pd.to_numeric(dim_emp["employee_id"], errors="coerce").astype(
            "Int64"
        )
        emp_map = dict(
            zip(
                dim_emp["employee_id"].dropna().astype(int),
                dim_emp["employee_key"],
            )
        )

        out = pd.DataFrame(index=df.index)

        # date_key
        d = pd.to_datetime(df["recorddate"], errors="coerce", dayfirst=True)
        out["date_key"] = pd.to_numeric(d.dt.strftime("%Y%m%d"), errors="coerce").astype(
            "Int64"
        )
        out.loc[out["date_key"].isna(), "date_key"] = default_date_key
        out["date_key"] = out["date_key"].astype(int)
        out.loc[~out["date_key"].isin(valid_dates), "date_key"] = default_date_key

        # employee_key
        out["employee_key"] = employee_ids.map(emp_map).astype("Int64")
        fallback_emp_key = int(dim_emp["employee_key"].iloc[0])
        out["employee_key"] = out["employee_key"].fillna(fallback_emp_key).astype(int)

        # transport_mode_key
        if "vervoermiddel" in df.columns:
            dim_mode_name = df["vervoermiddel"].map(_map_vervoermiddel_to_dim_name)
            out["transport_mode_key"] = (
                dim_mode_name.map(tm_map).fillna(fallback_tm_key).astype(int)
            )
        else:
            out["transport_mode_key"] = fallback_tm_key

        # location_key (nullable)
        out["location_key"] = pd.Series([pd.NA] * len(out), dtype="Int64")
        if "postcode" in df.columns:
            p = pd.to_numeric(df["postcode"], errors="coerce").astype("Int64")
            out["location_key"] = p.map(loc_by_postal).astype("Int64")
        if "gemeente" in df.columns:
            miss = out["location_key"].isna()
            m = df["gemeente"].astype(str).str.strip().str.lower()
            out.loc[miss, "location_key"] = m.loc[miss].map(loc_by_muni).astype("Int64")

        # commute_distance_km (nullable) - source value is scaled by 10
        if "pendelafstand" in df.columns:
            km = (
                df["pendelafstand"]
                .astype(str)
                .str.replace(",", ".", regex=False)
                .str.lower()
                .str.replace("km", "", regex=False)
                .str.strip()
            )
            parsed = pd.to_numeric(
                km.str.extract(r"(\d+(?:\.\d+)?)", expand=False), errors="coerce"
            )
            out["commute_distance_km"] = parsed / 10.0
        else:
            out["commute_distance_km"] = pd.NA

        # Respect fact PK
        out = out.drop_duplicates(
            subset=["date_key", "employee_key", "transport_mode_key"], keep="last"
        )

        all_out.append(
            out[
                [
                    "date_key",
                    "employee_key",
                    "transport_mode_key",
                    "location_key",
                    "commute_distance_km",
                ]
            ]
        )

    final_df = pd.concat(all_out, ignore_index=True).drop_duplicates(
        subset=["date_key", "employee_key", "transport_mode_key"], keep="last"
    )

    _upsert_replace_by_keys(
        engine=engine,
        table_name="FactMobilityEmployees",
        df=final_df,
        key_cols=["date_key", "employee_key", "transport_mode_key"],
    )
