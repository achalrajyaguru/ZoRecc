"""Command line entry point: `zorecc build | gaps | area | check | site | similar | find | report | sql`."""

from __future__ import annotations

import argparse
import os
import sys

import pandas as pd

from . import clean, opportunity, recommend, report, site, store

DEFAULT_DB = os.environ.get("ZORECC_DB", "zorecc.db")


def _print(df: pd.DataFrame) -> None:
    if df.empty:
        print("Nothing matched.")
        return
    df = df.copy()
    for col in ("cuisines",):
        if col in df:
            df[col] = df[col].apply(lambda xs: ", ".join(xs[:3]) + (" ..." if len(xs) > 3 else ""))
    with pd.option_context("display.width", 160, "display.max_colwidth", 40):
        print(df.to_string(index=False, na_rep="-"))


def _yes_no(text: str) -> bool:
    if text.lower() in ("yes", "y", "true"):
        return True
    if text.lower() in ("no", "n", "false"):
        return False
    raise argparse.ArgumentTypeError("expected yes or no")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="zorecc", description="Bangalore restaurant data and recommendations.")
    parser.add_argument("--db", default=DEFAULT_DB, help=f"SQLite database path (default: {DEFAULT_DB})")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("build", help="clean the raw Kaggle CSV into the database")
    p.add_argument("csv", help="path to zomato.csv")

    p = sub.add_parser("gaps", help="best cuisine x area opportunities for a new restaurant")
    p.add_argument("--area", help="only this neighbourhood")
    p.add_argument("--cuisine", help="only this cuisine")
    p.add_argument("-n", type=int, default=15)

    p = sub.add_parser("area", help="snapshot of one neighbourhood")
    p.add_argument("name")

    p = sub.add_parser("check", help='score an idea: "a <cuisine> place in <area>"')
    p.add_argument("--area", required=True)
    p.add_argument("--cuisine", required=True)
    p.add_argument("--cost", type=float, help="your planned price for two, in rupees")

    p = sub.add_parser("site", help="build the interactive dashboard (one HTML file)")
    p.add_argument("--out", default="docs", help="output folder (default: docs)")

    p = sub.add_parser("report", help="write charts and a markdown summary")
    p.add_argument("--out", default="reports", help="output folder (default: reports)")

    p = sub.add_parser("similar", help="restaurants like one you already know")
    p.add_argument("name")
    p.add_argument("-n", type=int, default=5)
    p.add_argument("--same-area", action="store_true", help="only suggest places in the same area")

    p = sub.add_parser("find", help="search by cuisine, area, budget and rating")
    p.add_argument("--cuisine")
    p.add_argument("--area")
    p.add_argument("--max-cost", type=float, help="budget for two, in rupees")
    p.add_argument("--min-rating", type=float)
    p.add_argument("--online", type=_yes_no, help="takes online orders: yes/no")
    p.add_argument("--booking", type=_yes_no, help="takes table bookings: yes/no")
    p.add_argument("-n", type=int, default=10)

    p = sub.add_parser("sql", help="run a SQL query against the database")
    p.add_argument("query")

    args = parser.parse_args(argv)
    try:
        if args.command == "build":
            df = clean.build(args.csv)
            store.save(df, args.db)
            print(f"Saved {len(df):,} restaurants to {args.db}")
        elif args.command == "gaps":
            scores = opportunity.opportunities(store.load(args.db))
            if args.area:
                scores = scores[scores["area"].str.lower() == args.area.lower()]
            if args.cuisine:
                scores = scores[scores["cuisine"].str.lower() == args.cuisine.lower()]
            cols = ["area", "cuisine", "score", "verdict", "local_count", "expected", "local_rating"]
            _print(scores.head(args.n)[cols].round({"expected": 1}))
        elif args.command == "area":
            p = opportunity.area_profile(store.load(args.db), args.name)
            print(f"{p['area']}: {p['restaurants']:,} restaurants, median ₹{p['median_cost']:,.0f} for two, "
                  f"median rating {p['median_rating']:.1f}, {p['online_share']:.0%} take online orders\n")
            print("Top cuisines:", ", ".join(f"{k} ({v})" for k, v in p["top_cuisines"].items()))
            print("Top formats: ", ", ".join(f"{k} ({v})" for k, v in p["top_types"].items()))
            print("\nBy price for two:")
            print(p["price_bands"].astype(int).to_string())
        elif args.command == "check":
            r = opportunity.check_concept(store.load(args.db), args.area, args.cuisine, cost_for_two=args.cost)
            row = r["row"]
            print(f"{row['cuisine']} in {row['area']}: score {row['score']}/100, #{r['rank']} of {r['of']} ideas")
            print(f"{row['verdict']}.")
            print(f"{row['local_count']} local places vs {row['expected']:.1f} expected from the city-wide mix.")
            if "price_position" in r:
                print(f"At ₹{args.cost:,.0f} for two: {r['price_position']}.")
            if len(r["rivals"]):
                print("\nWho you'd be up against:")
                _print(r["rivals"].head(10))
        elif args.command == "site":
            path = site.write(store.load(args.db), args.out)
            print(f"Wrote {path} ({path.stat().st_size / 1024:,.0f} KB)")
        elif args.command == "report":
            files = report.write(store.load(args.db), args.out)
            print(f"Wrote {len(files)} files to {args.out}/")
        elif args.command == "similar":
            rec = recommend.Recommender(store.load(args.db))
            _print(rec.similar(args.name, n=args.n, same_area=args.same_area))
        elif args.command == "find":
            _print(recommend.find(store.load(args.db), cuisine=args.cuisine, area=args.area,
                                  max_cost=args.max_cost, min_rating=args.min_rating,
                                  online_order=args.online, book_table=args.booking, n=args.n))
        elif args.command == "sql":
            _print(store.query(args.db, args.query))
    except (FileNotFoundError, LookupError, ValueError) as err:
        print(f"zorecc: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
