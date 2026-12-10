"""
app.py — Senegal Cars Data App
Data Collection final project (AIMS Senegal)

Run locally:  streamlit run app.py
"""
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

import database
from cleaning import clean_dakar_auto, clean_gaaraas
from scraper import scrape_pages

# ------------------------------------------------------------------ settings
st.set_page_config(page_title="Senegal Cars Data App", page_icon="🚗", layout="wide")

DATA = Path(__file__).parent / "data"
RAW_FILES = {
    "dakar_auto": DATA / "raw_webscraper" / "dakar_auto_webscraper.csv",
    "gaaraas": DATA / "raw_webscraper" / "gaaraas_webscraper.csv",
}
SOURCE_NAMES = {"dakar_auto": "Dakar-Auto", "gaaraas": "Gaaraas"}
SOURCE_URLS = {
    "dakar_auto": "https://dakar-auto.com/senegal/voitures-4?&page=1",
    "gaaraas": "https://www.gaaraas.com/fr/users/dakar-auto?page=1",
}
CLEANERS = {"dakar_auto": clean_dakar_auto, "gaaraas": clean_gaaraas}

KOBO_URL = "https://ee.kobotoolbox.org/x/VPKhaPDx"
GOOGLE_FORM_URL = ("https://docs.google.com/forms/d/e/"
                   "1FAIpQLSeedE6laMbCsejiaEivd7thrkHQaBeNt8-FDc1l2uTIlC2Gwg/viewform")

COLOR = "#1f6f8b"
COLORS = ["#1f6f8b", "#e07a5f", "#81b29a", "#f2cc8f", "#3d405b", "#9c89b8"]


# ------------------------------------------------------------------ helpers
@st.cache_data
def load_raw(source):
    return pd.read_csv(RAW_FILES[source], encoding="utf-8-sig")


@st.cache_data
def load_clean(source, include_app_data):
    df = database.load(source)
    if not include_app_data:
        df = df[df["source"] == "web_scraper"]
    return df


def money(x):
    return "—" if pd.isna(x) else f"{x:,.0f} FCFA".replace(",", " ")


# ------------------------------------------------------------------ sidebar
st.sidebar.title("🚗 Senegal Cars")
page = st.sidebar.radio(
    "Menu",
    ["🏠 Home", "🕷️ Scrape data", "⬇️ Raw data (Web Scraper)", "📊 Dashboard", "📝 Evaluate the app"],
)
st.sidebar.markdown("---")
st.sidebar.caption("Data Collection — Final project\nAIMS Senegal, 2026")


# ================================================================== HOME
if page == "🏠 Home":
    st.title("Senegal Cars Data App")
    st.write(
        "This application collects, cleans, stores and visualizes car listings "
        "from two Senegalese websites: **Dakar-Auto** and **Gaaraas**."
    )
    c1, c2 = st.columns(2)
    c1.metric("Dakar-Auto listings in the database", f"{database.count('dakar_auto'):,}".replace(",", " "))
    c2.metric("Gaaraas listings in the database", f"{database.count('gaaraas'):,}".replace(",", " "))

    st.subheader("What you can do")
    st.markdown(
        """
- **Scrape data** — scrape one or several pages of a website, clean the data and save it in the SQL database.
- **Raw data (Web Scraper)** — download the raw, uncleaned data collected with the Web Scraper Chrome extension.
- **Dashboard** — explore the cleaned data with filters and charts.
- **Evaluate the app** — give your opinion with the Kobo or the Google Forms questionnaire.
        """
    )
    st.subheader("Data pipeline")
    st.markdown(
        "`Web Scraper / live scraper` → **raw data** → `cleaning.py` → **clean data** "
        "→ `SQLite database (cars.db)` → **dashboard**"
    )


