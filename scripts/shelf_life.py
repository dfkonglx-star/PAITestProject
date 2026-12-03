"""保质期：从 USDA FoodKeeper 读取每种食材能放几天，再按马来西亚气候做本地修正
被 prepare_data.py 调用。"""
import json
import sys
from pathlib import Path

from clean_names import singular

RAW = Path(__file__).resolve().parent.parent / "raw_data"


# 标准食材 -> FoodKeeper 产品 ID（人工查过的对应关系）
FK_MAP = {
    "butter": 1, "buttermilk": 2, "cheese": 3, "cottage cheese": 9, "cream cheese": 10, "cream": 14,
    "whipped cream": 30, "egg": 21, "margarine": 26, "yogurt": 33, "beef": 40, "ground beef": 43,
    "lamb": 51, "pork": 64, "ground pork": 73, "chicken": 117, "ground turkey": 115, "turkey": 120,
    "shrimp": 151, "salmon": 146, "fish": 144, "tuna": 618, "crab": 154, "apple": 248, "avocado": 250,
    "banana": 251, "blueberry": 254, "lemon": 256, "lime": 256, "orange": 256, "coconut": 257,
    "cranberry": 259, "grape": 261, "mango": 265, "peach": 266, "pear": 266, "pineapple": 267,
    "strawberry": 481, "raspberry": 482, "cherry": 483, "asparagus": 271, "green bean": 273, "pea": 273,
    "broccoli": 276, "cabbage": 278, "carrot": 279, "cauliflower": 280, "celery": 281, "corn": 282,
    "cucumber": 283, "eggplant": 284, "ginger": 286, "parsley": 611, "cilantro": 506, "basil": 509,
    "mint": 507, "oregano": 510, "rosemary": 511, "chive": 512, "thyme": 513, "leek": 289,
    "lettuce": 290, "spinach": 291, "kale": 423, "mushroom": 292, "onion": 294, "green onion": 295,
    "shallot": 294, "bell pepper": 296, "jalapeno": 548, "chili pepper": 548, "potato": 297,
    "pumpkin": 298, "zucchini": 547, "butternut squash": 303, "sweet potato": 422, "bok choy": 275,
    "rice": 338, "pasta": 335, "flour tortilla": 196, "corn tortilla": 553, "breadcrumbs": 643,
    "oats": 585, "barbecue sauce": 340, "honey": 345, "jam": 347, "ketchup": 348, "mayonnaise": 350,
    "mustard": 351, "olive": 352, "pickle": 353, "pesto": 354, "salsa": 357, "pasta sauce": 359,
    "soy sauce": 360, "vinegar": 361, "balsamic vinegar": 669, "worcestershire sauce": 362,
    "peanut butter": 387, "molasses": 384, "maple syrup": 534, "almond": 438, "walnut": 446,
    "pecan": 444, "peanut": 442, "pine nut": 653, "cashew": 439, "sesame oil": 612, "sesame seed": 613,
    "caper": 614, "coconut milk": 602, "tomato paste": 501, "tomato sauce": 599, "chicken broth": 487,
    "beef broth": 487, "vegetable broth": 487, "hoisin sauce": 435, "oyster sauce": 434,
    "hot sauce": 559, "raisin": 379, "evaporated milk": 383, "sweetened condensed milk": 383,
    "cinnamon": 472, "cumin": 473, "garlic powder": 474, "onion powder": 475, "nutmeg": 476,
    "coconut oil": 454, "corn syrup": 650, "ham": 677, "sun-dried tomato": 397, "applesauce": 370,
    "snow pea": 273, "yellow squash": 547,
}

# 手动设定（FoodKeeper 没有数字，或者按马来西亚高温高湿要缩短的）：天数, 存放, 提示
CANNED_TIP = "罐头未开封常温保存；开封后冷藏，3-4 天内用完"
OVERRIDES = {
    "milk": (5, "fridge", "开封后尽快喝完"),
    "tomato": (5, "fridge", "马来西亚室温下 2-3 天易软烂，建议冷藏"),
    "bread": (4, "pantry", "高湿环境容易发霉，吃不完可冷冻"),
    "garlic": (14, "pantry", "整头蒜放阴凉通风处，剥开后冷藏"),
    "sour cream": (14, "fridge", ""), "ricotta cheese": (7, "fridge", "开封后 5-7 天"),
    "ice cream": (60, "freezer", ""), "water": (3650, "pantry", ""), "ice": (3650, "freezer", ""),
    "salt": (3650, "pantry", ""), "black pepper": (730, "pantry", ""), "vegetable oil": (365, "pantry", ""),
    "olive oil": (365, "pantry", "避光保存"), "sugar": (730, "pantry", "密封防潮防蚂蚁"),
    "brown sugar": (730, "pantry", "密封防潮防蚂蚁"), "powdered sugar": (730, "pantry", "密封防潮"),
    "flour": (180, "pantry", "密封防潮防虫"),
    # 替代表里用到的本地常见食材
    "tofu": (4, "fridge", "泡清水冷藏，每天换水；室温下当天用完"),
    "tempeh": (5, "fridge", "马来西亚常见发酵豆制品"), "soy milk": (7, "fridge", "开封后 7 天内喝完"),
    "almond milk": (7, "fridge", "开封后 7 天内喝完"), "bok choy": (4, "fridge", "叶菜高温下容易蔫"),
    "margarine": (30, "fridge", ""), "kale": (5, "fridge", ""), "leek": (10, "fridge", ""),
}
for name in ["black bean", "kidney bean", "pinto bean", "cannellini bean", "chickpeas", "canned tomato",
             "canned pineapple", "cream of mushroom soup", "cream of chicken soup", "tomato soup",
             "pumpkin puree", "evaporated milk", "sweetened condensed milk", "coconut milk",
             "water chestnut", "artichoke heart", "sauerkraut", "mixed vegetable"]:
    OVERRIDES[name] = (365, "pantry", CANNED_TIP)
