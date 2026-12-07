import argparse

from pipeline.extract import fetch_page, get_total_pages, make_session, save_raw, scrape
from pipeline.run import process


def main():
    parser = argparse.ArgumentParser(description="One-time load of the full history")
    parser.add_argument("--start-page", type=int, default=1, help="resume from this page")
    parser.add_argument("--chunk", type=int, default=100, help="pages per batch")
    args = parser.parse_args()

    total = get_total_pages(fetch_page(make_session(), 1))
    print(f"total pages: {total}")

    for start in range(args.start_page, total + 1, args.chunk):
        end = min(start + args.chunk - 1, total)
        raw_path = save_raw(scrape(start, end), f"backfill_{start:04d}_{end:04d}")
        process(raw_path)


if __name__ == "__main__":
    main()
