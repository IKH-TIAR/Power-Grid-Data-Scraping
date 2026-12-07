# Power Grid Data Pipeline

A daily ETL pipeline that scrapes hourly electricity generation data from the
[Power Grid Company of Bangladesh (PGCB)](https://erp.powergrid.gov.bd/web/generations/view_generations),
cleans it, runs data quality checks, and loads it into PostgreSQL. It is
orchestrated with Apache Airflow and runs in Docker.

The data covers national generation and its breakdown by source (gas, liquid
fuel, coal, hydro, solar, wind, nuclear) plus imports from India and Nepal,
going back to 2015.

## Architecture

```
PGCB website ──► Extract ──► Transform ──► Quality checks ──► Load ──► PostgreSQL
                 (scrape)    (clean)       (valid/rejected)   (upsert)
                    └────────────── Airflow runs this daily ──────────────┘
```

| Step | File | What it does |
|---|---|---|
| Extract | `pipeline/extract.py` | Scrapes pages with retries and backoff, validates the table header, saves raw rows to `data/raw/` |
| Transform | `pipeline/transform.py` | Builds a timezone-aware timestamp, converts numbers, removes duplicates |
| Quality | `pipeline/quality.py` | Sends bad rows to a rejected table, fails the run if the batch looks wrong |
| Load | `pipeline/load.py` | Upserts into Postgres, so re-running never creates duplicates |
| Orchestration | `dags/power_grid_dag.py` | Airflow DAG that runs the four steps daily |

## Tech stack

Python, pandas, BeautifulSoup, PostgreSQL, Apache Airflow 3, Docker Compose

## Key design decisions

**Incremental loading with a watermark.** The daily run reads the latest
`reading_time` already in the database and only scrapes pages until it reaches
older data, instead of re-scraping all ~2,000 pages. It re-scrapes a 2-day
overlap to pick up any corrected values.

**Idempotent loads.** `reading_time` is the primary key and rows are written
with `INSERT ... ON CONFLICT DO UPDATE`. Running the pipeline twice gives the
same result.

**Data quality checks.** Row-level problems (invalid timestamp, missing or
out-of-range generation) go to a `rejected_readings` dead-letter table with a
reason, so one bad row doesn't block the load. Batch-level problems (no valid
rows, duplicate timestamps, more than 10% rejected) fail the run, because they
usually mean something changed upstream.

**Raw data is kept.** Scraped rows are saved unchanged before cleaning, so the
data can be reprocessed if the cleaning logic changes.

**Tasks pass file paths, not data.** Airflow's XCom is meant for small values,
so each task writes a file and passes its path to the next one.

**Backfill in resumable chunks.** `backfill.py` loads the full history 100 pages
at a time. If it stops, it can continue with `--start-page`.

## Data cleaning notes

- The site writes midnight as `24:00:00` of the previous day. This is converted
  to `00:00:00` of the next day.
- Timestamps are stored as `TIMESTAMPTZ` in the `Asia/Dhaka` timezone.
- Empty cells become `NULL`, and duplicate timestamps keep the latest scrape.

## Project structure

```
├── dags/power_grid_dag.py   Airflow DAG
├── pipeline/
│   ├── config.py            data folder and database URL
│   ├── extract.py
│   ├── transform.py
│   ├── quality.py
│   ├── load.py
│   └── run.py               run the pipeline once without Airflow
├── sql/                     table definitions
├── backfill.py              one-time load of the full history
├── notebooks/               original exploration notebook
└── docker-compose.yml       Postgres + Airflow
```

## How to run

Start Postgres and Airflow:

```bash
docker compose up -d
```

Airflow UI: http://localhost:8080. Postgres is on `localhost:5433`
(user `pipeline`, password `pipeline`, database `warehouse`).

Load the full history once (about 45 minutes, with a 1-second delay between
requests to be polite to the server):

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python backfill.py
```

After that, the `power_grid_pipeline` DAG keeps the data up to date every day.
You can also run one incremental load without Airflow:

```bash
.venv/bin/python -m pipeline.run
```

## Example queries

Peak generation per year:

```sql
SELECT date_trunc('year', reading_time)::date AS year,
       max(generation_mw) AS peak_mw
FROM power_readings
GROUP BY 1
ORDER BY 1;
```

Share of each fuel in total generation per year:

```sql
SELECT date_trunc('year', reading_time)::date AS year,
       round(100 * sum(gas_mw) / sum(generation_mw), 1)   AS gas_pct,
       round(100 * sum(coal_mw) / sum(generation_mw), 1)  AS coal_pct,
       round(100 * sum(liquid_fuel_mw) / sum(generation_mw), 1) AS liquid_fuel_pct,
       round(100 * sum(solar_mw) / sum(generation_mw), 1) AS solar_pct
FROM power_readings
GROUP BY 1
ORDER BY 1;
```

Average share of imports from India per month:

```sql
SELECT date_trunc('month', reading_time)::date AS month,
       round(100 * avg((coalesce(india_bheramara_mw, 0)
                      + coalesce(india_tripura_mw, 0)
                      + coalesce(india_adani_mw, 0)) / generation_mw), 1) AS india_pct
FROM power_readings
GROUP BY 1
ORDER BY 1 DESC
LIMIT 12;
```

Busiest hour of the day on average:

```sql
SELECT extract(hour FROM reading_time) AS hour,
       round(avg(generation_mw)) AS avg_mw
FROM power_readings
GROUP BY 1
ORDER BY 2 DESC
LIMIT 5;
```

Rejected rows and why:

```sql
SELECT reason, count(*) FROM rejected_readings GROUP BY reason;
```

## Notes

- The site's SSL certificate chain is incomplete, so requests use
  `verify=False`.
- The site's table layout has changed over time (Demand and Loadshed columns
  were removed, Nuclear was added). The extractor checks the header and fails
  loudly if the layout changes again.
