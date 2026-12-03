"""PantryWise 主界面   运行：streamlit run app.py"""
import json
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

import detector
from recommender import build_graph, find_substitutes, ga_best_pair, recommend, sub_text
from utils import days_left, default_expiry, fridge_days, level, load_data, status_text

ROOT = Path(__file__).resolve().parent
FRIDGE_FILE = ROOT / "user_data" / "fridge.json"
CLUSTER_FILE = ROOT / "data" / "clusters.json"
SAMPLE = [("egg", 6, 2), ("milk", 1, 1), ("tomato", 3, 1), ("bread", 1, 4), ("cheese", 1, 5)]
TAGS = {"urgent": ("red", "已过期 / 1天内临期"), "soon": ("orange", "2-3天临期"), "fresh": ("green", "新鲜")}
STORAGE = {"fridge": "冷藏", "pantry": "常温", "freezer": "冷冻"}

st.set_page_config(page_title="PantryWise", page_icon="🥚", layout="wide")


@st.cache_data
def get_data():
    recipes, shelf, edges = load_data()
    clusters = json.loads(CLUSTER_FILE.read_text(encoding="utf-8")) if CLUSTER_FILE.exists() else None
    return recipes, shelf, edges, clusters


data, SHELF, EDGES, CLUSTERS = get_data()
RECIPES = data["recipes"]
VOCAB = sorted(set(data["vocab"]) - set(data["staples"]))
GRAPH = build_graph(EDGES)
CLUSTER_NAMES = {c["id"]: c["name"] for c in CLUSTERS["clusters"]} if CLUSTERS else {}


# ---------------- 冰箱数据（保存在本地 json） ----------------
def load_fridge():
    if not FRIDGE_FILE.exists():
        return []
    items = json.loads(FRIDGE_FILE.read_text(encoding="utf-8"))
    return [{"name": x["name"], "qty": x["qty"], "expiry": date.fromisoformat(x["expiry"])} for x in items]


def save_fridge(items):
    """保存并刷新页面"""
    items.sort(key=lambda x: x["expiry"])
    st.session_state.fridge = items
    st.session_state.pop("pair", None)   # 冰箱变了，之前的双菜结果作废
    FRIDGE_FILE.parent.mkdir(exist_ok=True)
    FRIDGE_FILE.write_text(json.dumps([{**x, "expiry": x["expiry"].isoformat()} for x in items], indent=1),
                           encoding="utf-8")
    st.rerun()


def add_items(new_items):
    """名字和到期日都一样的就合并数量"""
    items = [dict(x) for x in st.session_state.fridge]
    for new in new_items:
        same = [x for x in items if x["name"] == new["name"] and x["expiry"] == new["expiry"]]
        if same:
            same[0]["qty"] += new["qty"]
        else:
            items.append(new)
    save_fridge(items)


if "fridge" not in st.session_state:
    st.session_state.fridge = load_fridge()
fridge = st.session_state.fridge
have = fridge_days(fridge)


def tag(name, d):
    return f":{TAGS[level(d)][0]}-badge[{name} · {status_text(d)}]"


def recipe_card(m, rank):
    r = m["recipe"]
    subs = {x: find_substitutes(GRAPH, x, have) for x in m["missing"]}
    subs = {x: s for x, s in subs.items() if s}
    with st.container(border=True):
        st.markdown(f"#### #{rank} {r['name'].title()}")
        info = f"**得分 {m['score']:.2f}** · 匹配 {len(m['used'])}/{len(r['required'])} · ⏱ {r['minutes']} 分钟"
        if CLUSTERS and str(r["id"]) in CLUSTERS["assign"]:
            info += " · " + CLUSTER_NAMES[CLUSTERS["assign"][str(r["id"])]]
        st.markdown(info)
        if m["urgent"]:
            st.markdown("🔥 **消耗临期：** " + " ".join(tag(n, have[n]) for n in m["urgent"]))
        if m["missing"]:
            st.markdown(f"🛒 **缺 {len(m['missing'])} 种：** "
                        + "、".join(x + (" 🔁" if x in subs else "") for x in m["missing"]))
        else:
            st.markdown(":green-badge[✅ 现有食材就能做]")
        with st.expander("详情：步骤 / 缺料替代"):
            for lst in subs.values():
                warn = f"（这道菜本来就要用 {lst[0]['use']}，注意分量够不够）" if lst[0]["use"] in m["used"] else ""
                st.success("🔁 " + sub_text(lst[0]) + warn)
            if r["staples"]:
                st.caption("另需常备调料：" + ", ".join(r["staples"]))
            st.markdown("\n".join(f"{i}. {s}" for i, s in enumerate(r["steps"], 1)))


