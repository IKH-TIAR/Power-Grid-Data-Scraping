import os

import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

from pipeline.transform import OUTPUT_COLUMNS

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://pipeline:pipeline@localhost:5433/warehouse"
)


def upsert_sql():
    columns = ", ".join(OUTPUT_COLUMNS)
    updates = ", ".join(f"{c} = EXCLUDED.{c}" for c in OUTPUT_COLUMNS[1:])
    return f"""
        INSERT INTO power_readings ({columns}) VALUES %s
        ON CONFLICT (reading_time) DO UPDATE
        SET {updates}, loaded_at = now()
    """


def load_file(clean_path):
    df = pd.read_csv(clean_path)
    df = df.astype(object).where(df.notna(), None)
    rows = list(df[OUTPUT_COLUMNS].itertuples(index=False, name=None))

    conn = psycopg2.connect(DATABASE_URL)
    try:
        with conn, conn.cursor() as cur:
            execute_values(cur, upsert_sql(), rows)
    finally:
        conn.close()
    return len(rows)
