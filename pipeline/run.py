from pipeline.extract import save_raw, scrape_since
from pipeline.load import get_watermark, load_file, load_rejected
from pipeline.quality import run_checks
from pipeline.transform import transform_file


def process(raw_path):
    valid_path, rejected_path = run_checks(transform_file(raw_path))
    rejected = load_rejected(rejected_path)
    loaded = load_file(valid_path)
    print(f"{raw_path}: loaded {loaded} rows, rejected {rejected} rows")


def main():
    watermark = get_watermark()
    print(f"watermark: {watermark}")
    process(save_raw(scrape_since(watermark)))


if __name__ == "__main__":
    main()
