import json

import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

from pipeline.config import DATABASE_URL
from pipeline.transform import OUTPUT_COLUMNS


def execute(sql, rows):
    if not rows:
        return 0
    conn = psycopg2.connect(DATABASE_URL)
    try:
        with conn, conn.cursor() as cur:
            execute_values(cur, sql, rows)
    finally:
        conn.close()
    return len(rows)


def get_watermark():
    conn = psycopg2.connect(DATABASE_URL)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT max(reading_time) FROM power_readings")
            return cur.fetchone()[0]
    finally:
        conn.close()


def upsert_sql():
    columns = ", ".join(OUTPUT_COLUMNS)
    updates = ", ".join(f"{c} = EXCLUDED.{c}" for c in OUTPUT_COLUMNS[1:])
    return f"""
        INSERT INTO power_readings ({columns}) VALUES %s
        ON CONFLICT (reading_time) DO UPDATE
        SET {updates}, loaded_at = now()
    """


def load_file(valid_path):
    df = pd.read_csv(valid_path)
    df = df.astype(object).where(df.notna(), None)
    rows = list(df[OUTPUT_COLUMNS].itertuples(index=False, name=None))
    return execute(upsert_sql(), rows)


def load_rejected(rejected_path):
    df = pd.read_csv(rejected_path, dtype=str, keep_default_na=False)
    rows = [
        (json.dumps(row.drop("reason").to_dict()), row["reason"])
        for _, row in df.iterrows()
    ]
    sql = """
        INSERT INTO rejected_readings (raw_data, reason) VALUES %s
        ON CONFLICT DO NOTHING
    """
    return execute(sql, rows)
