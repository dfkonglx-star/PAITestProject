"""utils.py 的单元测试"""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from utils import days_left, default_expiry, fridge_days, level, load_data, status_text, weight

TODAY = date(2026, 12, 5)


def test_days_left():
    assert days_left(date(2026, 12, 5), TODAY) == 0
    assert days_left(date(2026, 12, 8), TODAY) == 3
    assert days_left(date(2026, 12, 3), TODAY) == -2


def test_weight_and_level_boundaries():
    for d, w, lv in [(-2, 3.0, "urgent"), (0, 3.0, "urgent"), (1, 3.0, "urgent"),
                     (2, 2.0, "soon"), (3, 2.0, "soon"), (4, 1.0, "fresh"), (30, 1.0, "fresh")]:
        assert weight(d) == w
        assert level(d) == lv


def test_status_text():
    assert status_text(-2) == "已过期 2 天"
    assert status_text(0) == "今天到期"
    assert status_text(1) == "明天到期"
    assert status_text(5) == "还有 5 天"


def test_default_expiry():
    shelf = {"milk": {"days": 5}}
    assert default_expiry("milk", shelf, TODAY) == date(2026, 12, 10)
    assert default_expiry("not in table", shelf, TODAY) == date(2026, 12, 12)   # 默认 7 天


def test_fridge_days_takes_earliest():
    fridge = [{"name": "milk", "qty": 1, "expiry": date(2026, 12, 9)},
              {"name": "milk", "qty": 1, "expiry": date(2026, 12, 6)},
              {"name": "egg", "qty": 6, "expiry": date(2026, 12, 3)}]
    assert fridge_days(fridge, TODAY) == {"milk": 1, "egg": -2}
    assert fridge_days([], TODAY) == {}


def test_load_data_format():
    recipes, shelf, edges = load_data()
    assert len(recipes["recipes"]) == 2500
    assert all(name in shelf for name in recipes["vocab"])          # 词库每个词都有保质期
    for r in recipes["recipes"]:
        assert 2 <= len(r["required"]) <= 8
        assert set(r["required"]) <= set(recipes["vocab"])
        assert len(r["steps"]) >= 2
    assert len(edges) >= 50
