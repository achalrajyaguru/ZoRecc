"""Write the market overview as PNG charts plus a markdown summary.

This replaces the original script's string of plt.show() pop-ups: it runs
headless, so it works in CI or on a server, and the output can be committed or
shared.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # no display needed
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

INK = "#1f2933"
ACCENT = "#cb202d"
MUTED = "#9aa5b1"


def _style(ax, title):
    ax.set_title(title, loc="left", fontsize=13, fontweight="bold", color=INK)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(colors=INK)


def _barh(series: pd.Series, title: str, xlabel: str, path: Path):
    fig, ax = plt.subplots(figsize=(8, max(3, 0.38 * len(series) + 1)))
    series = series.iloc[::-1]  # biggest at the top
    ax.barh(series.index, series.values, color=ACCENT)
    ax.set_xlabel(xlabel)
    _style(ax, title)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def summarize(df: pd.DataFrame, top: int = 10) -> dict:
    cuisines = df["cuisines"].explode().dropna()
    dishes = df["dishes"].explode().dropna()
    rated = df[df["rate"].notna()]
    return {
        "restaurants": len(df),
        "rated": len(rated),
        "areas": df["area"].nunique(),
        "median_cost": df["cost_for_two"].median(),
        "median_rate": rated["rate"].median(),
        "online_share": df["online_order"].mean(),
        "booking_share": df["book_table"].mean(),
        "top_cuisines": cuisines.value_counts().head(top),
        "top_dishes": dishes.value_counts().head(top),
        "areas_by_count": df["area"].value_counts().head(top),
        "cost_by_area": df.groupby("area")["cost_for_two"].median().sort_values(ascending=False).head(top),
        "rate_by_online": rated.groupby("online_order")["rate"].median(),
    }


def _table(series: pd.Series, key: str, value: str) -> str:
    lines = [f"| {key} | {value} |", "|---|---:|"]
    lines += [f"| {k} | {v:,.0f} |" for k, v in series.items()]
    return "\n".join(lines)


def write(df: pd.DataFrame, out_dir) -> list[Path]:
    """Write charts and summary.md into out_dir. Returns the files written."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    s = summarize(df)
    files = []

    def chart(name, *args):
        path = out / name
        _barh(*args, path)
        files.append(path)

    chart("top_cuisines.png", s["top_cuisines"], "Most common cuisines", "restaurants")
    chart("top_dishes.png", s["top_dishes"], "Most liked dishes", "restaurants listing it")
    chart("areas.png", s["areas_by_count"], "Restaurants per area", "restaurants")
    chart("cost_by_area.png", s["cost_by_area"], "Median cost for two, priciest areas", "rupees")

    rated = df[df["rate"].notna()]
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.hist(rated["rate"], bins=20, color=ACCENT, edgecolor="white")
    ax.set_xlabel("rating out of 5")
    ax.set_ylabel("restaurants")
    _style(ax, "How restaurants are rated")
    fig.tight_layout()
    path = out / "ratings.png"
    fig.savefig(path, dpi=150)
    plt.close(fig)
    files.append(path)

    online = s["rate_by_online"]
    summary = f"""# Bangalore restaurant market

| Metric | Value |
|---|---:|
| Restaurants (unique name + address) | {s['restaurants']:,} |
| With a rating | {s['rated']:,} |
| Areas | {s['areas']} |
| Median cost for two | ₹{s['median_cost']:,.0f} |
| Median rating | {s['median_rate']:.1f} |
| Take online orders | {s['online_share']:.0%} |
| Take table bookings | {s['booking_share']:.0%} |
| Median rating, online ordering / not | {online.get(True, float('nan')):.1f} / {online.get(False, float('nan')):.1f} |

## Most common cuisines

{_table(s['top_cuisines'], 'Cuisine', 'Restaurants')}

## Most liked dishes

{_table(s['top_dishes'], 'Dish', 'Restaurants')}

## Priciest areas (median cost for two, ₹)

{_table(s['cost_by_area'], 'Area', 'Cost')}

![Cuisines](top_cuisines.png)
![Ratings](ratings.png)
![Areas](areas.png)
![Cost by area](cost_by_area.png)
![Dishes](top_dishes.png)
"""
    path = out / "summary.md"
    path.write_text(summary, encoding="utf-8")
    files.append(path)
    return files
