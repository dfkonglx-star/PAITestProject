"""推荐算法：单菜评分、缺料替代（图 + BFS）、遗传算法双菜组合"""
import random

from utils import fridge_days, weight


# ---------------- 1. 单菜评分 ----------------
def score_recipe(recipe, have):
    """Score = 匹配食材的紧迫度权重之和 / 食谱所需标准食材总数"""
    req = recipe["required"]
    used = sorted([n for n in req if n in have], key=lambda n: (have[n], n))
    if not req or not used:
        return None
    return {
        "recipe": recipe,
        "score": sum(weight(have[n]) for n in used) / len(req),
        "used": used,                                      # 冰箱里有的（快过期的在前）
        "missing": [n for n in req if n not in have],      # 还缺的
        "urgent": [n for n in used if have[n] <= 3],       # 用掉的临期食材
    }


def recommend(fridge, recipes, only_complete=False, min_match=0.0, top_n=30, today=None):
    have = fridge_days(fridge, today)
    results = []
    for r in recipes:
        m = score_recipe(r, have)
        if m is None:
            continue
        if only_complete and m["missing"]:
            continue
        if len(m["used"]) / len(r["required"]) < min_match:
            continue
        results.append(m)
    # 分数高的在前；同分时缺得少、用掉临期多的在前
    results.sort(key=lambda m: (-m["score"], len(m["missing"]), -len(m["urgent"]), m["recipe"]["id"]))
    return results[:top_n]


# ---------------- 2. 缺料替代（图 + BFS） ----------------
def build_graph(edges):
    """无向图：graph[a][b] = (相似度, 说明)"""
    graph = {}
    for e in edges:
        graph.setdefault(e["a"], {})[e["b"]] = (e["weight"], e["note"])
        graph.setdefault(e["b"], {})[e["a"]] = (e["weight"], e["note"])
    return graph


def find_substitutes(graph, missing, have, max_hops=2):
    """从缺的食材出发走 1~2 步，找冰箱里有的食材。路径相似度 = 每条边相似度相乘。
    返回按（步数少、相似度高）排序的列表。"""
    found = {}
    paths = [([missing], 1.0, [])]          # (路径, 相似度, 说明)
    for _ in range(max_hops):
        next_paths = []
        for path, score, notes in paths:
            for nb, (w, note) in graph.get(path[-1], {}).items():
                if nb in path:
                    continue
                new = (path + [nb], score * w, notes + [note])
                next_paths.append(new)
                # 先找到的步数一定更少；步数一样时留相似度高的
                if nb in have and (nb not in found or len(new[0]) == len(found[nb][0]) and new[1] > found[nb][1]):
                    found[nb] = new
        paths = next_paths
    subs = [{"missing": missing, "use": p[-1], "path": p, "score": s, "note": "；".join(x for x in n if x)}
            for p, s, n in found.values()]
    return sorted(subs, key=lambda x: (len(x["path"]), -x["score"], x["use"]))


def sub_text(s):
    hop = "直接替代" if len(s["path"]) == 2 else f"{len(s['path']) - 1} 跳替代"
    note = f"，{s['note']}" if s["note"] else ""
    return (f"缺 {s['missing']} → 可用冰箱里的 {s['use']} 替代"
            f"（{hop}：{' → '.join(s['path'])}，相似度 {s['score']:.2f}{note}）")


# ---------------- 3. 遗传算法：双菜组合 ----------------
def pair_fitness(a, b, have, qty):
    """适应度 = 两道菜用掉的食材紧迫度之和（同一种只算一次）
              + 6 × 临期食材覆盖率 − 合计缺料数 − 1.5 × 库存冲突数"""
    used = set(a["used"]) | set(b["used"])
    missing = sorted(set(a["missing"]) | set(b["missing"]))
    conflicts = sorted(n for n in set(a["used"]) & set(b["used"]) if qty.get(n, 1) < 2)  # 两道都要但只有 1 份
    all_urgent = [n for n in have if have[n] <= 3]
    rescued = sorted((n for n in used if have[n] <= 3), key=lambda n: (have[n], n))
    coverage = len(rescued) / len(all_urgent) if all_urgent else 0
    fit = sum(weight(have[n]) for n in used) + 6 * coverage - len(missing) - 1.5 * len(conflicts)
    return fit, {"rescued": rescued, "missing": missing, "conflicts": conflicts}


def ga_best_pair(fridge, recipes, pool_size=300, pop_size=80, generations=120,
                 mutation_rate=0.25, seed=42, today=None):
    """个体 = [i, j]，表示候选池里的两道菜。
    每一代：精英保留 2 个 -> 锦标赛选择父母 -> 交叉 -> 变异 -> 重复的个体换成随机个体（保持多样性）"""
    have = fridge_days(fridge, today)
    qty = {}
    for item in fridge:
        qty[item["name"]] = qty.get(item["name"], 0) + item["qty"]
    pool = recommend(fridge, recipes, top_n=pool_size, today=today)   # 候选池 = 单菜前 N 名
    n = len(pool)
    if n < 2:
        return None

    rng = random.Random(seed)
    cache = {}

    def fit(ind):
        k = tuple(sorted(ind))
        if k not in cache:
            cache[k] = pair_fitness(pool[k[0]], pool[k[1]], have, qty)
        return cache[k][0]

    def random_ind():
        return rng.sample(range(n), 2)

    def tournament(pop):
        return max(rng.sample(pop, 3), key=fit)

    pop = [random_ind() for _ in range(max(pop_size, 4))]
    history = []
    for _ in range(generations):
        pop.sort(key=fit, reverse=True)
        history.append(fit(pop[0]))
        children = [list(p) for p in pop[:2]]                  # 精英保留
        seen = {tuple(sorted(c)) for c in children}
        while len(children) < len(pop):
            p1, p2 = tournament(pop), tournament(pop)
            child = [p1[0], p2[1]] if rng.random() < 0.9 else list(p1)   # 交叉：各拿一道菜
            if rng.random() < mutation_rate:                               # 变异：随机换一道菜
                child[rng.randrange(2)] = rng.randrange(n)
            if child[0] == child[1] or tuple(sorted(child)) in seen:
                child = random_ind()                                       # 重复了就换随机个体
            seen.add(tuple(sorted(child)))
            children.append(child)
        pop = children
    pop.sort(key=fit, reverse=True)
    history.append(fit(pop[0]))

    i, j = sorted(pop[0])
    f, info = cache[(i, j)]
    return {"a": pool[i], "b": pool[j], "fitness": f, "history": history, "evaluations": len(cache), **info}