for name in ["beer", "rum", "vodka", "brandy", "bourbon", "sherry", "tequila", "kahlua", "red wine", "white wine"]:
    OVERRIDES[name] = (365, "pantry", "未开封常温避光，开封后冷藏")

# 名字里有这些词的当成干货/调料，兜底 180 天；其他兜底 7 天
DRY_WORDS = ("powder", "extract", "seasoning", "spice", "seed", "flake", "baking", "starch", "mix",
             "chip", "cocoa", "nut", "raisin", "oil", "vinegar", "sauce", "honey", "wine", "soup",
             "bean", "pasta", "rice", "cracker", "salt", "pepper", "paprika", "cumin", "nutmeg",
             "allspice", "cardamom", "turmeric", "bay leaf", "sage", "marjoram", "tarragon", "dill", "ground ",
             "tartar", "smoke", "coloring", "couscous", "germ", "bisquick", "caper", "coriander", "marmalade")


def load_foodkeeper():
    """自动找 FoodKeeper 的产品表：每一行是 [{'ID':1},{'Name':'Butter'},...] 或普通 dict"""
    for f in sorted(RAW.glob("*.json")):
        data = json.loads(f.read_text(encoding="utf-8"))
        sheets = data["sheets"] if isinstance(data, dict) and "sheets" in data else [{"name": f.stem, "data": data}]
        for sheet in sheets:
            rows = []
            for row in sheet["data"]:
                if isinstance(row, list):
                    row = {k: v for cell in row for k, v in cell.items()}
                rows.append(row)
            if rows and "Name" in rows[0] and any(k.endswith("_Metric") for k in rows[0]):
                print(f"FoodKeeper: {f.name} 的 {sheet['name']} 表，{len(rows)} 个产品")
                return {int(r["ID"]): r for r in rows if r.get("ID") is not None}
    sys.exit("raw_data/ 里没有找到 FoodKeeper json")


def fk_days(p):
    """取冷藏/开封后冷藏里最短的天数；没有的话取常温的"""
    to_days = {"day": 1, "days": 1, "week": 7, "weeks": 7, "month": 30, "months": 30, "year": 365, "years": 365}
    for group, storage in [(("Refrigerate", "DOP_Refrigerate", "Refrigerate_After_Opening"), "fridge"),
                           (("Pantry", "DOP_Pantry", "Pantry_After_Opening"), "pantry")]:
        days = []
        for key in group:
            unit = str(p.get(key + "_Metric") or "").strip().lower()
            value = p.get(key + "_Min") or p.get(key + "_Max")
            if unit in to_days and value:
                days.append(float(value) * to_days[unit])
        if days:
            return max(1, min(730, round(min(days)))), storage
    return None, None


def build_shelf_life(vocab, products):
    shelf, missing = {}, []
    for name in sorted(vocab):
        if name in OVERRIDES:
            d, storage, tip = OVERRIDES[name]
            shelf[name] = {"days": d, "storage": storage, "source": "本地设定", "tip": tip}
            continue
        p = products.get(FK_MAP.get(name))
        if p is None:  # 没在表里的，试一下名字完全一样的产品
            p = next((x for x in products.values() if singular(str(x["Name"]).lower().strip()) == name), None)
        d, storage = fk_days(p) if p else (None, None)
        if d:
            tip = p.get("Refrigerate_tips") or p.get("Pantry_tips") or ""
            shelf[name] = {"days": d, "storage": storage, "source": f"USDA FoodKeeper: {p['Name']}",
                           "tip": str(tip)[:150]}
        else:
            dry = any(w in name for w in DRY_WORDS)
            shelf[name] = {"days": 180 if dry else 7, "storage": "pantry" if dry else "fridge",
                           "source": "默认值", "tip": ""}
            missing.append(name)
    return shelf, missing
