import csv
import re
import time
from datetime import datetime, timedelta

import requests
import urllib3
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from pipeline.config import DATA_DIR

# The site's SSL certificate chain is incomplete, so verification fails
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

URL = "https://erp.powergrid.gov.bd/web/generations/view_generations"
RAW_DIR = DATA_DIR / "raw"

EXPECTED_HEADER = [
    "Date", "Time", "Generation(MW)", "Gas", "Liquid Fuel", "Coal", "Hydro",
    "Solar", "Wind", "Nuclear", "India", "Nepal", "Remarks",
]

COLUMNS = [
    "date", "time", "generation_mw", "gas_mw", "liquid_fuel_mw", "coal_mw",
    "hydro_mw", "solar_mw", "wind_mw", "nuclear_mw", "india_bheramara_mw",
    "india_tripura_mw", "india_adani_mw", "nepal_mw", "remarks",
]


def make_session():
    retry = Retry(total=5, backoff_factor=2, status_forcelist=[429, 500, 502, 503, 504])
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.headers["User-Agent"] = "Mozilla/5.0 (power-grid-pipeline)"
    return session


def fetch_page(session, page):
    response = session.get(URL, params={"page": page}, verify=False, timeout=30)
    response.raise_for_status()
    return response.text


def parse_page(html):
    table = BeautifulSoup(html, "html.parser").find("table")
    if table is None:
        raise ValueError("No table found on page")

    rows = table.find_all("tr")
    header = [th.get_text(strip=True) for th in rows[0].find_all("th")]
    if header != EXPECTED_HEADER:
        raise ValueError(f"Table layout changed: {header}")

    data = []
    for row in rows[2:]:
        cells = [td.get_text(strip=True) for td in row.find_all("td")]
        if len(cells) == len(COLUMNS):
            data.append(cells)
    return data


def get_total_pages(html):
    pages = re.findall(r"[?&]page=(\d+)", html)
    return max(int(p) for p in pages) if pages else 1


def scrape(first_page, last_page, delay=1.0):
    session = make_session()
    rows = []
    for page in range(first_page, last_page + 1):
        rows.extend(parse_page(fetch_page(session, page)))
        print(f"page {page}/{last_page}: {len(rows)} rows so far")
        time.sleep(delay)
    return rows


def oldest_date(rows):
    dates = []
    for row in rows:
        try:
            dates.append(datetime.strptime(row[0], "%d-%m-%Y").date())
        except ValueError:
            pass
    return min(dates) if dates else None


def scrape_since(watermark, overlap_days=2, max_pages=50, delay=1.0):
    # Re-scrape a few days before the watermark to pick up corrected values
    stop_date = (watermark - timedelta(days=overlap_days)).date() if watermark else None
    session = make_session()
    rows = []
    for page in range(1, max_pages + 1):
        page_rows = parse_page(fetch_page(session, page))
        rows.extend(page_rows)
        print(f"page {page}: {len(rows)} rows so far")

        oldest = oldest_date(page_rows)
        if not page_rows or (stop_date and oldest and oldest < stop_date):
            break
        time.sleep(delay)
    return rows


def save_raw(rows, name=None):
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    name = name or datetime.now().strftime("%Y%m%d_%H%M%S")
    path = RAW_DIR / f"{name}.csv"
    scraped_at = datetime.now().isoformat(timespec="seconds")
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(COLUMNS + ["scraped_at"])
        for row in rows:
            writer.writerow(row + [scraped_at])
    return str(path)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Scrape PGCB generation data")
    parser.add_argument("--pages", type=int, default=1, help="number of pages from newest")
    args = parser.parse_args()

    path = save_raw(scrape(1, args.pages))
    print(f"saved {path}")
