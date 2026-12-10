"""
scraper.py
----------
Live scraping used inside the Streamlit app (requests + BeautifulSoup).
Each function returns the RAW data with the same columns as the
Web Scraper export, so the same cleaning functions can be used.
"""
import re
import time
import requests
import pandas as pd
from bs4 import BeautifulSoup

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                         "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"}

DAKAR_AUTO_PAGE = "https://dakar-auto.com/senegal/voitures-4?&page={}"
GAARAAS_PAGE = "https://www.gaaraas.com/fr/users/dakar-auto?page={}"

TRANSMISSIONS = ["Manuelle", "Automatique"]
CATEGORIES = {"4x4s-and-suv": "4x4s & SUV", "berlines-and-breaks": "Berlines & breaks",
              "citadines": "Citadines", "coupes-and-cabriolets": "Coupés & cabriolets",
              "pick-ups": "Pick-ups", "camion-and-bus": "Camion & Bus"}
FUELS = ["Diesel", "Essence", "Hybrides rechargeables", "Hybrides", "Electrique", "GPL"]


def get_soup(url):
    response = requests.get(url, headers=HEADERS, timeout=30)
    response.raise_for_status()
    return BeautifulSoup(response.text, "html.parser")


def text_of(element):
    return element.get_text(" ", strip=True) if element else None


# ======================================================== Dakar-Auto
def scrape_dakar_auto_page(page):
    url = DAKAR_AUTO_PAGE.format(page)
    soup = get_soup(url)
    cards = soup.select("div[class*='listings-cards__list-item']")
    rows = []
    for card in cards:
        title = text_of(card.select_one("[class*='listing-card__header__title']"))
        price = text_of(card.select_one("[class*='listing-card__price'], [class*='listing-card__header__price']"))

        # Category and condition tags (e.g. '4x4s & SUV' + 'Occasion')
        tags = card.select_one("[class*='listing-card__header__tags']")
        category_condition = text_of(tags)
        condition = None
        if category_condition:
            for word in ["Occasion", "Neuf"]:
                if word in category_condition:
                    condition = word

        # Attribute list: reference, mileage, transmission, fuel
        reference = mileage = transmission = fuel = None
        for item in card.select("li[class*='listing-card__attribute']"):
            value = text_of(item)
            if not value:
                continue
            if value.startswith("Ref"):
                reference = value
            elif "km" in value.lower():
                mileage = value
            elif value in TRANSMISSIONS:
                transmission = value
            elif any(value.startswith(f) for f in FUELS):
                fuel = value

        # Backup: read category and condition in the listing link
        # e.g. /senegal/voitures/occasion/4x4s-and-suv/hyundai/tuckson/annonce-140022
        link = card.select_one("a[href*='/annonce-']")
        if link:
            parts = link.get("href", "").split("/")
            if "voitures" in parts:
                i = parts.index("voitures")
                if not condition and len(parts) > i + 1:
                    condition = {"occasion": "Occasion", "neuf": "Neuf"}.get(parts[i + 1])
                if not category_condition and len(parts) > i + 2:
                    slug = parts[i + 2]
                    category_condition = CATEGORIES.get(
                        slug, slug.replace("-and-", " & ").replace("-", " ").capitalize())
            if not title:
                title = text_of(link)

        owner = text_of(card.select_one("[class*='time-author'] a"))
        img = card.select_one("img")
        img_src = (img.get("src") or img.get("data-src")) if img else None

        rows.append({
            "web_scraper_start_url": url,
            "category_condition": category_condition,
            "condition": condition,
            "title": title,
            "price": price,
            "reference": reference,
            "mileage": mileage,
            "transmission": transmission,
            "fuel": fuel,
            "owner": f"Par {owner}" if owner else None,
            "img_link-src": img_src,
        })
    return rows


# ======================================================== Gaaraas
def scrape_gaaraas_page(page):
    url = GAARAAS_PAGE.format(page)
    soup = get_soup(url)
    rows = []
    seen = set()
    # Each listing has a link to '/vehicle_listings/...'
    for link in soup.select("a[href*='vehicle_listings']"):
        href = link.get("href")
        if href in seen:
            continue
        # Go up until the block that contains the whole card (with the price)
        card = link
        for _ in range(6):
            if card.parent is None:
                break
            card = card.parent
            if "CFA" in card.get_text():
                break
        text = card.get_text(" ", strip=True)
        title_match = re.search(r"((?:19|20)\d{2})\s+([^,\n]+?)(?:,\s*([A-ZÀ-Ü][\w\-éèô ]+))?(?=\s+(?:Noir|Blanc|Gris|Bleu|Rouge|Vert|Beige|Marron|Argent|Jaune|Orange|CFA|N/A)|$)", text)
        if not title_match:
            continue
        seen.add(href)
        price = re.search(r"CFA\s*([\d\s  ]+)", text)
        mileage = re.search(r"([\d\s  ]+)\s*km", text, re.IGNORECASE)
        gearbox = re.search(r"(Manuelle|Automatique)", text)
        rows.append({
            "web_scraper_start_url": url,
            "title": f"{title_match.group(1)} {title_match.group(2).strip()}",
            "price": price.group(1).strip() if price else None,
            "mileage": mileage.group(1).strip() + " km" if mileage else None,
            "gearbox": gearbox.group(1) if gearbox else None,
            "region": (title_match.group(3) or "").strip() or None,
        })
    return rows


# ======================================================== several pages
SCRAPERS = {"dakar_auto": scrape_dakar_auto_page, "gaaraas": scrape_gaaraas_page}


def scrape_pages(source, first_page, last_page, progress=None, pause=1.0):
    """Scrape pages first_page..last_page. Stops when a page is empty."""
    scrape_one = SCRAPERS[source]
    all_rows = []
    pages = list(range(first_page, last_page + 1))
    for i, page in enumerate(pages, start=1):
        try:
            rows = scrape_one(page)
        except requests.RequestException as error:
            if progress:
                progress(i / len(pages), f"Page {page}: error ({error})")
            continue
        if not rows:  # no more listings
            if progress:
                progress(1.0, f"Page {page} is empty: stop.")
            break
        all_rows.extend(rows)
        if progress:
            progress(i / len(pages), f"Page {page}: {len(rows)} listings")
        time.sleep(pause)
    return pd.DataFrame(all_rows)
