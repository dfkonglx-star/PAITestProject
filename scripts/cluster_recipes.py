"""
K-Means 食谱聚类：按食材组成把食谱自动分组。
输入  data/recipes_lite.json（先运行 prepare_data.py）
输出  data/clusters.json

运行:  python scripts/cluster_recipes.py            # 默认 K=10
       python scripts/cluster_recipes.py --k 12
       python scripts/cluster_recipes.py --scan     # 打印 K=4..14 的轮廓系数，帮助选 K
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import silhouette_score

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SEED = 42

# 自动命名：每个候选名称有一组“标志性食材”。
# 用簇中心在这些食材上的平均权重打分，再贪心地给每个簇分配一个不重复的名字；
# 分不到名字的簇用前 3 个代表食材命名。
NAME_RULES = [
    ("🧁 烘焙·蛋糕饼干", ["baking soda", "baking powder", "vanilla extract", "buttermilk"]),
    ("🍞 面包·面团", ["yeast", "flour", "milk"]),
    ("🍮 甜点·奶饮", ["vanilla extract", "powdered sugar", "nutmeg", "cream"]),
    ("🍯 果香·甜味调味", ["cinnamon", "brown sugar", "orange", "honey"]),
    ("🍅 地中海·番茄罗勒", ["olive oil", "basil", "tomato", "lemon"]),
    ("🍝 意面·碎肉芝士", ["pasta", "ground beef", "cheese"]),
    ("🥪 三明治·吐司", ["bread", "mayonnaise"]),
    ("🍗 鸡肉·酱油风味", ["chicken", "soy sauce", "chicken broth"]),
    ("🍚 米饭·高汤", ["rice", "chicken broth"]),
    ("🥔 土豆料理", ["potato"]),
    ("🧀 奶油焗烤", ["cream", "cheese", "butter"]),
    ("🥗 酱汁·腌渍", ["vinegar", "mustard", "worcestershire sauce"]),
]


def build_matrix(recipes):
    """每道菜的 required 列表视为一篇“文档”，做 TF-IDF：常见食材（butter/egg）权重被压低。"""
    vec = TfidfVectorizer(analyzer=lambda ings: ings)  # 列表直接作为 token，不再分词
    X = vec.fit_transform([r["required"] for r in recipes])  # TF-IDF 默认已做 L2 归一化
    return X, vec.get_feature_names_out()


def name_clusters(centers: np.ndarray, feats: np.ndarray) -> list[str]:
    idx = {f: i for i, f in enumerate(feats)}
    scores = []  # (分数, 簇, 名称)
    for c, center in enumerate(centers):
        for name, sig in NAME_RULES:
            cols = [idx[s] for s in sig if s in idx]
            if cols:
                scores.append((float(center[cols].mean()), c, name))
    names: dict[int, str] = {}
    used = set()
    for s, c, name in sorted(scores, reverse=True):   # 分数从高到低，贪心分配
        if c not in names and name not in used and s > 0.05:
            names[c] = name
            used.add(name)
    out = []
    for c, center in enumerate(centers):
        top = feats[np.argsort(center)[::-1][:3]]
        out.append(names.get(c, "🍽 " + " · ".join(top)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=10)
    ap.add_argument("--scan", action="store_true")
    args = ap.parse_args()

    recipes = json.loads((DATA / "recipes_lite.json").read_text(encoding="utf-8"))["recipes"]
    X, feats = build_matrix(recipes)
    print(f"特征矩阵: {X.shape[0]} 道菜 × {X.shape[1]} 种食材")

    if args.scan:
        for k in range(4, 15):
            km = KMeans(n_clusters=k, n_init=10, random_state=SEED).fit(X)
            s = silhouette_score(X, km.labels_, metric="cosine")
            print(f"K={k:2d}  silhouette={s:.4f}  sizes={np.bincount(km.labels_).tolist()}")
        return

    km = KMeans(n_clusters=args.k, n_init=10, random_state=SEED).fit(X)
    sil = silhouette_score(X, km.labels_, metric="cosine")
    names = name_clusters(km.cluster_centers_, feats)

    clusters = []
    for c in range(args.k):
        members = np.where(km.labels_ == c)[0]
        top = feats[np.argsort(km.cluster_centers_[c])[::-1][:6]].tolist()
        clusters.append({"id": c, "name": names[c], "size": int(len(members)), "top": top,
                         "examples": [recipes[i]["name"] for i in members[:3]]})
        print(f"[{c}] {names[c]:18s} {len(members):4d} 道  代表食材: {', '.join(top)}")

    out = {
        "k": args.k,
        "silhouette": round(float(sil), 4),
        "method": "TF-IDF(食材) + K-Means(k-means++, n_init=10)",
        "clusters": clusters,
        "assign": {str(r["id"]): int(l) for r, l in zip(recipes, km.labels_)},
    }
    (DATA / "clusters.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"silhouette(cosine) = {sil:.4f}  ->  saved data/clusters.json")


if __name__ == "__main__":
    main()
