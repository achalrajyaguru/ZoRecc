"""Turn the raw Zomato Bangalore CSV into one tidy row per restaurant.

The raw file has a few traps that the original notebook-style script fell into:

* A restaurant appears once for every "listed_in(type)" it shows up under
  (Delivery, Dine-out, ...), so counting rows over-counts restaurants.
* "cuisines" and "dish_liked" are comma-separated lists, not single values.
* "rate" looks like "4.1 /5", "4.1/5", "NEW" or "-".
* "approx_cost(for two people)" uses thousands separators ("1,200").
* Names sometimes carry stray leading or trailing spaces.
* "listed_in(city)" is the listing group Zomato showed the restaurant under,
  not where it is: 68% of restaurants appear under more than one. The real
  neighbourhood is "location" (unique per restaurant for 99.8% of them), so
  that is what we call the area.
"""

from __future__ import annotations

import math

import pandas as pd

# Only the columns we use. The full file is ~500 MB, mostly reviews_list and
# menu_item, so skipping those keeps memory use sane.
RAW_COLUMNS = [
    "name",
    "address",
    "online_order",
    "book_table",
    "rate",
    "votes",
    "location",
    "rest_type",
    "dish_liked",
    "cuisines",
    "approx_cost(for two people)",
    "listed_in(type)",
]

UNRATED = {"", "nan", "new", "-"}


def load_raw(path) -> pd.DataFrame:
    return pd.read_csv(path, usecols=RAW_COLUMNS, dtype=str, keep_default_na=False)


def parse_rate(value) -> float:
    """'4.1 /5' -> 4.1. Unrated values ('NEW', '-', blank) become NaN."""
    text = str(value).strip()
    if text.lower() in UNRATED:
        return math.nan
    number = text.split("/")[0].strip()
    try:
        rate = float(number)
    except ValueError:
        return math.nan
    return rate if 0 <= rate <= 5 else math.nan


def parse_cost(value) -> float:
    """'1,200' -> 1200.0. Blank or junk becomes NaN."""
    text = str(value).replace(",", "").strip()
    try:
        return float(text)
    except ValueError:
        return math.nan


def split_list(value) -> list[str]:
    """'North Indian, Chinese' -> ['North Indian', 'Chinese']."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return []
    return [part.strip() for part in str(value).split(",") if part.strip()]


def _squash(text) -> str:
    return " ".join(str(text).split())


def clean(raw: pd.DataFrame) -> pd.DataFrame:
    """One row per restaurant (a name at an address), with typed columns.

    Columns: id, name, address, area, rest_type, rate, votes,
    cost_for_two, online_order, book_table, cuisines, dishes, meal_types.
    The last three hold Python lists.
    """
    df = pd.DataFrame(
        {
            "name": raw["name"].map(_squash),
            "address": raw["address"].map(_squash),
            "area": raw["location"].map(_squash),
            "rest_type": raw["rest_type"].map(_squash),
            "rate": raw["rate"].map(parse_rate),
            "votes": pd.to_numeric(raw["votes"], errors="coerce").fillna(0).astype(int),
            "cost_for_two": raw["approx_cost(for two people)"].map(parse_cost),
            "online_order": raw["online_order"].str.strip().str.lower().eq("yes"),
            "book_table": raw["book_table"].str.strip().str.lower().eq("yes"),
            "cuisines": raw["cuisines"].map(split_list),
            "dishes": raw["dish_liked"].map(split_list),
            "meal_type": raw["listed_in(type)"].map(_squash),
        }
    )
    df = df[df["name"] != ""]

    # Collapse the per-listing duplicates. Rating and votes are the same across a
    # restaurant's listings in practice; take the best-known value to be safe.
    grouped = df.groupby(["name", "address"], sort=True)
    out = grouped.agg(
        area=("area", "first"),
        rest_type=("rest_type", "first"),
        rate=("rate", "max"),
        votes=("votes", "max"),
        cost_for_two=("cost_for_two", "first"),
        online_order=("online_order", "max"),
        book_table=("book_table", "max"),
        cuisines=("cuisines", "first"),
        dishes=("dishes", "first"),
        meal_types=("meal_type", lambda s: sorted(set(s) - {""})),
    ).reset_index()
    out.insert(0, "id", range(1, len(out) + 1))
    return out


def build(path) -> pd.DataFrame:
    return clean(load_raw(path))
