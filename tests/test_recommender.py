"""单元测试：python -m pytest -q"""
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import detector
from recommender import build_graph, find_substitutes, ga_best_pair, pair_fitness, recommend, score_recipe
from utils import fridge_days, load_data, weight

TODAY = date(2026, 12, 3)


def item(name, days, qty=1):
    return {"name": name, "qty": qty, "expiry": TODAY + timedelta(days=days)}


def rec(rid, *req):
    return {"id": rid, "name": f"r{rid}", "required": sorted(req)}


def brute_force(fridge, recipes):
    """穷举所有两两组合，用来检验遗传算法"""
    have = fridge_days(fridge, TODAY)
    qty = {x["name"]: x["qty"] for x in fridge}
    pool = recommend(fridge, recipes, top_n=300, today=TODAY)
    return max(pair_fitness(pool[i], pool[j], have, qty)[0]
               for i in range(len(pool)) for j in range(i + 1, len(pool)))


# ---------- 单菜评分 ----------
def test_weight():
    assert [weight(d) for d in [-3, 0, 1, 2, 3, 4, 30]] == [3, 3, 3, 2, 2, 1, 1]


def test_score_formula():
    # milk 1天(3) + egg 2天(2) + bread 5天(1) = 6，除以 4 种
    m = score_recipe(rec(1, "milk", "egg", "bread", "flour"), {"milk": 1, "egg": 2, "bread": 5})
    assert m["score"] == 6 / 4
    assert m["missing"] == ["flour"]
    assert m["used"] == ["milk", "egg", "bread"]   # 快过期的在前
    assert m["urgent"] == ["milk", "egg"]


def test_ranking():
    fridge = [item("milk", 0), item("cheese", 10)]
    recipes = [rec(1, "cheese", "bread"), rec(2, "milk", "bread"), rec(3, "cheese", "milk")]
    # r3 = (1+3)/2 = 2.0，r2 = 3/2 = 1.5，r1 = 1/2 = 0.5
    assert [m["recipe"]["id"] for m in recommend(fridge, recipes, today=TODAY)] == [3, 2, 1]


def test_filters():
    fridge = [item("egg", 1), item("milk", 2)]
    recipes = [rec(1, "egg", "milk"), rec(2, "egg", "milk", "flour"), rec(3, "egg", "a", "b", "c")]
    assert [m["recipe"]["id"] for m in recommend(fridge, recipes, only_complete=True, today=TODAY)] == [1]
    assert {m["recipe"]["id"] for m in recommend(fridge, recipes, min_match=0.5, today=TODAY)} == {1, 2}


def test_edge_cases():
    assert recommend([], [rec(1, "egg")], today=TODAY) == []                 # 空冰箱
    assert recommend([item("tofu", 1)], [rec(1, "egg")], today=TODAY) == []  # 没有重合
    assert fridge_days([item("egg", 5), item("egg", 1)], TODAY) == {"egg": 1}  # 重复食材取最急的
    assert recommend([item("egg", -5)], [rec(1, "egg")], today=TODAY)[0]["score"] == 3  # 过期也算最急


# ---------- 缺料替代 ----------
EDGES = [{"a": "milk", "b": "soy milk", "weight": 0.9, "note": ""},
         {"a": "milk", "b": "yogurt", "weight": 0.7, "note": ""},
         {"a": "buttermilk", "b": "milk", "weight": 0.8, "note": ""}]


def test_substitute_one_and_two_hops():
    g = build_graph(EDGES)
    s = find_substitutes(g, "milk", {"yogurt"})
    assert s[0]["path"] == ["milk", "yogurt"]
    assert find_substitutes(g, "yogurt", {"milk"})[0]["use"] == "milk"        # 双向
    s = find_substitutes(g, "buttermilk", {"soy milk"})                       # 两跳
    assert s[0]["path"] == ["buttermilk", "milk", "soy milk"]
    assert abs(s[0]["score"] - 0.72) < 1e-9
    assert find_substitutes(g, "buttermilk", {"soy milk"}, max_hops=1) == []
    assert find_substitutes(g, "butter", {"milk"}) == []                      # 没有关系


