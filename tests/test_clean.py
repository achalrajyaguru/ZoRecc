import math

import pytest

from zorecc.clean import load_raw, parse_cost, parse_rate, split_list


@pytest.mark.parametrize("raw, expected", [("4.1 /5", 4.1), ("4.1/5", 4.1), (" 3.9 /5 ", 3.9), ("5/5", 5.0)])
def test_parse_rate(raw, expected):
    assert parse_rate(raw) == expected


@pytest.mark.parametrize("raw", ["NEW", "-", "", "nan", "abc", "7/5"])
def test_unrated_values_become_nan(raw):
    assert math.isnan(parse_rate(raw))


def test_parse_cost_handles_thousands_separator():
    assert parse_cost("1,200") == 1200
    assert parse_cost("300") == 300
    assert math.isnan(parse_cost(""))


def test_split_list():
    assert split_list("North Indian, Chinese ,  ") == ["North Indian", "Chinese"]
    assert split_list("") == []
    assert split_list(float("nan")) == []


def test_one_row_per_restaurant(sample_csv, restaurants):
    assert len(load_raw(sample_csv)) == 21
    assert len(restaurants) == 15
    assert restaurants["id"].tolist() == list(range(1, 16))


def test_duplicate_listings_are_merged_into_meal_types(restaurants):
    pasta = restaurants[restaurants["name"] == "Pasta Piazza"].iloc[0]
    assert pasta["meal_types"] == ["Delivery", "Dine-out", "Drinks & nightlife"]


def test_branches_of_a_chain_stay_separate_and_names_are_trimmed(restaurants):
    dosa = restaurants[restaurants["name"] == "Dosa Darbar"]
    assert len(dosa) == 2  # one had a leading space in the raw file
    assert set(dosa["area"]) == {"Indiranagar", "Koramangala 5th Block"}


def test_types(restaurants):
    row = restaurants[restaurants["name"] == "Pasta Piazza"].iloc[0]
    assert row["rate"] == 4.5
    assert row["cost_for_two"] == 1200
    assert row["cuisines"] == ["Italian", "Continental"]
    assert bool(row["online_order"]) and bool(row["book_table"])
    unrated = restaurants[restaurants["name"].isin(["New Leaf Cafe", "Sugar Rush Desserts", "Udupi Upahar"])]
    assert unrated["rate"].isna().all()
    assert restaurants.loc[restaurants["name"] == "New Leaf Cafe", "dishes"].iloc[0] == []
