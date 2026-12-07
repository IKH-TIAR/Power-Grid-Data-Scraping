from datetime import timedelta

import pendulum
from airflow.sdk import dag, task

PAGES_PER_RUN = 2


@dag(
    schedule="@daily",
    start_date=pendulum.datetime(2026, 12, 1, tz="Asia/Dhaka"),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 3, "retry_delay": timedelta(minutes=5)},
    tags=["power-grid"],
)
def power_grid_pipeline():

    @task
    def extract():
        from pipeline.extract import save_raw, scrape

        return save_raw(scrape(1, PAGES_PER_RUN))

    @task
    def transform(raw_path):
        from pipeline.transform import transform_file

        return transform_file(raw_path)

    @task(retries=0)
    def quality_check(clean_path):
        from pipeline.quality import run_checks

        valid_path, rejected_path = run_checks(clean_path)
        return {"valid": valid_path, "rejected": rejected_path}

    @task
    def load(paths):
        from pipeline.load import load_file, load_rejected

        rejected = load_rejected(paths["rejected"])
        loaded = load_file(paths["valid"])
        print(f"loaded {loaded} rows, rejected {rejected} rows")

    load(quality_check(transform(extract())))


power_grid_pipeline()
