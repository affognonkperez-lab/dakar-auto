# Senegal Cars Data App

Data Collection — Final exam project (AIMS Senegal, 2026)
Author: Joel J. Bocovo

A Streamlit application that collects, cleans, stores and visualizes car listings
from two Senegalese websites:

| Source | Pages | Variables |
|---|---|---|
| [Dakar-Auto](https://dakar-auto.com/senegal/voitures-4?&page=1) | 1 → last page (2780) | brand, model, year, condition, price, mileage, transmission, fuel, owner, image URL, category |
| [Gaaraas](https://www.gaaraas.com/fr/users/dakar-auto?page=1) | 1 → 100 (stops when a page is empty) | brand, model, year, price, mileage, gearbox, region |

## Features

1. **Scrape data** on several pages (requests + BeautifulSoup), clean it and save it in the database.
2. **Download the raw data** collected with the no-code **Web Scraper** Chrome extension.
3. **Dashboard** of the clean data (filters, key numbers, charts, data table).
4. **Evaluation forms**: [KoboToolbox](https://ee.kobotoolbox.org/x/VPKhaPDx) and
   [Google Forms](https://docs.google.com/forms/d/e/1FAIpQLSeedE6laMbCsejiaEivd7thrkHQaBeNt8-FDc1l2uTIlC2Gwg/viewform).

## Project structure

```
app.py               Streamlit application (5 pages)
scraper.py           Live scraping of several pages
cleaning.py          Cleaning functions (one per source)
database.py          SQLite database: tables dakar_auto and gaaraas
build_database.py    Cleans the Web Scraper files and fills the database
data/
  raw_webscraper/    Raw data exported with Web Scraper (not cleaned)
  clean/             Clean CSV files
  cars.db            SQLite database
```

## Cleaning steps

- Remove duplicate listings (same reference).
- Split the title into **brand**, **model** and **year** (two-word brands such as *Land Rover* are handled).
- Convert price and mileage to numbers (`"5 500 000 F CFA"` → `5500000`); `NC` → missing.
- Remove the word *Par* from the owner, the tabs in the category, the empty-car logo in the image URL,
  and complete the relative image links.
- Set unrealistic values to missing (year outside 1950–2027, price < 100 000 FCFA, mileage ≤ 0 or > 1 000 000 km).

## Database

SQLite file `data/cars.db`, one table per source. Each row has a `source` column:
`web_scraper` (initial data) or `app_scraper` (data scraped from the app).

## Run locally

```bash
pip install -r requirements.txt
python build_database.py   # only to rebuild the database
streamlit run app.py
```
