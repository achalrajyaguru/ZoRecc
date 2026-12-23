import pytest

from zorecc import opportunity as op

# The sample is tiny, so loosen the size thresholds meant for the real data.
SMALL = {"min_city_count": 2, "min_area_count": 3, "min_expected": 0.5}


@pytest.fixture
def scores(restaurants):
    return op.opportunities(restaurants, **SMALL)


def test_scores_are_percent_like_and_sorted(scores):
    assert scores["score"].between(0, 100).all()
    assert scores["score"].is_monotonic_decreasing
    assert scores["verdict"].notna().all()


def test_every_area_cuisine_pair_is_scored_even_with_no_local_places(restaurants, scores):
    areas = restaurants["area"].nunique()
    cuisines = scores["cuisine"].nunique()
    assert len(scores) <= areas * cuisines
    italian_btm = scores[(scores["area"] == "BTM") & (scores["cuisine"] == "Italian")]
    assert italian_btm["local_count"].tolist() == [0]


def test_expected_count_follows_city_share(restaurants, scores):
    # South Indian: 5 of 15 restaurants city-wide; BTM has 4 restaurants.
    row = scores[(scores["area"] == "BTM") & (scores["cuisine"] == "South Indian")].iloc[0]
    assert row["expected"] == pytest.approx(4 * 5 / 15)
    assert row["local_count"] == 1  # Udupi Upahar


def test_price_fit_holds_back_pricey_cuisines(scores):
    # Italian (median 1,400 for two) in BTM (median 350) is empty but a poor fit.
    row = scores[(scores["area"] == "BTM") & (scores["cuisine"] == "Italian")].iloc[0]
    assert row["price_fit"] < -1
    assert row["verdict"] != "Gap: people love it, few places serve it here"


def test_verdicts():
    base = {"expected": 10, "city_rating": 4.0, "appetite": 0.5, "price_fit": 0.0}
    assert op.verdict({**base, "local_count": 2, "local_rating": 3.9}).startswith("Gap: people love it")
    assert op.verdict({**base, "local_count": 2, "local_rating": 3.9, "price_fit": -1.2}).startswith("Gap, but pricier")
    assert op.verdict({**base, "local_count": 2, "local_rating": 3.9, "appetite": -0.3}).startswith("Open field")
    assert op.verdict({**base, "local_count": 12, "local_rating": 3.5}).startswith("Crowded, but")
    assert op.verdict({**base, "local_count": 12, "local_rating": 4.3}) == "Crowded with strong players"


def test_check_concept_lists_rivals_by_votes(restaurants):
    result = op.check_concept(restaurants, "Koramangala 5th Block", "tibetan", cost_for_two=350, **SMALL)
    assert result["rivals"]["name"].tolist() == ["Momo Mountain"]
    assert result["price_position"] == "100% of local Tibetan places charge less, 0% charge more"
    assert 1 <= result["rank"] <= result["of"]


def test_check_concept_unknown(restaurants):
    with pytest.raises(LookupError):
        op.check_concept(restaurants, "Atlantis", "Italian", **SMALL)


def test_area_profile(restaurants):
    p = op.area_profile(restaurants, "indiranagar")
    assert p["restaurants"] == 5
    assert p["price_bands"]["restaurants"].sum() == 5
    with pytest.raises(LookupError, match="Try one of"):
        op.area_profile(restaurants, "Atlantis")
