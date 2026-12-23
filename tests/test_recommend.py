import pytest

from zorecc.recommend import Recommender, find, weighted_rating


def test_similar_finds_the_obvious_match(restaurants):
    top = Recommender(restaurants).similar("Pasta Piazza", n=3)
    # Brew Theory shares the area, Italian/Continental and pizza; Trattoria Verde
    # is the closest pure Italian place.
    assert set(top["name"][:2]) == {"Brew Theory", "Trattoria Verde"}
    assert "Pasta Piazza" not in top["name"].tolist()


def test_similar_skips_other_branches_of_the_same_chain(restaurants):
    names = Recommender(restaurants).similar("dosa darbar", n=10)["name"].tolist()
    assert "Dosa Darbar" not in names
    assert names[0] in {"Udupi Upahar", "Cafe Filter"}


def test_similar_same_area(restaurants):
    out = Recommender(restaurants).similar("Wok Republic", n=10, same_area=True)
    assert set(out["area"]) == {"BTM"}


def test_lookup_errors(restaurants):
    rec = Recommender(restaurants)
    with pytest.raises(LookupError, match="No restaurant"):
        rec.similar("Nowhere Diner")
    with pytest.raises(LookupError, match="several"):
        rec.similar("cafe")  # Cafe Filter and New Leaf Cafe
    assert rec.similar("momo mount").shape[0] > 0  # unique partial match is fine


def test_weighted_rating_favours_well_voted_places(restaurants):
    score = weighted_rating(restaurants).set_axis(restaurants["name"])
    assert score["Brew Theory"] > score["Pasta Piazza"]
    assert score["Green Bowl"] > restaurants.loc[restaurants["name"] == "Green Bowl", "rate"].iloc[0]


def test_find_filters(restaurants):
    out = find(restaurants, cuisine="italian", max_cost=1300)
    assert out["name"].tolist() == ["Pasta Piazza"]
    out = find(restaurants, area="BTM", online_order=True)
    assert out.iloc[0]["name"] == "Biryani Bazaar"
    assert "Udupi Upahar" not in out["name"].tolist()
    assert find(restaurants, min_rating=4.5)["name"].tolist() == ["Brew Theory", "Pasta Piazza"]
    assert find(restaurants, cuisine="Klingon").empty
