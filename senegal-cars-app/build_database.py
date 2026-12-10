"""
build_database.py
-----------------
Run once:  python build_database.py
1. Reads the raw data exported with Web Scraper (data/raw_webscraper/)
2. Cleans it (cleaning.py)
3. Saves the clean CSV files (data/clean/)
4. Fills the SQLite database (data/cars.db)
"""
from pathlib import Path
import pandas as pd

from cleaning import clean_dakar_auto, clean_gaaraas
import database

DATA = Path(__file__).parent / "data"

SOURCES = {
    "dakar_auto": (DATA / "raw_webscraper" / "dakar_auto_webscraper.csv", clean_dakar_auto),
    "gaaraas": (DATA / "raw_webscraper" / "gaaraas_webscraper.csv", clean_gaaraas),
}

if __name__ == "__main__":
    for table, (raw_file, clean_function) in SOURCES.items():
        raw = pd.read_csv(raw_file, encoding="utf-8-sig")
        clean = clean_function(raw)
        clean.to_csv(DATA / "clean" / f"{table}_clean.csv", index=False)
        n = database.save(clean, table, source="web_scraper", replace=True)
        print(f"{table}: {len(raw)} raw rows -> {n} clean rows saved in cars.db")
