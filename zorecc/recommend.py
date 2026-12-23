"""Restaurant recommendations.

Two ways in:

* ``Recommender.similar(name)``: "I liked X, what else is like it?" Content-based:
  each restaurant becomes a bag of tags (cuisines, liked dishes, restaurant
  type, area) weighted with TF-IDF, and we rank by cosine similarity. Rare tags
  like "Tibetan" end up mattering more than "North Indian", which is on half
  the city's menus.
* ``find(...)``: "Italian under 1,500 for two in Indiranagar". Filters, then
  ranks by a vote-weighted rating so a 4.9 with 3 votes doesn't beat a 4.5
  with 3,000.
"""

from __future__ import annotations

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel

SHOW = ["name", "area", "rest_type", "cuisines", "rate", "votes", "cost_for_two"]


def _tag(prefix: str, value: str) -> str:
    # "North Indian" -> "c:north_indian", one token per tag
    return prefix + ":" + "_".join(value.lower().split())


def _tags(row) -> str:
    tags = [_tag("c", c) for c in row.cuisines]
    tags += [_tag("d", d) for d in row.dishes]
    tags += [_tag("t", t) for t in str(row.rest_type).split(",") if t.strip()]
    tags.append(_tag("a", str(row.area)))
    return " ".join(tags)


def weighted_rating(df: pd.DataFrame, min_votes: int = 50) -> pd.Series:
    """Bayesian average: pull ratings with few votes towards the overall mean.

    score = v/(v+m) * R + m/(v+m) * C, where C is the mean rating. Unrated
    restaurants score NaN.
    """
    rated = df["rate"].notna()
    mean = df.loc[rated, "rate"].mean()
    v = df["votes"].astype(float)
    m = float(min_votes)
    return (v / (v + m)) * df["rate"] + (m / (v + m)) * mean


class Recommender:
    def __init__(self, restaurants: pd.DataFrame):
        if restaurants.empty:
            raise ValueError("No restaurants to recommend from.")
        self.df = restaurants.reset_index(drop=True)
        # Tags are already tokens, so split on whitespace only.
        vectorizer = TfidfVectorizer(token_pattern=r"\S+", lowercase=False)
        self.matrix = vectorizer.fit_transform(self.df.apply(_tags, axis=1))

    def lookup(self, name: str) -> int:
        """Row index for a restaurant name. Chains have many branches; we pick the
        most voted one. Raises LookupError with close matches if not found."""
        wanted = " ".join(name.lower().split())
        names = self.df["name"].str.lower()
        hits = self.df[names == wanted]
        if hits.empty:
            hits = self.df[names.str.contains(wanted, regex=False)]
            if len(hits["name"].unique()) > 1:
                options = ", ".join(sorted(hits["name"].unique())[:5])
                raise LookupError(f'"{name}" matches several restaurants: {options}')
        if hits.empty:
            raise LookupError(f'No restaurant called "{name}".')
        return int(hits["votes"].idxmax())

    def similar(self, name: str, n: int = 5, same_area: bool = False) -> pd.DataFrame:
        i = self.lookup(name)
        scores = linear_kernel(self.matrix[i], self.matrix).ravel()
        out = self.df.assign(similarity=scores.round(3))
        # Drop the restaurant itself and other branches of the same chain;
        # "you liked Dosa Darbar, try Dosa Darbar" isn't a recommendation.
        out = out[out["name"].str.lower() != self.df.at[i, "name"].lower()]
        if same_area:
            out = out[out["area"] == self.df.at[i, "area"]]
        out = out.sort_values(["similarity", "votes"], ascending=False)
        return out.head(n)[SHOW + ["similarity"]].reset_index(drop=True)


def find(
    restaurants: pd.DataFrame,
    cuisine: str | None = None,
    area: str | None = None,
    max_cost: float | None = None,
    min_rating: float | None = None,
    online_order: bool | None = None,
    book_table: bool | None = None,
    n: int = 10,
) -> pd.DataFrame:
    df = restaurants
    if cuisine:
        want = cuisine.lower().strip()
        df = df[df["cuisines"].apply(lambda cs: any(c.lower() == want for c in cs))]
    if area:
        df = df[df["area"].str.lower() == area.lower().strip()]
    if max_cost is not None:
        df = df[df["cost_for_two"] <= max_cost]
    if min_rating is not None:
        df = df[df["rate"] >= min_rating]
    if online_order is not None:
        df = df[df["online_order"] == online_order]
    if book_table is not None:
        df = df[df["book_table"] == book_table]
    # Weighting uses the whole city's mean rating, not just the filtered rows.
    score = weighted_rating(restaurants).loc[df.index].round(2)
    df = df.assign(score=score).sort_values(["score", "votes"], ascending=False, na_position="last")
    return df.head(n)[SHOW + ["score"]].reset_index(drop=True)