# ---------------- 页面 ----------------
st.title("🥚 PantryWise · 临期优先食谱助手")
st.warning("🇲🇾 **马来西亚本地化提示：** 默认保存天数参考 USDA FoodKeeper。马来西亚常年高温高湿，"
           "开封或易腐食材请结合实际状态（气味、外观）尽早食用，保质期仅供参考。")

tab1, tab2, tab3, tab4 = st.tabs(["🧊 我的冰箱", "📷 拍照识食材", "🍳 单菜推荐", "🍱 双菜防浪费组合"])

# ---------- 1. 我的冰箱 ----------
with tab1:
    left, right = st.columns([2, 3], gap="large")
    with left:
        c1, c2 = st.columns(2)
        if c1.button("✨ 一键填入示例冰箱", width="stretch"):
            save_fridge([{"name": n, "qty": q, "expiry": date.today() + timedelta(days=d)} for n, q, d in SAMPLE])
        if c2.button("🗑 清空冰箱", width="stretch"):
            save_fridge([])
        with st.container(border=True):
            name = st.selectbox("食材（可输入搜索）", VOCAB, index=None, placeholder="例如 egg / chicken / tofu")
            c1, c2 = st.columns(2)
            qty = c1.number_input("数量", 1, 99, 1)
            if name:
                # key 跟着食材变，选新食材时会自动填建议到期日
                expiry = c2.date_input("到期日", default_expiry(name, SHELF), key=f"exp_{name}")
                info = SHELF[name]
                st.caption(f"建议{STORAGE[info['storage']]}约 {info['days']} 天（{info['source']}）{info['tip']}")
            else:
                expiry = c2.date_input("到期日", date.today() + timedelta(days=7), disabled=True)
            if st.button("➕ 加入冰箱", type="primary", disabled=not name):
                add_items([{"name": name, "qty": int(qty), "expiry": expiry}])
        st.caption("厨房常备（不算缺料）：" + ", ".join(data["staples"]))

    with right:
        st.markdown(" ".join(f":{c}-badge[{t}]" for c, t in TAGS.values()))
        if not fridge:
            st.info("冰箱是空的，可以先点「一键填入示例冰箱」。")
        for i, item in enumerate(fridge):
            d = days_left(item["expiry"])
            color, text = TAGS[level(d)]
            c = st.columns([3, 1, 2, 4, 1], vertical_alignment="center")
            c[0].markdown(f"**{item['name']}**")
            c[1].write(f"x{item['qty']}")
            c[2].write(str(item["expiry"]))
            c[3].markdown(f":{color}-badge[{text}] {status_text(d)}")
            if c[4].button("✖", key=f"del{i}"):
                save_fridge(fridge[:i] + fridge[i + 1:])

