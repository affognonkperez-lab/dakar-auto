"""
cleaning.py
-----------
Functions that clean the raw data of the two sources.
The same functions are used:
  - on the raw files exported by Web Scraper (build_database.py)
  - on the data scraped live inside the Streamlit app (scraper.py)
"""
import re
import numpy as np
import pandas as pd

DAKAR_AUTO_URL = "https://dakar-auto.com"

# Brands written with two words in the titles
TWO_WORD_BRANDS = ["Land Rover", "Alfa Romeo", "Aston Martin", "Mercedes Benz",
                   "Great Wall", "Rolls Royce", "Range Rover"]


# ---------------------------------------------------------------- helpers
def as_text(series):
    """Always give a text column (works even if the column is empty)."""
    return series.astype("string")


def column(df, name):
    """Return the column, or an empty column if it does not exist."""
    return df[name] if name in df.columns else pd.Series(np.nan, index=df.index)


def to_number(value):
    """'5 500 000 F CFA' -> 5500000.0 ; 'NC' or empty -> NaN"""
    if pd.isna(value):
        return np.nan
    digits = re.sub(r"[^\d]", "", str(value))
    return float(digits) if digits else np.nan


def clean_text(value):
    """Remove tabs, line breaks and double spaces."""
    if pd.isna(value):
        return np.nan
    text = re.sub(r"\s+", " ", str(value)).strip()
    return text if text else np.nan


def valid_year(year):
    """Keep only realistic years (1950 to 2027)."""
    if pd.isna(year):
        return np.nan
    year = int(year)
    return year if 1950 <= year <= 2027 else np.nan


def split_brand_model(text):
    """'Land Rover Defender' -> ('Land Rover', 'Defender')"""
    text = clean_text(text)
    if pd.isna(text):
        return np.nan, np.nan
    text = text.replace("‒", "-").replace("–", "-")
    for brand in TWO_WORD_BRANDS:
        if text.lower().replace("-", " ").startswith(brand.lower()):
            model = text[len(brand):].strip(" -")
            return brand, (model if model else np.nan)
    parts = text.split(" ", 1)
    brand = parts[0]
    model = parts[1] if len(parts) > 1 else np.nan
    # 'peugeot-2008' -> '2008' (model sometimes repeats the brand)
    if isinstance(model, str) and model.lower().startswith(brand.lower() + "-"):
        model = model[len(brand) + 1:]
    return brand, model


def title_case_brand(brand):
    if pd.isna(brand):
        return np.nan
    if brand.upper() in ["BMW", "KIA", "MG", "GMC"]:
        return brand.upper()
    brand = " ".join(w.capitalize() for w in brand.replace("-", " ").split())
    return "Mercedes" if brand == "Mercedes Benz" else brand


def clean_model(model):
    """'santafee' -> 'Santafee' (first letter in capital)"""
    model = clean_text(model)
    if pd.isna(model):
        return np.nan
    return model[0].upper() + model[1:]


# ---------------------------------------------------------------- Dakar-Auto
def clean_dakar_auto(raw: pd.DataFrame) -> pd.DataFrame:
    """
    Raw columns (Web Scraper / app scraper):
    category_condition, condition, title, price, reference, mileage,
    transmission, fuel, owner, img_link-src
    """
    df = raw.copy()

    # 1. Remove duplicates (same listing reference = same car)
    if "reference" in df.columns:
        df = df.drop_duplicates(subset="reference")

    # 2. Title = 'Brand Model Year'
    title = as_text(column(df, "title").apply(clean_text))
    year = title.str.extract(r"(\d{4})$")[0]
    title_without_year = title.str.replace(r"\s*\d+$", "", regex=True)
    brand_model = title_without_year.apply(split_brand_model)

    out = pd.DataFrame(index=df.index)
    out["marque"] = brand_model.apply(lambda t: t[0]).apply(title_case_brand)
    out["modele"] = brand_model.apply(lambda t: t[1]).apply(clean_model)
    out["annee"] = pd.to_numeric(year, errors="coerce").apply(valid_year)
    out["etat"] = column(df, "condition").apply(clean_text)
    out["prix"] = column(df, "price").apply(to_number)
    out["kilometrage"] = column(df, "mileage").apply(to_number)
    out["boite_vitesse"] = column(df, "transmission").apply(clean_text)
    out["carburant"] = column(df, "fuel").apply(clean_text)
    out["proprietaire"] = (as_text(column(df, "owner").apply(clean_text))
                           .str.replace(r"^Par\s+", "", regex=True))

    # 3. Image: complete the relative link, remove the empty logo
    img = column(df, "img_link-src").apply(clean_text)
    img = img.where(~as_text(img).fillna("").str.contains("empty_car_logo"), np.nan)
    out["image_url"] = img.apply(
        lambda x: x if pd.isna(x) or str(x).startswith("http") else DAKAR_AUTO_URL + x)

    # 4. Category: 'Berlines & breaks\t\t\tOccasion' -> 'Berlines & breaks'
    category = as_text(column(df, "category_condition").apply(clean_text))
    out["categorie"] = category.str.replace(r"\s*(Occasion|Neuf)$", "", regex=True)

    # 5. Unrealistic values -> NaN
    out.loc[out["prix"] < 100_000, "prix"] = np.nan
    out.loc[(out["kilometrage"] <= 0) | (out["kilometrage"] > 1_000_000), "kilometrage"] = np.nan

    out = out.astype(object).where(out.notna(), None)
    out["annee"] = pd.to_numeric(out["annee"]).astype("Int64")
    for col in ["prix", "kilometrage"]:
        out[col] = pd.to_numeric(out[col], errors="coerce")
    return out.reset_index(drop=True)


# ---------------------------------------------------------------- Gaaraas
def clean_gaaraas(raw: pd.DataFrame) -> pd.DataFrame:
    """
    Raw columns (Web Scraper / app scraper):
    title ('2008 Citroen C3'), price, mileage, gearbox, region
    """
    df = raw.copy()
    title = as_text(column(df, "title").apply(clean_text))
    year = title.str.extract(r"^(\d{4})")[0]
    brand_model = title.str.replace(r"^\d{4}\s*", "", regex=True).apply(split_brand_model)

    out = pd.DataFrame(index=df.index)
    out["marque"] = brand_model.apply(lambda t: t[0]).apply(title_case_brand)
    out["modele"] = brand_model.apply(lambda t: t[1]).apply(clean_model)
    out["annee"] = pd.to_numeric(year, errors="coerce").apply(valid_year)
    out["prix"] = column(df, "price").apply(to_number)
    out["kilometrage"] = column(df, "mileage").apply(to_number)
    out["boite_vitesse"] = column(df, "gearbox").apply(clean_text)
    out["region"] = column(df, "region").apply(clean_text)

    out.loc[out["prix"] < 100_000, "prix"] = np.nan
    out.loc[(out["kilometrage"] <= 0) | (out["kilometrage"] > 1_000_000), "kilometrage"] = np.nan

    out = out.drop_duplicates()
    out = out.astype(object).where(out.notna(), None)
    out["annee"] = pd.to_numeric(out["annee"]).astype("Int64")
    for col in ["prix", "kilometrage"]:
        out[col] = pd.to_numeric(out[col], errors="coerce")
    return out.reset_index(drop=True)
