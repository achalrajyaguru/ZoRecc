"""Save the cleaned restaurants into SQLite, and read them back.

The list columns (cuisines, dishes, meal types) go into their own tables so
they can be queried with plain SQL, e.g. "how many places serve Biryani in
BTM" is a join instead of a LIKE over a comma-separated string.
"""

from __future__ import annotations

import os
import sqlite3
import tempfile
from pathlib import Path

import pandas as pd

SCHEMA = """
CREATE TABLE restaurants (
    id            INTEGER PRIMARY KEY,
    name          TEXT NOT NULL,
    address       TEXT NOT NULL,
    area          TEXT,
    rest_type     TEXT,
    rate          REAL,
    votes         INTEGER NOT NULL DEFAULT 0,
    cost_for_two  REAL,
    online_order  INTEGER NOT NULL,
    book_table    INTEGER NOT NULL,
    UNIQUE (name, address)
);
CREATE TABLE restaurant_cuisines (
    restaurant_id INTEGER NOT NULL REFERENCES restaurants(id),
    cuisine       TEXT NOT NULL
);
CREATE TABLE restaurant_dishes (
    restaurant_id INTEGER NOT NULL REFERENCES restaurants(id),
    dish          TEXT NOT NULL
);
CREATE TABLE restaurant_meal_types (
    restaurant_id INTEGER NOT NULL REFERENCES restaurants(id),
    meal_type     TEXT NOT NULL
);
CREATE INDEX idx_cuisines_cuisine ON restaurant_cuisines(cuisine);
CREATE INDEX idx_restaurants_area ON restaurants(area);
"""

SCALARS = ["id", "name", "address", "area", "rest_type", "rate", "votes",
           "cost_for_two", "online_order", "book_table"]
LISTS = {"cuisines": ("restaurant_cuisines", "cuisine"),
         "dishes": ("restaurant_dishes", "dish"),
         "meal_types": ("restaurant_meal_types", "meal_type")}


def _none_if_nan(value):
    return None if pd.isna(value) else value


def save(df: pd.DataFrame, path) -> None:
    """Write a fresh database. Built in a temp file and renamed into place, so
    a crash halfway never leaves a half-written database behind."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    os.close(fd)
    try:
        with sqlite3.connect(tmp) as con:
            con.executescript(SCHEMA)
            rows = [
                tuple(_none_if_nan(v) for v in (r.id, r.name, r.address, r.area, r.rest_type,
                                                r.rate, int(r.votes), r.cost_for_two,
                                                int(r.online_order), int(r.book_table)))
                for r in df.itertuples()
            ]
            con.executemany(f"INSERT INTO restaurants VALUES ({','.join('?' * len(SCALARS))})", rows)
            for column, (table, field) in LISTS.items():
                pairs = [(rid, item) for rid, items in zip(df["id"], df[column]) for item in items]
                con.executemany(f"INSERT INTO {table} (restaurant_id, {field}) VALUES (?, ?)", pairs)
        con.close()
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def load(path) -> pd.DataFrame:
    """Read the database back into the same shape clean() returns."""
    if not Path(path).exists():
        raise FileNotFoundError(f"No database at {path}. Run `zorecc build <zomato.csv>` first.")
    with sqlite3.connect(path) as con:
        df = pd.read_sql_query(f"SELECT {', '.join(SCALARS)} FROM restaurants ORDER BY id", con)
        for column, (table, field) in LISTS.items():
            pairs = pd.read_sql_query(f"SELECT restaurant_id, {field} FROM {table} ORDER BY rowid", con)
            grouped = pairs.groupby("restaurant_id")[field].apply(list)
            df[column] = df["id"].map(grouped).apply(lambda v: v if isinstance(v, list) else [])
    con.close()
    df["online_order"] = df["online_order"].astype(bool)
    df["book_table"] = df["book_table"].astype(bool)
    return df


def query(path, sql: str, params=()) -> pd.DataFrame:
    """Run an ad-hoc SQL query against the database."""
    with sqlite3.connect(path) as con:
        result = pd.read_sql_query(sql, con, params=params)
    con.close()
    return result
