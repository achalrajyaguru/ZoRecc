import pandas as pd
import pytest

from zorecc import store


def test_round_trip(tmp_path, restaurants):
    db = tmp_path / "z.db"
    store.save(restaurants, db)
    back = store.load(db)
    pd.testing.assert_frame_equal(back[restaurants.columns], restaurants, check_dtype=False)


def test_list_columns_are_queryable_with_sql(tmp_path, restaurants):
    db = tmp_path / "z.db"
    store.save(restaurants, db)
    result = store.query(
        db,
        "SELECT r.name FROM restaurants r JOIN restaurant_cuisines c ON c.restaurant_id = r.id "
        "WHERE c.cuisine = ? ORDER BY r.name",
        ("Italian",),
    )
    assert result["name"].tolist() == ["Brew Theory", "Pasta Piazza", "Trattoria Verde"]


def test_save_replaces_existing_database(tmp_path, restaurants):
    db = tmp_path / "z.db"
    store.save(restaurants, db)
    store.save(restaurants.head(3), db)
    assert len(store.load(db)) == 3
    assert not list(tmp_path.glob("*.tmp"))


def test_missing_database_has_a_helpful_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="zorecc build"):
        store.load(tmp_path / "nope.db")