# ================================================================== SCRAPER
elif page == "🕷️ Scrape data":
    st.title("🕷️ Scrape data on several pages")
    source = st.selectbox("Website", list(SOURCE_NAMES), format_func=SOURCE_NAMES.get)
    st.caption(f"Pages of the form: {SOURCE_URLS[source].replace('page=1', 'page=N')}")

    max_page = 2780 if source == "dakar_auto" else 100
    c1, c2 = st.columns(2)
    first = c1.number_input("First page", 1, max_page, 1)
    last = c2.number_input("Last page", 1, max_page, min(3, max_page))
    save_db = st.checkbox("Save the clean data in the SQL database", value=True)

    if st.button("Start scraping", type="primary"):
        if last < first:
            st.error("The last page must be greater than or equal to the first page.")
        else:
            bar = st.progress(0.0, text="Starting…")
            raw = scrape_pages(source, int(first), int(last),
                               progress=lambda p, msg: bar.progress(min(p, 1.0), text=msg))
            if raw.empty:
                st.warning("No listing was found. The website may be unavailable "
                           "or its page structure may have changed.")
            else:
                clean = CLEANERS[source](raw)
                st.success(f"{len(raw)} listings scraped → {len(clean)} clean rows.")
                if save_db:
                    database.save(clean, source, source="app_scraper")
                    st.cache_data.clear()
                    st.info(f"Saved in table `{source}` of the database.")

                tab1, tab2 = st.tabs(["Clean data", "Raw data"])
                tab1.dataframe(clean, width="stretch")
                tab2.dataframe(raw, width="stretch")
                st.download_button("Download the clean data (CSV)",
                                   clean.to_csv(index=False).encode("utf-8"),
                                   f"{source}_scraped_clean.csv", "text/csv")


# ================================================================== RAW DATA
elif page == "⬇️ Raw data (Web Scraper)":
    st.title("⬇️ Raw data collected with Web Scraper")
    st.write("These files were collected with the **Web Scraper** Chrome extension "
             "(no-code). They are **not cleaned**.")

    for source in RAW_FILES:
        raw = load_raw(source)
        st.subheader(SOURCE_NAMES[source])
        st.caption(f"{len(raw):,} rows × {raw.shape[1]} columns — "
                   f"{raw['web_scraper_start_url'].nunique()} pages scraped".replace(",", " "))
        st.dataframe(raw.head(100), width="stretch")
        st.download_button(
            f"Download raw {SOURCE_NAMES[source]} data (CSV)",
            RAW_FILES[source].read_bytes(),
            RAW_FILES[source].name, "text/csv", key=f"dl_{source}",
        )
        st.markdown("---")


