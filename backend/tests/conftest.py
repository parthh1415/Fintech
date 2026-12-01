import pytest

from hedgewise.engine import apply_change, normalize

DEMO_CURRENT = {"SPY": 8000, "XLK": 4000, "VEA": 2000, "AGG": 5000, "GLD": 1000}


@pytest.fixture
def pair():
    cur = normalize(DEMO_CURRENT, "current")
    return cur, apply_change(cur, "XLK", 40)
