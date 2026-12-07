import argparse

from pipeline.extract import save_raw, scrape
from pipeline.load import load_file, load_rejected
from pipeline.quality import run_checks
from pipeline.transform import transform_file


def main():
    parser = argparse.ArgumentParser(description="Run the pipeline without Airflow")
    parser.add_argument("--pages", type=int, default=1, help="number of pages from newest")
    args = parser.parse_args()

    raw_path = save_raw(scrape(1, args.pages))
    print(f"raw: {raw_path}")

    clean_path = transform_file(raw_path)
    print(f"clean: {clean_path}")

    valid_path, rejected_path = run_checks(clean_path)
    print(f"rejected {load_rejected(rejected_path)} rows")
    print(f"loaded {load_file(valid_path)} rows")


if __name__ == "__main__":
    main()
