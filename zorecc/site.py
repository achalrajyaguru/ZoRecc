"""Build the static dashboard: one HTML file with the numbers baked in.

Only aggregates and a short list of rivals per (area, cuisine) go into the
page, never the raw dataset, so the output stays small (a few hundred KB) and
can be published on GitHub Pages.
"""

from __future__ import annotations

import json
import math
from importlib import resources
from pathlib import Path

import pandas as pd

from . import opportunity

RIVALS_PER_PAIR = 8
PLACEHOLDER = "/*__ZORECC_DATA__*/null"


def _num(value, digits=2):
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    return round(float(value), digits)


def build_data(df: pd.DataFrame, **score_kwargs) -> dict:
    scores = opportunity.opportunities(df, **score_kwargs)
    areas = sorted(scores["area"].unique())
    cuisines = sorted(scores["cuisine"].unique())
    verdicts = ["Gap: people love it, few places serve it here",
                "Gap, but pricier than the area usually spends",
                "Open field, but a niche taste",
                "Crowded, but the competition is beatable",
                "Crowded with strong players"]
    a_ix = {a: i for i, a in enumerate(areas)}
    c_ix = {c: i for i, c in enumerate(cuisines)}
    v_ix = {v: i for i, v in enumerate(verdicts)}

    scoped = df[df["area"].isin(a_ix)]
    area_rows = []
    for name in areas:
        p = opportunity.area_profile(df, name, top=6)
        area_rows.append({
            "name": name,
            "restaurants": p["restaurants"],
            "cost": _num(p["median_cost"], 0),
            "rating": _num(p["median_rating"], 1),
            "online": _num(p["online_share"]),
            "cuisines": [[k, int(v)] for k, v in p["top_cuisines"].items()],
            "bands": [[str(k), int(r.restaurants), _num(r.median_votes, 0)] for k, r in p["price_bands"].iterrows()],
        })
    city = opportunity.area_profile(scoped.assign(area="All"), "All", top=6)

    # Rivals: the most-voted local places for each scored pair, stored once each.
    exploded = scoped[["id", "area", "cuisines", "votes"]].explode("cuisines")
    exploded = exploded[exploded["cuisines"].isin(c_ix)].sort_values("votes", ascending=False)
    top_ids = exploded.groupby(["area", "cuisines"])["id"].apply(lambda s: list(s[:RIVALS_PER_PAIR]))
    used = sorted({i for ids in top_ids for i in ids})
    r_ix = {rid: n for n, rid in enumerate(used)}
    by_id = df.set_index("id")
    rivals = [[by_id.at[i, "name"], by_id.at[i, "rest_type"], _num(by_id.at[i, "rate"], 1),
               int(by_id.at[i, "votes"]), _num(by_id.at[i, "cost_for_two"], 0)] for i in used]

    rows = []
    for r in scores.itertuples():
        ids = top_ids.get((r.area, r.cuisine), [])
        rows.append([a_ix[r.area], c_ix[r.cuisine], int(r.score), v_ix[r.verdict], int(r.local_count),
                     _num(r.expected, 1), _num(r.local_rating, 1), _num(r.city_rating, 1),
                     _num(r.city_votes, 0), _num(r.city_cost, 0), _num(r.area_cost, 0),
                     [r_ix[i] for i in ids]])

    return {
        "meta": {"restaurants": len(df), "scored_restaurants": len(scoped), "areas": len(areas),
                 "cuisines": len(cuisines), "pairs": len(rows), "snapshot": "March 2019",
                 "weights": opportunity.WEIGHTS},
        "city": {"restaurants": city["restaurants"], "cost": _num(city["median_cost"], 0),
                 "rating": _num(city["median_rating"], 1), "online": _num(city["online_share"]),
                 "bands": [[str(k), int(r.restaurants), _num(r.median_votes, 0)]
                           for k, r in city["price_bands"].iterrows()]},
        "areas": area_rows,
        "cuisines": cuisines,
        "verdicts": verdicts,
        "scores": rows,
        "rivals": rivals,
    }


def write(df: pd.DataFrame, out_dir, **score_kwargs) -> Path:
    data = build_data(df, **score_kwargs)
    template = resources.files("zorecc").joinpath("site_template.html").read_text(encoding="utf-8")
    if PLACEHOLDER not in template:
        raise RuntimeError("site_template.html is missing the data placeholder")
    # "</" inside a <script> would end it early; JSON allows "<\/" as an escape.
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / "index.html"
    path.write_text(template.replace(PLACEHOLDER, payload), encoding="utf-8")
    return path
