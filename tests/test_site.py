import json
import re

from zorecc import site

SMALL = {"min_city_count": 2, "min_area_count": 3, "min_expected": 0.5}


def test_build_data_is_compact_and_consistent(restaurants):
    data = site.build_data(restaurants, **SMALL)
    assert data["meta"]["restaurants"] == 15
    assert len(data["scores"]) == data["meta"]["pairs"]
    for row in data["scores"]:
        assert 0 <= row[0] < len(data["areas"]) and 0 <= row[1] < len(data["cuisines"])
        assert all(0 <= i < len(data["rivals"]) for i in row[-1])
    # Rivals are sorted by votes, so the first rival is the most voted local place.
    first = data["scores"][0]
    votes = [data["rivals"][i][3] for i in first[-1]]
    assert votes == sorted(votes, reverse=True)


def test_write_embeds_data_in_one_html_file(tmp_path, restaurants):
    path = site.write(restaurants, tmp_path, **SMALL)
    html = path.read_text()
    assert site.PLACEHOLDER not in html
    blob = re.search(r"const D = (\{.*?\});\n", html, re.S).group(1)
    assert json.loads(blob)["meta"]["areas"] == 3
    assert "http://" not in html.replace("http://www.w3.org", "")  # no third-party requests
