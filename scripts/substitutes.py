"""食材替代关系：一行一条「食材A, 食材B, 相似度(0-1), 说明」，两边可以互相替代
被 prepare_data.py 调用。"""

SUBS_TEXT = """
milk, soy milk, 0.9, 1:1 等量替换
milk, almond milk, 0.85, 1:1，烘焙味道略淡
milk, evaporated milk, 0.8, 淡奶和水 1:1 兑开
milk, yogurt, 0.7, 酸奶加点水稀释，适合烘焙/酱汁
milk, cream, 0.7, 奶油加水 1:1 稀释
milk, coconut milk, 0.65, 椰奶味道重，适合咖喱/甜品
buttermilk, yogurt, 0.85, 酸奶加少许牛奶
buttermilk, milk, 0.8, 1 杯牛奶加 1 汤匙柠檬汁静置 5 分钟
sour cream, yogurt, 0.9, 希腊酸奶最接近
cream, evaporated milk, 0.7, 适合汤和酱汁，不能打发
cream, coconut milk, 0.65, 全脂椰奶
cream cheese, ricotta cheese, 0.7, 质地松一点
cream cheese, cottage cheese, 0.65, 打匀再用
butter, margarine, 0.95, 1:1
butter, olive oil, 0.7, 用量约 3/4，适合煎炒
butter, coconut oil, 0.75, 1:1，适合烘焙
egg, banana, 0.5, 半根香蕉泥 ≈ 1 个蛋（甜点）
egg, applesauce, 0.5, 1/4 杯苹果泥 ≈ 1 个蛋（烘焙）
egg, tofu, 0.45, 嫩豆腐 1/4 杯 ≈ 1 个蛋
chicken, turkey, 0.9, 口感接近
chicken, tofu, 0.6, 素食替代，先煎定型
chicken, pork, 0.7, 注意烹饪时间
chicken, shrimp, 0.6, 缩短烹饪时间
ground beef, ground turkey, 0.85, 更清淡，多放点油
ground beef, ground pork, 0.85,
beef, lamb, 0.7,
beef, pork, 0.65,
bacon, ham, 0.7, 少了烟熏味
sausage, bacon, 0.55,
ham, turkey, 0.6, 适合三明治
fish, salmon, 0.75,
fish, shrimp, 0.6,
tuna, salmon, 0.7, 罐头鱼互换
tofu, tempeh, 0.8, 马来西亚常见，口感更结实
onion, shallot, 0.9, 红葱头更甜，东南亚常用
onion, green onion, 0.7, 生吃/点缀可以替代
onion, leek, 0.75,
spinach, kale, 0.75,
spinach, bok choy, 0.6, 马来西亚菜市场容易买到
cabbage, bok choy, 0.7,
lettuce, spinach, 0.6, 嫩菠菜可生吃
zucchini, eggplant, 0.6,
potato, sweet potato, 0.75,
broccoli, cauliflower, 0.85,
bell pepper, chili pepper, 0.5, 更辣，少放
tomato, canned tomato, 0.85, 1:1
tomato, tomato sauce, 0.65, 用于炖煮
tomato sauce, tomato paste, 0.75, 番茄膏加水 1:1
tomato sauce, pasta sauce, 0.75,
green bean, pea, 0.6,
lemon, lime, 0.9, 1:1
lemon, vinegar, 0.5, 只要酸味，用量减半
cilantro, parsley, 0.7,
garlic, garlic powder, 0.8, 1 瓣蒜 ≈ 1/8 茶匙蒜粉
ginger, ground ginger, 0.7, 1 汤匙鲜姜 ≈ 1/4 茶匙姜粉
chicken broth, vegetable broth, 0.9, 1:1
chicken broth, beef broth, 0.8,
honey, maple syrup, 0.9, 1:1
brown sugar, sugar, 0.75, 加一点蜂蜜
mayonnaise, yogurt, 0.6, 更清爽
mayonnaise, sour cream, 0.65,
rice, pasta, 0.4, 主食互换
bread, flour tortilla, 0.55, 做卷饼/三明治
breadcrumbs, bread, 0.7, 面包烤干打碎
breadcrumbs, oats, 0.6, 燕麦打碎
flour tortilla, corn tortilla, 0.8,
walnut, pecan, 0.9,
"""


def build_substitutes():
    edges = []
    for line in SUBS_TEXT.strip().splitlines():
        a, b, w, note = [x.strip() for x in line.split(",", 3)]
        edges.append({"a": a, "b": b, "weight": float(w), "note": note})
    return edges