# ================================================================== DASHBOARD
elif page == "📊 Dashboard":
    st.title("📊 Dashboard of the clean data")
    c1, c2 = st.columns([2, 1])
    source = c1.radio("Source", list(SOURCE_NAMES), format_func=SOURCE_NAMES.get, horizontal=True)
    include_app = c2.checkbox("Include data scraped in the app", value=False)
    df = load_clean(source, include_app)

    if df.empty:
        st.warning("No data in the database.")
        st.stop()

    # ---- filters
    with st.expander("Filters", expanded=True):
        f1, f2, f3 = st.columns(3)
        brands = f1.multiselect("Brand", sorted(df["marque"].dropna().unique()))
        gearboxes = f2.multiselect("Gearbox", sorted(df["boite_vitesse"].dropna().unique()))
        years = df["annee"].dropna()
        y_min, y_max = int(years.min()), int(years.max())
        year_range = f3.slider("Year", y_min, y_max, (max(y_min, 1990), y_max))

    data = df.copy()
    if brands:
        data = data[data["marque"].isin(brands)]
    if gearboxes:
        data = data[data["boite_vitesse"].isin(gearboxes)]
    data = data[data["annee"].between(*year_range) | data["annee"].isna()]

    # ---- key numbers
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Listings", f"{len(data):,}".replace(",", " "))
    k2.metric("Median price", money(data["prix"].median()))
    k3.metric("Median mileage", "—" if data["kilometrage"].isna().all()
              else f"{data['kilometrage'].median():,.0f} km".replace(",", " "))
    k4.metric("Median year", "—" if data["annee"].isna().all() else int(data["annee"].median()))

    if data.empty:
        st.info("No listing matches these filters.")
        st.stop()

    # ---- charts
    c1, c2 = st.columns(2)
    top = data["marque"].value_counts().head(10).sort_values()
    c1.plotly_chart(px.bar(top, orientation="h", title="Top 10 brands (number of listings)",
                           labels={"value": "Listings", "marque": ""},
                           color_discrete_sequence=[COLOR]).update_layout(showlegend=False),
                    width="stretch")

    price = data["prix"].dropna()
    price = price[price <= price.quantile(0.99)]
    c2.plotly_chart(px.histogram(price, nbins=40, title="Price distribution (FCFA, top 1% removed)",
                                 labels={"value": "Price (FCFA)"},
                                 color_discrete_sequence=[COLOR]).update_layout(showlegend=False,
                                                                                yaxis_title="Listings"),
                    width="stretch")

    c3, c4 = st.columns(2)
    by_year = (data.dropna(subset=["annee", "prix"]).groupby("annee")["prix"]
               .median().reset_index())
    c3.plotly_chart(px.line(by_year, x="annee", y="prix", markers=True,
                            title="Median price by year of the car",
                            labels={"annee": "Year", "prix": "Median price (FCFA)"},
                            color_discrete_sequence=[COLOR]),
                    width="stretch")

    gear = data["boite_vitesse"].value_counts().reset_index()
    gear.columns = ["Gearbox", "Listings"]
    c4.plotly_chart(px.pie(gear, names="Gearbox", values="Listings", hole=0.5,
                           title="Gearbox", color_discrete_sequence=COLORS),
                    width="stretch")

    c5, c6 = st.columns(2)
    sample = data.dropna(subset=["prix", "kilometrage"])
    sample = sample[(sample["prix"] <= sample["prix"].quantile(0.99))
                    & (sample["kilometrage"] <= sample["kilometrage"].quantile(0.99))]
    sample = sample.sample(min(3000, len(sample)), random_state=1)
    c5.plotly_chart(px.scatter(sample, x="kilometrage", y="prix", opacity=0.4,
                               hover_data=["marque", "modele", "annee"],
                               title="Price vs mileage",
                               labels={"kilometrage": "Mileage (km)", "prix": "Price (FCFA)"},
                               color_discrete_sequence=[COLOR]),
                    width="stretch")

    if source == "dakar_auto":
        other = data["carburant"].value_counts().reset_index()
        other.columns = ["Fuel", "Listings"]
        c6.plotly_chart(px.bar(other, x="Fuel", y="Listings", title="Fuel type",
                               color_discrete_sequence=[COLOR]), width="stretch")
        cat = data["categorie"].value_counts().sort_values().reset_index()
        cat.columns = ["Category", "Listings"]
        st.plotly_chart(px.bar(cat, x="Listings", y="Category", orientation="h",
                               title="Vehicle category", color_discrete_sequence=[COLOR]),
                        width="stretch")
    else:
        other = data["region"].value_counts().reset_index()
        other.columns = ["Region", "Listings"]
        c6.plotly_chart(px.bar(other, x="Region", y="Listings", title="Region of sale",
                               color_discrete_sequence=[COLOR]), width="stretch")

    st.subheader("Clean data")
    show = data.drop(columns=["id"])
    if source == "dakar_auto":
        st.dataframe(show, width="stretch",
                     column_config={"image_url": st.column_config.ImageColumn("Image")})
    else:
        st.dataframe(show, width="stretch")
    st.download_button("Download the filtered clean data (CSV)",
                       show.to_csv(index=False).encode("utf-8"),
                       f"{source}_clean.csv", "text/csv")


# ================================================================== FORMS
elif page == "📝 Evaluate the app":
    st.title("📝 Evaluate the application")
    st.write("Thank you for testing the application! Please fill in **one** of the two "
             "forms below (5 to 10 minutes). They contain the same questions.")
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("KoboToolbox")
        st.link_button("Open the Kobo form", KOBO_URL, type="primary", width="stretch")
    with c2:
        st.subheader("Google Forms")
        st.link_button("Open the Google form", GOOGLE_FORM_URL, type="primary",
                       width="stretch")

    st.markdown("---")
    choice = st.radio("Or fill in a form directly here:", ["Google Forms", "KoboToolbox"],
                      horizontal=True)
    if choice == "Google Forms":
        st.components.v1.iframe(GOOGLE_FORM_URL + "?embedded=true", height=900, scrolling=True)
    else:
        st.components.v1.iframe(KOBO_URL, height=900, scrolling=True)
