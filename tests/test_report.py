from zorecc import report


def test_summary_counts_cuisines_individually(restaurants):
    s = report.summarize(restaurants)
    assert s["restaurants"] == 15
    # "South Indian" is part of several comma lists; the old script never counted it.
    assert s["top_cuisines"]["South Indian"] == 5


def test_write_produces_charts_and_summary(tmp_path, restaurants):
    files = report.write(restaurants, tmp_path)
    names = {f.name for f in files}
    assert {"summary.md", "top_cuisines.png", "ratings.png", "areas.png"} <= names
    assert all(f.stat().st_size > 0 for f in files)
    text = (tmp_path / "summary.md").read_text()
    assert "| Restaurants (unique name + address) | 15 |" in text