def test_substitute_order():
    g = build_graph(EDGES)
    s = find_substitutes(g, "buttermilk", {"milk", "soy milk", "yogurt"})
    assert [x["use"] for x in s] == ["milk", "soy milk", "yogurt"]           # 一跳优先，再按相似度


# ---------- 遗传算法 ----------
FRIDGE = [item("milk", 1), item("tomato", 1), item("egg", 2), item("chicken", 2), item("bread", 4), item("cheese", 6)]
RECIPES = [rec(1, "milk", "egg"), rec(2, "tomato", "chicken"), rec(3, "milk", "egg", "flour"),
           rec(4, "egg", "tomato", "x", "y"), rec(5, "bread", "cheese"), rec(6, "chicken", "tomato", "z"),
           rec(7, "cheese", "q"), rec(8, "bread", "w", "v")]


def test_pair_fitness():
    have = fridge_days(FRIDGE, TODAY)
    m = {r["id"]: score_recipe(r, have) for r in RECIPES}
    f12, info12 = pair_fitness(m[1], m[2], have, {"egg": 1})
    f13, info13 = pair_fitness(m[1], m[3], have, {"egg": 1})
    f14, info14 = pair_fitness(m[1], m[4], have, {"egg": 1})
    assert info12["missing"] == [] and info12["conflicts"] == []
    assert info13["missing"] == ["flour"]
    assert info14["conflicts"] == ["egg"]          # 两道都要 egg 但只有 1 个
    assert f12 > f13 and f12 > f14


def test_ga_small():
    res = ga_best_pair(FRIDGE, RECIPES, pop_size=20, generations=30, seed=1, today=TODAY)
    assert {res["a"]["recipe"]["id"], res["b"]["recipe"]["id"]} == {1, 2}
    assert res["fitness"] == brute_force(FRIDGE, RECIPES)
    assert res["history"] == sorted(res["history"])   # 有精英保留，最好成绩不会变差
    again = ga_best_pair(FRIDGE, RECIPES, pop_size=20, generations=30, seed=1, today=TODAY)
    assert again["history"] == res["history"]          # 同一个种子结果一样
    assert ga_best_pair([item("egg", 1)], [rec(1, "egg")], today=TODAY) is None   # 不够两道菜


def test_ga_real_data():
    recipes = load_data()[0]["recipes"]
    fridge = [item("egg", 2, 6), item("milk", 1), item("tomato", 1, 3), item("bread", 4),
              item("cheese", 5), item("chicken", 1), item("onion", 3, 2)]
    res = ga_best_pair(fridge, recipes, today=TODAY)
    assert res["a"]["recipe"]["id"] != res["b"]["recipe"]["id"]
    assert res["fitness"] == brute_force(fridge, recipes)


# ---------- 识别 ----------
def test_detector():
    vocab = {"egg", "bell pepper", "green onion", "apple", "tomato", "strawberry"}
    assert detector.to_standard("Eggs", vocab) == "egg"
    assert detector.to_standard("strawberries", vocab) == "strawberry"
    assert detector.to_standard("capsicum", vocab) == "bell pepper"
    assert detector.to_standard("spring_onion", vocab) == "green onion"
    assert detector.to_standard("tomatoes", vocab) == "tomato"
    assert detector.to_standard("red apple", vocab) == "apple"
    assert detector.to_standard("plastic_bag", vocab) is None
    result = detector.count(["egg", "Eggs", "tomato", "egg", "bag"], [0.9, 0.8, 0.7, 0.1, 0.9], vocab)
    assert {d["name"]: d["qty"] for d in result} == {"egg": 2, "tomato": 1, None: 1}   # 0.1 太低被丢掉
    fake = detector.simulate({"egg", "tomato", "milk", "onion", "carrot", "chicken"}, seed=3)
    assert any(d["name"] is None for d in fake) and all(d["qty"] >= 1 for d in fake)
