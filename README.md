# ZoRecc

**Where should you open a restaurant in Bangalore, and what should it serve?**

ZoRecc takes the Zomato Bangalore dataset (about 12,500 restaurants, scraped in March 2019) and scores every neighbourhood and cuisine pair as an opening opportunity. It shows which cuisines people clearly love but that few places in a given area serve, who you'd be competing with, and whether your price fits what the area spends.

**[Open the dashboard →](https://achalrajyaguru.github.io/ZoRecc/)**

![ZoRecc dashboard](docs/screenshot.png)

---

## Why this exists

We first built this in college as a recommender plus some EDA charts on the Zomato data. The idea we kept coming back to was a different one: if you wanted to open a restaurant, could this data tell you what kind and where? We never got that far. The original was a single `main.py` that drew charts and stopped there.

This is the version I wish we'd built. It does the original job (explore the data, recommend similar places) and then answers the founder question with a score you can check.

## What I found when I reopened the old code

Before adding anything I re-ran the old analysis, and three of its numbers were wrong:

| Problem | Old result | Fix |
|---|---|---|
| **Each restaurant counted ~4 times.** The raw file lists a place once per Zomato category (Delivery, Dine-out, Cafés…). | 51,717 "restaurants" | Group rows by name + address → **12,499 restaurants** |
| **Wrong area column.** The script deleted `location` and grouped by `listed_in(city)`, but 68% of places appear under more than one of those. | Areas that overlap and double count | Use `location`, which is one value per place (94 areas) |
| **Cuisines not split.** `"North Indian, Chinese"` counted as its own cuisine. | North Indian: 2,913 | Split the lists → **North Indian: 5,035** |

There were smaller things too: ratings like `"4.1 /5"`, `"NEW"` and `"-"`, costs like `"1,200"`, and hard-coded fixes for particular restaurant names. All of that now lives in `clean.py` with tests.

## How it works

```mermaid
flowchart LR
    A[zomato.csv<br/>51,717 rows] -->|clean.py<br/>dedupe, parse, split| B[(SQLite<br/>12,499 restaurants)]
    B --> C[opportunity.py<br/>score area × cuisine]
    B --> D[recommend.py<br/>TF-IDF similarity]
    B --> E[report.py<br/>charts + summary]
    C --> F[site.py<br/>compact JSON]
    F --> G[docs/index.html<br/>dashboard]
    C & D & E --> H[zorecc CLI]
```

### Data model

Lists (cuisines, liked dishes, meal types) get their own tables, so questions like "top cuisines in Indiranagar" are one SQL join.

```mermaid
erDiagram
    restaurants ||--o{ restaurant_cuisines : serves
    restaurants ||--o{ restaurant_dishes : "known for"
    restaurants ||--o{ restaurant_meal_types : "listed as"
    restaurants {
        int id PK
        text name
        text address
        text area
        text rest_type
        real rate
        int votes
        real cost_for_two
        int online_order
        int book_table
    }
    restaurant_cuisines { int restaurant_id FK
        text cuisine }
    restaurant_dishes { int restaurant_id FK
        text dish }
    restaurant_meal_types { int restaurant_id FK
        text meal_type }
```

### The opportunity score

For each of the 45 areas with at least 60 restaurants, and each of the 49 cuisines with at least 30, there are four signals:

```mermaid
flowchart TB
    S1["<b>Scarcity</b> 30%<br/>local places vs what the<br/>city-wide mix predicts"] --> P
    S2["<b>Appetite</b> 40%<br/>cuisine's median votes + rating<br/>vs a typical cuisine"] --> P
    S3["<b>Area heat</b> 10%<br/>how busy the area is"] --> P
    S4["<b>Weak rivals</b> 20%<br/>local places rated below<br/>the cuisine's usual"] --> P
    P[percentile blend] --> M["× price fit<br/>held back if the cuisine is priced<br/>far from what the area spends"]
    M --> R[score 0–100 + verdict]
```

"Expected" is simple: if 4% of the city's restaurants serve momos and an area has 400 restaurants, you'd expect 16. Electronic City has 9.

Each pair also gets a plain verdict: *Gap: people love it, few places serve it here*, *Gap, but pricier than the area usually spends*, *Open field, but a niche taste*, *Crowded, but the competition is beatable*, or *Crowded with strong players*.

## What the data says

**Momos are the clearest gap in the city.** They get a median of 90 votes per place across Bangalore, well above a typical cuisine, yet they're thin on the ground in several busy areas:

| Area | Cuisine | Score | Local places | Expected |
|---|---|---|---|---|
| Electronic City | Momos | 66 | 9 | 16.1 |
| Bellandur | Momos | 66 | 3 | 8.0 |
| Yeshwantpur | Burger | 62 | 1 | 2.3 |
| Marathahalli | Burger | 61 | 11 | 22.4 |
| JP Nagar | Momos | 59 | 7 | 11.5 |
| Bannerghatta Road | Salad | 58 | 2 | 7.7 |

**Cheap isn't automatically safe.** In Indiranagar, the most crowded price band is ₹300–599 (203 places), but the median place there gets 48 votes. Places charging ₹1,000–1,499 get a median of 924. The area rewards spending more, not less.

| Indiranagar, price for two | Restaurants | Median votes |
|---|---|---|
| under ₹300 | 110 | 11 |
| ₹300–599 | 203 | 48 |
| ₹600–999 | 117 | 203 |
| ₹1,000–1,499 | 64 | 924 |
| ₹1,500+ | 34 | 1,160 |

## What it can't tell you

- **It's a 2019 snapshot.** A lot has opened and closed since. Use it to shortlist ideas, not to sign a lease.
- **Votes stand in for demand.** There are no sales or footfall figures. Delivery-only places tend to collect fewer votes than dine-in ones.
- **The price multiplier favours concepts priced like the area.** That's usually sensible, but it will undersell a deliberately premium place in a cheap area.
- **Rent, licences, foot traffic and your own cooking** matter more than any of this.

## Running it yourself

You'll need Python 3.10+ and the dataset, which is too big to commit (~570 MB). Download `zomato.csv` from [Kaggle: Zomato Bangalore Restaurants](https://www.kaggle.com/datasets/himanshupoddar/zomato-bangalore-restaurants) into `data/`.

```bash
git clone https://github.com/achalrajyaguru/ZoRecc.git
cd ZoRecc
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

zorecc build data/zomato.csv            # clean → zorecc.db (one-off, a few seconds)
```

Then:

```bash
# founder questions
zorecc gaps                              # best openings city-wide
zorecc gaps --area "Electronic City"     # best openings in one area
zorecc area Indiranagar                  # profile: prices, ratings, demand by price band
zorecc check --area BTM --cuisine Momos --cost 300

# exploring
zorecc similar "Truffles"                # places like this one
zorecc find --cuisine Biryani --area BTM --max-cost 500
zorecc report --out reports/             # PNG charts + summary.md
zorecc sql "select area, count(*) from restaurants group by area order by 2 desc limit 5"

# rebuild the dashboard
zorecc site --out docs
```

`--db` picks the database file (defaults to `$ZORECC_DB`, then `zorecc.db`).

### Tests

```bash
pytest
```

The tests run on `tests/fixtures/sample_zomato.csv`, 15 made-up restaurants in the raw format with all the same quirks (duplicate listings, `"4.1 /5"`, `"NEW"`, stray spaces), so they don't need the real file. CI runs them on Python 3.10 and 3.12.

## Project layout

```
zorecc/
  clean.py          raw csv → one row per restaurant
  store.py          SQLite save/load
  opportunity.py    the area × cuisine score, area profiles, idea check
  recommend.py      TF-IDF "similar places" + filtered search
  report.py         charts and a markdown summary
  site.py           exports data for the dashboard
  site_template.html
  cli.py
tests/
docs/               the built dashboard (served by GitHub Pages)
```

## Credits

Data: [Zomato Bangalore Restaurants](https://www.kaggle.com/datasets/himanshupoddar/zomato-bangalore-restaurants) by Himanshu Poddar on Kaggle. Only aggregates are published in the dashboard, not the raw data.

Originally a college project; rebuilt by [Achal Rajyaguru](https://achalrajyaguru.github.io).
