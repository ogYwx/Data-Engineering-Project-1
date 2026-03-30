import glob
import os
import pandas as pd
from sqlalchemy import text

def fill_DimTrainstation(engine):
    """Vul DimTrainstation met unieke NMBS-stations die een Blue-bike locatie binnen 500m hebben."""

    # alles in lowercase
    def normalize_columns(df):
        df = df.copy()
        df.columns = [str(c).strip().lower() for c in df.columns]
        return df

    def pick_col(df, candidates):
        for col in candidates:
            if col in df.columns:
                return col
        return None

    def clean_text(value):
        if pd.isna(value):
            return None
        value = str(value).strip()
        return value if value and value.lower() not in {"nan", "none", "null"} else None


    bluebike_nmbs_files = glob.glob("data/bluebike_nmbs_500m_*.csv")
    nmbs_files = glob.glob("data/nmbs_stations_*.csv")

    if not bluebike_nmbs_files or not nmbs_files:
        print("Geen geldig bestand gevonden...")
        return

    link_file = max(bluebike_nmbs_files, key=os.path.getctime)
    station_file = max(nmbs_files, key=os.path.getctime)

    df_link = normalize_columns(pd.read_csv(link_file))
    df_station = normalize_columns(pd.read_csv(station_file))

    link_station_id_col = pick_col(df_link, ["station_id"])
    link_station_name_col = pick_col(df_link, ["station_naam", "station_name", "name"])

    station_id_col = pick_col(df_station, ["id", "station_id"])
    station_name_col = pick_col(df_station, ["name", "station_name", "station_naam", "stop_name"])
    lat_col = pick_col(df_station, ["latitude", "lat", "stop_lat"])
    lon_col = pick_col(df_station, ["longitude", "lon", "lng", "stop_lon"])

    # controleren of alle benodigde kolommen gevonden zijn, anders stoppen met deze functie om fouten te voorkomen
    required = [link_station_id_col, link_station_name_col, station_id_col, station_name_col, lat_col, lon_col]
    if any(col is None for col in required):
        return

    df_link[link_station_id_col] = df_link[link_station_id_col].astype(str).str.strip()
    df_station[station_id_col] = df_station[station_id_col].astype(str).str.strip()

    # temp lookup table
    link_lookup = (
        df_link[[link_station_id_col, link_station_name_col]]
        .dropna()
        .drop_duplicates()
        .rename(columns={
            link_station_id_col: "station_id",
            link_station_name_col: "trainstation_name"
        })
    )

    # behoud enkel stations die in de link file staan, want we willen enkel stations met een blue bike locatie in de buurt
    df = df_station[df_station[station_id_col].isin(link_lookup["station_id"])].copy()
    df["station_id"] = df[station_id_col].astype(str).str.strip()
    df = df.merge(link_lookup, on="station_id", how="left")

    df["trainstation_name"] = df["trainstation_name"].combine_first(df[station_name_col].apply(clean_text))
    df["latitude"] = pd.to_numeric(df[lat_col], errors="coerce").round(6)
    df["longitude"] = pd.to_numeric(df[lon_col], errors="coerce").round(6)

    # Load DimLocation with all its location data
    with engine.connect() as conn:
        dim_loc = pd.read_sql_query(text("SELECT * FROM DimLocation"), conn)

    
    dim_loc = normalize_columns(dim_loc)
    loc_lat = pick_col(dim_loc, ["latitude", "lat"])
    loc_lon = pick_col(dim_loc, ["longitude", "lon", "lng"])
    loc_muni = pick_col(dim_loc, ["municipality", "gemeente"])
    loc_prov = pick_col(dim_loc, ["province", "provincie"])

    if not all([loc_lat, loc_lon, loc_muni, loc_prov]):
        print(f"DimLocation kolommen niet gevonden: {list(dim_loc.columns)}")
        return


    dim_loc["_lat"] = pd.to_numeric(dim_loc[loc_lat], errors="coerce")
    dim_loc["_lon"] = pd.to_numeric(dim_loc[loc_lon], errors="coerce")
    dim_loc["_muni"] = dim_loc[loc_muni].apply(clean_text)
    dim_loc["_prov"] = dim_loc[loc_prov].apply(clean_text)
    dim_loc = dim_loc.dropna(subset=["_lat", "_lon", "_prov"]).reset_index(drop=True)

    # For each train station find nearest DimLocation
    def nearest_location(row):
        if pd.isna(row["latitude"]) or pd.isna(row["longitude"]) or dim_loc.empty:
            return pd.Series([None, None])

    # bereken de afstand en vergelijk met alle locaties uit DimLocation en pak dichtsbijzijnde
        d = (dim_loc["_lat"] - row["latitude"]) ** 2 + (dim_loc["_lon"] - row["longitude"]) ** 2
        nearest = dim_loc.loc[d.idxmin()]
        return pd.Series([nearest["_muni"], nearest["_prov"]])

    # voeg gemeente en provincie toe aan de stations via de nearest_location functie
    df[["municipality", "province"]] = df.apply(nearest_location, axis=1)

    # verwijder dupes of NaN en sorteer naam op alfabet
    df = df.dropna(subset=["trainstation_name", "latitude", "longitude"])
    df = df[df["trainstation_name"].str.strip() != ""]
    df = df.drop_duplicates(subset=["latitude", "longitude"])
    df = df.drop_duplicates(subset=["trainstation_name"])
    df = df.sort_values("trainstation_name").reset_index(drop=True)

    # auto increment
    df["trainstation_key"] = range(1, len(df) + 1)

    df_final = df[
    [
        "station_id",
        "trainstation_name",
        "latitude",
        "longitude",
        "municipality",
        "province",
    ]
        ].copy()

    # Rename
    df_final = df_final.rename(columns={"station_id": "trainstation_id"})

    # Add zipcode column 
    df_final["zipcode"] = None

    print(df_final["province"].value_counts(dropna=False))
    
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM DimTrainstation"))

    # tabel vullen
    df_final.to_sql("DimTrainstation", engine, if_exists="append", index=False)
