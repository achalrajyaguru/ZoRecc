"""Where is there room for a new restaurant, and serving what?

The question this answers is the one ZoRecc was started for: if you want to
open a restaurant in Bangalore, which cuisine should you pick for which area?

For every (area, cuisine) pair we look at four signals:

* scarcity  : does the area have fewer places serving this cuisine than you'd
              expect from the city-wide mix? (expected = area size x the
              cuisine's share of all restaurants in the city)
* appetite  : do people engage with this cuisine? Median Zomato votes of its
              restaurants across the city, relative to the city median.
              Votes are a rough proxy for footfall: they pile up where people
              actually eat.
* heat      : is the area itself busy? Median votes per restaurant in the area,
              relative to the city.
* weak rivals : are the local places serving it rated below what the cuisine
              usually gets? A crowded market full of 3.4s is easier to win than
              one full of 4.4s.
* price fit : does the cuisine's usual price for two match what people in the
              area typically spend? A 1,800-rupee steakhouse in an area where
              most meals cost 400 is a gap for a reason.

The first four are turned into percentiles across all pairs and blended;
price fit then scales the result, so a cuisine priced far above what the area
spends can't reach the top however empty the field looks. Percentiles keep it honest: the score says "better than 80% of
the alternatives", not some absolute truth about the restaurant business.

shortcut: votes stand in for demand because the dataset has no sales or
footfall numbers. With real POS or delivery data, swap appetite/heat for that.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

WEIGHTS = {"scarcity": 0.30, "appetite": 0.40, "heat": 0.10, "weak_rivals": 0.20}

COST_BANDS = [0, 300, 600, 1000, 1500, np.inf]
COST_LABELS = ["under 300", "300-599", "600-999", "1,000-1,499", "1,500+"]


def _exploded(df: pd.DataFrame) -> pd.DataFrame:
    """One row per (restaurant, cuisine)."""
    return df[["id", "area", "cuisines", "rate", "votes", "cost_for_two"]].explode("cuisines").rename(
        columns={"cuisines": "cuisine"}).dropna(subset=["cuisine"])


def opportunities(df: pd.DataFrame, min_city_count: int = 30, min_area_count: int = 60,
                  min_expected: float = 2.0) -> pd.DataFrame:
    """Score every (area, cuisine) pair. Highest score first.

    min_city_count drops niche cuisines with too few restaurants city-wide to
    say anything; min_area_count drops neighbourhoods too small to compare;
    min_expected drops pairs where the area is so small that
    the cuisine would only be expected to have a place or two anyway.
    """
    ex = _exploded(df)

    per_cuisine = ex.groupby("cuisine").agg(
        city_count=("id", "nunique"),
        city_votes=("votes", "median"),
        city_rating=("rate", "median"),
        city_cost=("cost_for_two", "median"),
    )
    per_cuisine = per_cuisine[per_cuisine["city_count"] >= min_city_count]
    # Compare each cuisine with a typical cuisine, not a typical restaurant:
    # most restaurants have a handful of votes, which made everything look loved.
    typical_votes = per_cuisine["city_votes"].median()
    typical_rating = per_cuisine["city_rating"].median()
    share = per_cuisine["city_count"] / len(df)

    per_area = df.groupby("area").agg(area_count=("id", "nunique"), area_votes=("votes", "median"),
                                      area_cost=("cost_for_two", "median"))
    per_area = per_area[per_area["area_count"] >= min_area_count]
    city_votes = df["votes"].median()

    local = ex.groupby(["area", "cuisine"]).agg(
        local_count=("id", "nunique"),
        local_rating=("rate", "median"),
        local_votes=("votes", "median"),
    )

    # Every area x every qualifying cuisine, including pairs with no local places yet.
    grid = pd.MultiIndex.from_product([per_area.index, per_cuisine.index], names=["area", "cuisine"])
    out = pd.DataFrame(index=grid).join(local).reset_index()
    out = out.join(per_area, on="area").join(per_cuisine, on="cuisine")
    out["local_count"] = out["local_count"].fillna(0).astype(int)
    out["expected"] = out["area_count"] * out["cuisine"].map(share)
    out = out[out["expected"] >= min_expected].copy()

    out["scarcity"] = 1 - out["local_count"] / out["expected"]
    out["appetite"] = np.log((out["city_votes"] + 1) / (typical_votes + 1)) + (out["city_rating"] - typical_rating)
    out["heat"] = np.log((out["area_votes"] + 1) / (city_votes + 1))
    # No local rivals is already rewarded by scarcity, so count it as neutral
    # here rather than as the weakest possible competition (no double counting).
    out["weak_rivals"] = (out["city_rating"] - out["local_rating"]).fillna(0.0)
    out["price_fit"] = -np.abs(np.log(out["city_cost"] / out["area_cost"]))

    blended = sum(w * out[k].rank(pct=True) for k, w in WEIGHTS.items())
    # Price fit as a multiplier: 1.0 when the cuisine's usual price matches the
    # area, about 0.5 at double (or half), about 0.2 at five times.
    fit = np.exp(out["price_fit"])
    out["score"] = (100 * fit * blended / sum(WEIGHTS.values())).round(0).astype(int)
    out["verdict"] = out.apply(verdict, axis=1)
    columns = ["area", "cuisine", "score", "verdict", "local_count", "expected", "local_rating",
               "city_rating", "local_votes", "city_votes", "city_cost", "area_cost", "area_count",
               "scarcity", "appetite", "heat", "weak_rivals", "price_fit"]
    return out.sort_values(["score", "expected"], ascending=False)[columns].reset_index(drop=True)


def verdict(row) -> str:
    """A plain-language read on one (area, cuisine) pair."""
    under = row["local_count"] < row["expected"] * 0.75
    weak = pd.isna(row["local_rating"]) or row["local_rating"] < row["city_rating"] - 0.1
    hungry = row["appetite"] > 0
    affordable = row["price_fit"] > -0.5  # cuisine's usual price within ~1.6x of the area's
    if under and hungry and affordable:
        return "Gap: people love it, few places serve it here"
    if under and hungry:
        return "Gap, but pricier than the area usually spends"
    if under:
        return "Open field, but a niche taste"
    if weak:
        return "Crowded, but the competition is beatable"
    return "Crowded with strong players"


def area_profile(df: pd.DataFrame, area: str, top: int = 8) -> dict:
    """Snapshot of one area: size, prices, ratings and where demand sits by price."""
    a = df[df["area"].str.lower() == area.lower().strip()]
    if a.empty:
        raise LookupError(f'No area called "{area}". Try one of: {", ".join(sorted(df["area"].unique())[:8])} ...')
    bands = pd.cut(a["cost_for_two"], COST_BANDS, labels=COST_LABELS, right=False)
    by_band = a.groupby(bands, observed=False).agg(restaurants=("id", "count"), median_votes=("votes", "median"))
    return {
        "area": a["area"].iloc[0],
        "restaurants": len(a),
        "median_cost": float(a["cost_for_two"].median()),
        "median_rating": float(a["rate"].median()),
        "online_share": float(a["online_order"].mean()),
        "top_cuisines": a["cuisines"].explode().value_counts().head(top),
        "top_types": a["rest_type"].value_counts().head(top),
        "price_bands": by_band.fillna(0),
    }


def check_concept(df: pd.DataFrame, area: str, cuisine: str, cost_for_two: float | None = None,
                  scores: pd.DataFrame | None = None, **score_kwargs) -> dict:
    """'I want to open a <cuisine> place in <area>': score, verdict and rivals."""
    scores = opportunities(df, **score_kwargs) if scores is None else scores
    hit = scores[(scores["area"].str.lower() == area.lower().strip())
                 & (scores["cuisine"].str.lower() == cuisine.lower().strip())]
    if hit.empty:
        raise LookupError(f'Not enough data to score "{cuisine}" in "{area}".')
    row = hit.iloc[0]
    rank = int(hit.index[0]) + 1
    in_area = df[(df["area"] == row["area"])
                 & df["cuisines"].apply(lambda cs: row["cuisine"] in cs)]
    rivals = in_area.sort_values("votes", ascending=False)[["name", "rest_type", "rate", "votes", "cost_for_two"]]
    result = {"row": row, "rank": rank, "of": len(scores), "rivals": rivals.reset_index(drop=True)}
    if cost_for_two is not None and len(in_area):
        less = (in_area["cost_for_two"] < cost_for_two).mean()
        more = (in_area["cost_for_two"] > cost_for_two).mean()
        result["price_position"] = (f"{less:.0%} of local {row['cuisine']} places charge less, "
                                    f"{more:.0%} charge more")
    return result
