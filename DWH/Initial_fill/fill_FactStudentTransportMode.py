import glob
import os
import re
import uuid
import pandas as pd
from sqlalchemy import text


def _read_file_flexible(path: str) -> pd.DataFrame:
    ext = os.path.splitext(path)[1].lower()
    if ext in [".xlsx", ".xls"]:
        return pd.read_excel(path)
    try:
        return pd.read_csv(path, sep=";")
    except Exception:
        return pd.read_csv(path, sep=",")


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


def _datekey_from_column(series: pd.Series) -> pd.Series:
    s = series.astype(str).str.extract(r"(\d{8})", expand=False)
    return pd.to_numeric(s, errors="coerce").astype("Int64")


def _datekey_from_datetime(series: pd.Series) -> pd.Series:
    d = pd.to_datetime(series, errors="coerce")
    return d.dt.strftime("%Y%m%d").astype("Int64")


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
        df.to_sql(stage, conn, schema="dbo", if_exists="replace", index=False, method="multi", chunksize=1000)
        conn.execute(text(sql))
        conn.execute(text(f"DROP TABLE dbo.[{stage}]"))

    print(f"  {table_name}: {len(df)} rijen upserted")


def _ensure_unknown_transport_mode(engine):
    with engine.begin() as conn:
        conn.execute(text("""
            INSERT INTO DimTransportMode (transport_mode_name, emission_of_co2_per_km)
            SELECT 'onbekend', 0
            WHERE NOT EXISTS (
                SELECT 1 FROM DimTransportMode WHERE LOWER(transport_mode_name) = 'onbekend'
            )
        """))

    dim_tm = pd.read_sql("SELECT transport_mode_key, transport_mode_name FROM DimTransportMode", engine)
    dim_tm["transport_mode_name"] = dim_tm["transport_mode_name"].astype(str).str.strip().str.lower()
    tm_map = dict(zip(dim_tm["transport_mode_name"], dim_tm["transport_mode_key"]))
    unknown_key = int(dim_tm.loc[dim_tm["transport_mode_name"] == "onbekend", "transport_mode_key"].iloc[0])
    return tm_map, unknown_key


def _norm_mode(x: str) -> str:
    s = str(x).strip().lower()
    s = re.sub(r"\s+", " ", s)

    if s in ["", "nan", "none", "-", "/", "nvt", "n.v.t."]:
        return "onbekend"
    if any(k in s for k in ["fiets", "bike", "bicycle", "velo"]):
        return "fiets"
    if any(k in s for k in ["te voet", "voet", "wandel", "lopen", "walk"]):
        return "te voet"
    if any(k in s for k in ["auto", "wagen", "car"]):
        return "auto"
    if "trein" in s or "train" in s:
        return "trein"
    if "bus" in s:
        return "bus"
    if "tram" in s:
        return "tram"
    if "metro" in s:
        return "metro"
    if "step" in s or "scooter" in s:
        return "step"
    return s


def fill_FactStudentTransportMode(engine):
    files = sorted(glob.glob("data/Registratie_vervoermiddel_studenten_DEPI*.xlsx"))
    files = list(dict.fromkeys(files))

    if not files:
        print("  Geen studentenmobiliteit bestanden gevonden")
        return

    valid_dates = set(
        pd.to_numeric(pd.read_sql("SELECT date_key FROM DimDate", engine)["date_key"], errors="coerce")
        .dropna()
        .astype(int)
        .tolist()
    )

    tm_map, unknown_tm_key = _ensure_unknown_transport_mode(engine)

    default_date_key = 20160101
    if default_date_key not in valid_dates:
        raise ValueError("Default date_key 20160101 niet gevonden in DimDate.")

    all_out = []

    for f in files:
        df = _normalize_columns(_read_file_flexible(f))
        print(f"  {len(df)} rijen ingelezen uit {f}")

        id_col = "id" if "id" in df.columns else None
        column_col = "column" if "column" in df.columns else None
        start_col = "start time" if "start time" in df.columns else None
        email_col = "email" if "email" in df.columns else None
        mode_col = "vervoermiddel" if "vervoermiddel" in df.columns else None
        dist_col = "aantal km" if "aantal km" in df.columns else None

        if mode_col is None:
            raise ValueError("Kolom 'Vervoermiddel' ontbreekt.")

        out = pd.DataFrame(index=df.index)

        if id_col:
            out["submission_id"] = pd.to_numeric(df[id_col], errors="coerce").astype("Int64")
        else:
            out["submission_id"] = pd.Series(range(1, len(df) + 1), index=df.index).astype("Int64")

        date_from_column = _datekey_from_column(df[column_col]) if column_col else pd.Series([pd.NA] * len(df), dtype="Int64")
        date_from_start = _datekey_from_datetime(df[start_col]) if start_col else pd.Series([pd.NA] * len(df), dtype="Int64")

        out["date_key"] = date_from_column.fillna(date_from_start)

        missing_before = out["date_key"].isna().sum()
        out.loc[out["date_key"].isna(), "date_key"] = default_date_key

        out["date_key"] = out["date_key"].astype(int)
        invalid_mask = ~out["date_key"].isin(valid_dates)
        invalid_count = int(invalid_mask.sum())
        out.loc[invalid_mask, "date_key"] = default_date_key

        if email_col:
            email_raw = df[email_col].astype(str).str.strip().str.lower()
            email_raw = email_raw.replace({"": pd.NA, "nan": pd.NA, "none": pd.NA})
        else:
            email_raw = pd.Series([pd.NA] * len(df), index=df.index)

        anon_mask = email_raw.isna() | email_raw.str.contains("anonymous|anoniem", case=False, na=False)
        sid_text = out["submission_id"].astype("Int64").astype(str)
        out["student_email"] = email_raw
        out.loc[anon_mask, "student_email"] = "anonymous_" + sid_text[anon_mask] + "@unknown.local"

        mode_norm = df[mode_col].map(_norm_mode)
        out["transport_mode_key"] = mode_norm.map(tm_map).fillna(unknown_tm_key).astype(int)

        if dist_col:
            km = (
                df[dist_col]
                .astype(str)
                .str.lower()
                .str.replace(",", ".", regex=False)
                .str.replace("km", "", regex=False)
                .str.strip()
            )
            out["commute_distance_km"] = pd.to_numeric(
                km.str.extract(r"(\d+(?:\.\d+)?)", expand=False),
                errors="coerce"
            )
        else:
            out["commute_distance_km"] = pd.NA

        out["location_key"] = pd.Series([pd.NA] * len(out), dtype="Int64")

        # only hard requirement left: submission_id must exist
        out = out.dropna(subset=["submission_id"])
        out["submission_id"] = out["submission_id"].astype(int)

        print(f"    date fallback (missing): {missing_before}")
        print(f"    date fallback (invalid FK): {invalid_count}")
        print(f"    output rows: {len(out)}")

        all_out.append(out[[
            "date_key",
            "submission_id",
            "student_email",
            "transport_mode_key",
            "location_key",
            "commute_distance_km"
        ]])

    final_df = pd.concat(all_out, ignore_index=True)

    # if duplicates in source by same PK, keep last to avoid PK violation
    final_df = final_df.drop_duplicates(subset=["date_key", "submission_id"], keep="last")

    _upsert_replace_by_keys(
        engine=engine,
        table_name="FactStudentMobility",
        df=final_df,
        key_cols=["date_key", "submission_id"]
    )