# ---------- 2. 拍照识别 ----------
with tab2:
    ready, msg = detector.status()
    (st.success if ready else st.info)(msg)
    photo = st.file_uploader("上传冰箱/食材照片", type=["jpg", "jpeg", "png"])
    c1, c2 = st.columns(2)
    result = None
    if c1.button("🔍 识别图片", disabled=not (ready and photo), width="stretch"):
        from PIL import Image
        result, boxed = detector.detect(Image.open(photo).convert("RGB"), set(VOCAB))
        st.image(boxed, caption="识别结果")
    if c2.button("🎲 模拟拍照识别", width="stretch"):
        result = detector.simulate(set(VOCAB))
    if result is not None:
        st.session_state.detected = pd.DataFrame([{
            "导入": d["name"] is not None, "食材": d["name"], "模型标签": d["label"], "数量": d["qty"],
            "到期日": default_expiry(d["name"], SHELF) if d["name"] else date.today() + timedelta(days=7),
            "置信度": round(d["conf"], 2)} for d in result])
        st.session_state.editor_id = st.session_state.get("editor_id", 0) + 1

    if "detected" in st.session_state:
        st.markdown("**确认列表**：勾选要导入的，可以改名字、数量和到期日。对不上词库的标签默认不勾选。")
        table = st.data_editor(st.session_state.detected, hide_index=True, width="stretch",
                               key=f"editor{st.session_state.editor_id}",
                               column_config={"食材": st.column_config.SelectboxColumn(options=VOCAB),
                                              "模型标签": st.column_config.TextColumn(disabled=True),
                                              "置信度": st.column_config.NumberColumn(disabled=True)})
        chosen = table[table["导入"] & table["食材"].notna()]
        if st.button(f"📥 一键导入冰箱（{len(chosen)} 项）", type="primary", disabled=chosen.empty):
            del st.session_state.detected
            add_items([{"name": r["食材"], "qty": int(r["数量"]), "expiry": pd.Timestamp(r["到期日"]).date()}
                       for _, r in chosen.iterrows()])

# ---------- 3. 单菜推荐 ----------
with tab3:
    c1, c2, c3 = st.columns([2, 2, 1])
    only_complete = c1.toggle("只看现有食材就能做的（缺 0 种）")
    min_match = c2.slider("最小匹配度（%）", 0, 100, 0, 10) / 100
    top_n = c3.selectbox("显示数量", [10, 20, 50], index=1)
    pool = RECIPES
    if CLUSTERS:   # 可选：K-Means 菜式分类（scripts/cluster_recipes.py 生成）
        picked = st.multiselect("菜式分类（不选 = 全部）", list(CLUSTER_NAMES), format_func=CLUSTER_NAMES.get)
        if picked:
            pool = [r for r in RECIPES if CLUSTERS["assign"].get(str(r["id"])) in picked]
    st.caption("得分 = 匹配食材的紧迫度之和 ÷ 所需食材数（≤1 天 ×3，2-3 天 ×2，>3 天 ×1）")
    matches = recommend(fridge, pool, only_complete, min_match, top_n)
    if not fridge:
        st.info("先往冰箱里加点食材吧。")
    elif not matches:
        st.warning("没有符合条件的食谱，试试关掉筛选或者多加几种食材。")
    cols = st.columns(2)
    for i, m in enumerate(matches):
        with cols[i % 2]:
            recipe_card(m, i + 1)

# ---------- 4. 双菜组合（遗传算法） ----------
with tab4:
    st.markdown("用 **遗传算法** 找两道不重复的菜，让它们加起来尽量多地用掉临期食材、缺料少、不抢同一份库存。")
    c1, c2, _ = st.columns([1, 1, 2])
    pop_size = c1.number_input("种群大小", 10, 300, 80, 10)
    generations = c2.number_input("迭代代数", 10, 500, 120, 10)
    if st.button("🧬 生成双菜防浪费组合（遗传算法）", type="primary", disabled=not fridge):
        st.session_state.pair = ga_best_pair(fridge, RECIPES, pop_size=pop_size, generations=generations)
    if "pair" in st.session_state:
        res = st.session_state.pair
        if res is None:
            st.warning("能匹配的食谱不到两道，请先多加点食材。")
        else:
            n_urgent = sum(d <= 3 for d in have.values())
            c = st.columns(4)
            c[0].metric("适应度", f"{res['fitness']:.2f}")
            c[1].metric("用掉临期食材", f"{len(res['rescued'])}/{n_urgent}")
            c[2].metric("合计缺料", len(res["missing"]))
            c[3].metric("库存冲突", len(res["conflicts"]))
            if res["conflicts"]:
                st.warning("两道菜都要用、但库存只有 1 份：" + "、".join(res["conflicts"]))
            c1, c2 = st.columns(2)
            with c1:
                recipe_card(res["a"], 1)
            with c2:
                recipe_card(res["b"], 2)
            st.markdown("**收敛曲线**（每一代的最好适应度）")
            st.line_chart(res["history"], height=200)
            st.caption("适应度 = 用掉食材的紧迫度之和（同种只算一次）+ 6 × 临期覆盖率 − 缺料数 − 1.5 × 库存冲突数")
