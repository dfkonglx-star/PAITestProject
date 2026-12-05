"""
数据清洗主流程：raw_data/ -> data/
调用 clean_names.py（统一食材名）、shelf_life.py（保质期）、substitutes.py（替代关系），
生成 recipes_lite.json、shelf_life.json、substitutes.json
运行：python scripts/prepare_data.py
"""
import ast
import json
import random
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

from clean_names import STAPLES, canonicalize
from shelf_life import build_shelf_life, load_foodkeeper
from substitutes import build_substitutes

sys.stdout.reconfigure(encoding="utf-8")   # Windows 终端显示中文
sys.stderr.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw_data"
OUT = ROOT / "data"

VOCAB_SIZE = 280        # 标准词库大小
MAX_REQUIRED = 8        # 每道菜最多需要几种标准食材
N_RECIPES = 2500        # 最后保留多少道菜
SEED = 42


def parse_list(x):
    """把 csv 里的字符串 \"['a', 'b']\" 解析成列表；解析失败返回 []"""
    try:
        v = ast.literal_eval(x)
        return [str(t).strip() for t in v if str(t).strip()] if isinstance(v, list) else []
    except (ValueError, SyntaxError):
        return []


def find_recipe_csv():
    """扫描 csv，按列名找出食谱表（列名可以是 name/title、steps/directions、ingredients）"""
    names = {"name": ["name", "title"], "id": ["id", "recipe_id"], "minutes": ["minutes", "total_time"],
             "steps": ["steps", "directions", "instructions"], "ingredients": ["ingredients"],
             "description": ["description"]}
    for f in sorted(RAW.glob("*.csv"), key=lambda p: -p.stat().st_size):
        cols = list(pd.read_csv(f, nrows=0).columns)
        print(f"扫描 {f.name}：列 = {cols}")
        found = {role: c for role, opts in names.items() for c in cols if c.lower() in opts}
        if {"name", "steps", "ingredients"} <= found.keys():
            return f, found
    sys.exit("raw_data/ 里没有找到食谱 csv（需要 name / steps / ingredients 列）")


def main():
    """完整清洗流程：读 csv -> 统一食材名 -> 建词库 -> 保质期/替代表 -> 筛选 -> 写 3 个 JSON"""
    OUT.mkdir(exist_ok=True)
    csv, cols = find_recipe_csv()
    df = pd.read_csv(csv, usecols=list(cols.values())).rename(columns={v: k for k, v in cols.items()})
    n_raw = len(df)
    df = df.dropna(subset=["name", "steps", "ingredients"])
    if "id" not in df:
        df["id"] = range(len(df))
    if "minutes" in df:
        df = df[(df["minutes"] > 0) & (df["minutes"] <= 240)]
    print(f"食谱：原始 {n_raw} 条，基础过滤后 {len(df)} 条")

    # 标准化每道菜的食材，统计频率
    cache, canon, freq = {}, [], Counter()
    for ings in df["ingredients"]:
        s = set()
        for raw in parse_list(ings):
            if raw not in cache:
                cache[raw] = canonicalize(raw)
            s.update(cache[raw])
        canon.append(s)
        freq.update(s)
    top = [n for n, _ in freq.most_common(VOCAB_SIZE)]
    recipe_vocab = set(top) | STAPLES
    edges = build_substitutes()
    vocab = recipe_vocab | {e["a"] for e in edges} | {e["b"] for e in edges}
    print(f"原始食材写法 {len(cache)} 种 -> 标准化后 {len(freq)} 种 -> 词库 {len(vocab)} 个"
          f"（高频 {len(recipe_vocab)} + 替代表补充 {len(vocab) - len(recipe_vocab)}）")

    shelf, no_shelf = build_shelf_life(vocab, load_foodkeeper())

    # 筛选：逐个条件检查，并记录每一步还剩多少道
    keep, left = [], Counter()
    for row, s in zip(df.itertuples(index=False), canon):
        required = sorted(s - STAPLES)
        steps = parse_list(row.steps)
        if not (s and s <= recipe_vocab):
            continue
        left["1"] += 1
        if not 2 <= len(required) <= MAX_REQUIRED:
            continue
        left["2"] += 1
        if len(steps) < 2:
            continue
        left["3"] += 1
        if not any(shelf[x]["days"] <= 14 for x in required):
            continue
        left["4"] += 1
        desc = getattr(row, "description", "")
        keep.append({"id": int(row.id), "name": " ".join(str(row.name).split()),
                     "minutes": int(getattr(row, "minutes", 0) or 0), "required": required,
                     "staples": sorted(s & STAPLES), "steps": steps,
                     "description": desc.strip()[:240] if isinstance(desc, str) else ""})
    print("筛选过程：")
    print(f"  ① 食材全在词库：剩 {left['1']} 条")
    print(f"  ② 需要 2-{MAX_REQUIRED} 种食材：剩 {left['2']} 条")
    print(f"  ③ 至少 2 步：剩 {left['3']} 条")
    print(f"  ④ 至少一种易坏食材（<=14 天）：剩 {left['4']} 条")
    random.Random(SEED).shuffle(keep)
    recipes = sorted(keep[:N_RECIPES], key=lambda r: r["id"])
    print(f"符合条件的食谱 {len(keep)} 条，保留 {len(recipes)} 条")

    meta = {"source_csv": csv.name, "raw_rows": n_raw, "candidates": len(keep)}
    (OUT / "recipes_lite.json").write_text(json.dumps(
        {"meta": meta, "staples": sorted(STAPLES), "vocab": sorted(vocab), "recipes": recipes},
        ensure_ascii=False), encoding="utf-8")
    (OUT / "shelf_life.json").write_text(json.dumps(shelf, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "substitutes.json").write_text(json.dumps({"edges": edges}, ensure_ascii=False, indent=1),
                                          encoding="utf-8")
    print(f"已保存：{len(recipes)} 道菜，{len(shelf)} 条保质期，{len(edges)} 条替代关系")

    # 告诉用户还缺什么数据
    fresh = [n for n in no_shelf if shelf[n]["days"] == 7]
    print(f"\n[还差的数据] {len(no_shelf)} 个食材没有 FoodKeeper 数据，用了默认天数。"
          f"其中 {len(no_shelf) - len(fresh)} 个是干货/调料（默认 180 天，问题不大），"
          f"下面 {len(fresh)} 个是易坏食材（默认 7 天），建议在 scripts/shelf_life.py 的 OVERRIDES 里手动补：\n  " + ", ".join(fresh))
    if not (RAW / "yolo_dataset" / "data.yaml").exists():
        print("[还差的数据] raw_data/yolo_dataset/data.yaml 不存在，拍照识别模型还不能训练")


if __name__ == "__main__":
    main()
