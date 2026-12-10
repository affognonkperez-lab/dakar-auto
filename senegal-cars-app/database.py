"""
database.py
-----------
SQLite database connected to the application.
One table per data source: dakar_auto and gaaraas.
"""
import sqlite3
from pathlib import Path
import pandas as pd

DB_PATH = Path(__file__).parent / "data" / "cars.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS dakar_auto (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    marque        TEXT,
    modele        TEXT,
    annee         INTEGER,
    etat          TEXT,
    prix          REAL,
    kilometrage   REAL,
    boite_vitesse TEXT,
    carburant     TEXT,
    proprietaire  TEXT,
    image_url     TEXT,
    categorie     TEXT,
    source        TEXT      -- 'web_scraper' or 'app_scraper'
);

CREATE TABLE IF NOT EXISTS gaaraas (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    marque        TEXT,
    modele        TEXT,
    annee         INTEGER,
    prix          REAL,
    kilometrage   REAL,
    boite_vitesse TEXT,
    region        TEXT,
    source        TEXT
);
"""

TABLES = {"dakar_auto", "gaaraas"}


def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA)
    return conn


def save(df: pd.DataFrame, table: str, source: str, replace: bool = False):
    """Insert a cleaned DataFrame into a table."""
    if table not in TABLES:
        raise ValueError(f"Unknown table: {table}")
    data = df.copy()
    data["source"] = source
    with get_connection() as conn:
        if replace:
            conn.execute(f"DELETE FROM {table}")
        data.to_sql(table, conn, if_exists="append", index=False)
    return len(data)


def load(table: str, source: str | None = None) -> pd.DataFrame:
    """Read a table (optionally only one source)."""
    if table not in TABLES:
        raise ValueError(f"Unknown table: {table}")
    with get_connection() as conn:
        if source:
            return pd.read_sql(f"SELECT * FROM {table} WHERE source = ?", conn, params=(source,))
        return pd.read_sql(f"SELECT * FROM {table}", conn)


def count(table: str) -> int:
    with get_connection() as conn:
        return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
