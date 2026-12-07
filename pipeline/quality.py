from pathlib import Path

import pandas as pd

from pipeline.config import DATA_DIR

VALID_DIR = DATA_DIR / "valid"
REJECTED_DIR = DATA_DIR / "rejected"

MAX_GENERATION_MW = 30000
MAX_REJECTED_RATIO = 0.1


class DataQualityError(Exception):
    pass


def check_rows(df):
    reason = pd.Series(None, index=df.index, dtype=object)
    reason[df["generation_mw"].isna()] = "missing generation"
    out_of_range = (df["generation_mw"] <= 0) | (df["generation_mw"] > MAX_GENERATION_MW)
    reason[out_of_range] = "generation out of range"
    reason[df["reading_time"].isna()] = "invalid timestamp"

    bad = reason.notna()
    return df[~bad], df[bad].assign(reason=reason[bad])


def check_batch(valid, rejected):
    total = len(valid) + len(rejected)
    if valid.empty:
        raise DataQualityError("No valid rows")
    if valid["reading_time"].duplicated().any():
        raise DataQualityError("Duplicate timestamps in valid rows")
    if len(rejected) / total > MAX_REJECTED_RATIO:
        raise DataQualityError(f"Too many rejected rows: {len(rejected)} of {total}")


def run_checks(clean_path):
    df = pd.read_csv(clean_path, dtype={"date": str, "time": str})
    valid, rejected = check_rows(df)

    name = Path(clean_path).name
    VALID_DIR.mkdir(parents=True, exist_ok=True)
    REJECTED_DIR.mkdir(parents=True, exist_ok=True)
    valid_path, rejected_path = VALID_DIR / name, REJECTED_DIR / name
    valid.to_csv(valid_path, index=False)
    rejected.to_csv(rejected_path, index=False)

    check_batch(valid, rejected)
    return str(valid_path), str(rejected_path)
