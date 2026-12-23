from pathlib import Path

import pytest

from zorecc import clean

# A hand-made file in the raw Kaggle format: 15 made-up restaurants, 21 rows,
# with the same quirks as the real data (duplicate listings, "4.1 /5", "NEW",
# "-", "1,200", stray spaces in names).
SAMPLE = Path(__file__).parent / "fixtures" / "sample_zomato.csv"


@pytest.fixture
def sample_csv():
    return SAMPLE


@pytest.fixture
def restaurants():
    return clean.build(SAMPLE)
