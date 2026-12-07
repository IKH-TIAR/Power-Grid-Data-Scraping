import argparse

from pipeline.extract import save_raw, scrape
from pipeline.load import load_file
from pipeline.transform import transform_file


def main():
    parser = argparse.ArgumentParser(description="Run the pipeline without Airflow")
    parser.add_argument("--pages", type=int, default=1, help="number of pages from newest")
    args = parser.parse_args()

    raw_path = save_raw(scrape(1, args.pages))
    print(f"raw: {raw_path}")

    clean_path = transform_file(raw_path)
    print(f"clean: {clean_path}")

    count = load_file(clean_path)
    print(f"loaded {count} rows")


if __name__ == "__main__":
    main()
