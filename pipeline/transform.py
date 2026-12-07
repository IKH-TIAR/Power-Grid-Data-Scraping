from pathlib import Path

import pandas as pd

from pipeline.config import DATA_DIR

CLEAN_DIR = DATA_DIR / "clean"

NUMERIC_COLUMNS = [
    "generation_mw", "gas_mw", "liquid_fuel_mw", "coal_mw", "hydro_mw",
    "solar_mw", "wind_mw", "nuclear_mw", "india_bheramara_mw",
    "india_tripura_mw", "india_adani_mw", "nepal_mw",
]

OUTPUT_COLUMNS = ["reading_time"] + NUMERIC_COLUMNS + ["remarks"]


def parse_reading_time(date, time):
    # The site writes midnight as 24:00:00 of the previous day
    is_24 = time == "24:00:00"
    time = time.where(~is_24, "00:00:00")
    ts = pd.to_datetime(date + " " + time, format="%d-%m-%Y %H:%M:%S", errors="coerce")
    ts = ts + pd.to_timedelta(is_24.astype(int), unit="D")
    return ts.dt.tz_localize("Asia/Dhaka")


def transform(df):
    df = df.copy()
    df["reading_time"] = parse_reading_time(df["date"], df["time"])

    for col in NUMERIC_COLUMNS:
        df[col] = pd.to_numeric(df[col].str.replace(",", ""), errors="coerce")

    df["remarks"] = df["remarks"].replace("", None)

    df = df.sort_values("scraped_at")
    duplicate = df["reading_time"].notna() & df.duplicated("reading_time", keep="last")
    df = df[~duplicate]
    return df.sort_values("reading_time")[["date", "time"] + OUTPUT_COLUMNS]


def transform_file(raw_path):
    df = pd.read_csv(raw_path, dtype=str, keep_default_na=False)
    clean = transform(df)

    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    clean_path = CLEAN_DIR / Path(raw_path).name
    clean.to_csv(clean_path, index=False)
    return str(clean_path)
