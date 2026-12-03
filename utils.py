"""基础工具：读取数据、计算剩余天数和紧迫度（全组都会用）"""
import json
from datetime import date, timedelta
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"


def load_data():
    recipes = json.loads((DATA / "recipes_lite.json").read_text(encoding="utf-8"))
    shelf = json.loads((DATA / "shelf_life.json").read_text(encoding="utf-8"))
    edges = json.loads((DATA / "substitutes.json").read_text(encoding="utf-8"))["edges"]
    return recipes, shelf, edges


# ---------------- 紧迫度 ----------------
def days_left(expiry, today=None):
    return (expiry - (today or date.today())).days


def weight(d):
    """<=1 天（含已过期）3 分，2-3 天 2 分，>3 天 1 分"""
    if d <= 1:
        return 3.0
    if d <= 3:
        return 2.0
    return 1.0


def level(d):
    if d <= 1:
        return "urgent"
    if d <= 3:
        return "soon"
    return "fresh"


def status_text(d):
    if d < 0:
        return f"已过期 {-d} 天"
    if d == 0:
        return "今天到期"
    if d == 1:
        return "明天到期"
    return f"还有 {d} 天"


def default_expiry(name, shelf, today=None):
    return (today or date.today()) + timedelta(days=shelf.get(name, {}).get("days", 7))


def fridge_days(fridge, today=None):
    """{食材: 剩余天数}，同一种食材有多条时取最快过期的"""
    have = {}
    for item in fridge:
        d = days_left(item["expiry"], today)
        have[item["name"]] = min(d, have.get(item["name"], d))
    return have
