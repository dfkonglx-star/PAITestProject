"""食材名标准化：把食谱里五花八门的写法统一成标准名
例如 "2 chopped tomatoes" -> "tomato"，"salt and pepper" -> ["salt", "black pepper"]
被 prepare_data.py 调用。"""
import re

# 厨房常备调料，不算“需要”也不算“缺少”
STAPLES = {"salt", "black pepper", "water", "ice", "vegetable oil", "sugar"}


# 格式：标准名 = 关键词1, 关键词2 ! 排除词1, 排除词2   （从上往下匹配，先匹配到先用）
RULES_TEXT = """
beef broth = beef broth, beef stock, beef bouillon, beef consomme
vegetable broth = vegetable broth, vegetable stock, veggie broth
chicken broth = broth, stock, bouillon
cream of mushroom soup = cream of mushroom
cream of chicken soup = cream of chicken
cream of tartar = cream of tartar
cream cheese = cream cheese
cottage cheese = cottage cheese
ricotta cheese = ricotta
cheese = cheese, cheddar, mozzarella, parmesan, velveeta, feta, provolone, gruyere, monterey
buttermilk = buttermilk
evaporated milk = evaporated
sweetened condensed milk = condensed milk
coconut milk = coconut milk, coconut cream
soy milk = soy milk, soymilk
milk = milk ! almond, chocolate, powdered, rice, dry
sour cream = sour cream
ice cream = ice cream
whipped cream = whipped, cool whip
cream = cream, half and half
yogurt = yogurt, yoghurt
peanut butter = peanut butter
butter = butter
egg = egg ! eggplant, noodle, substitute, eggnog, roll, wrapper
garlic salt = garlic salt
celery salt = celery salt
seasoned salt = seasoning salt, seasoned salt
salt = salt ! pepper
red pepper flakes = red pepper flake, crushed red pepper, chili flake
cayenne pepper = cayenne, ground red pepper
jalapeno = jalapeno
chili powder = chili powder
chili pepper = chili, chile, chilli ! sauce
bell pepper = bell pepper, green pepper, red pepper, yellow pepper, capsicum
black pepper = black pepper, peppercorn, white pepper
garlic powder = garlic powder
garlic = garlic
onion powder = onion powder
onion soup mix = onion soup
green onion = green onion, scallion, spring onion
onion = onion
shallot = shallot
ketchup = ketchup, catsup
tomato paste = tomato paste
tomato sauce = tomato sauce
tomato soup = tomato soup
sun-dried tomato = sun dried
tomato juice = tomato juice
canned tomato = diced tomato, crushed tomato, stewed tomato, canned tomato, rotel
tomato = tomato
ground beef = hamburger, ground beef, ground chuck
ground turkey = ground turkey
ground pork = ground pork
chicken = chicken ! seasoning, gravy, soup
bacon = bacon
ham = ham
sausage = sausage, chorizo, kielbasa
pork = pork
beef = beef, steak, sirloin, chuck roast, brisket ! sauce
turkey = turkey
lamb = lamb
shrimp = shrimp, prawn
salmon = salmon
tuna = tuna
fish = cod, tilapia, halibut, white fish, whitefish, fish fillet, haddock
corn tortilla = corn tortilla
flour tortilla = tortilla
breadcrumbs = breadcrumb, bread crumb, panko
cornstarch = cornstarch, corn starch, cornflour
cornmeal = cornmeal
flour = flour
bread = bread, baguette ! cornbread
rice = rice ! vinegar, wine, noodle, krispie
pasta sauce = spaghetti sauce, pasta sauce, marinara
spaghetti squash = spaghetti squash
pasta = pasta, spaghetti, macaroni, penne, fettuccine, linguine, noodle, rotini, lasagna, orzo
oats = oat, oats, oatmeal
brown sugar = brown sugar
powdered sugar = powdered sugar, confectioner, icing sugar
sugar = white sugar, granulated sugar, caster sugar, superfine sugar
olive oil = olive oil
sesame oil = sesame oil
coconut oil = coconut oil
vegetable oil = oil ! spray
lemon = lemon ! extract, pepper, pudding, cake, lemonade
lime = lime ! jell, sherbet
orange juice = orange juice
orange = orange ! liqueur, extract, marmalade
apple juice = apple juice, apple cider ! vinegar
applesauce = applesauce
apple = apple ! vinegar
sweet potato = sweet potato, yam
potato = potato
mushroom = mushroom
celery seed = celery seed
celery = celery
carrot = carrot
spinach = spinach
lettuce = lettuce, romaine, mixed green, salad green
broccoli = broccoli
cilantro = cilantro, coriander leaf
coriander = coriander
parsley = parsley
basil = basil
ground ginger = ground ginger
ginger = ginger
cinnamon = cinnamon
vanilla extract = vanilla ! ice cream, pudding, yogurt, wafer
balsamic vinegar = balsamic
vinegar = vinegar
soy sauce = soy sauce, tamari
yeast = yeast
corn = corn, kernel ! syrup, chip, flake, muffin
chickpeas = garbanzo, chickpea
water = water ! chestnut, watermelon, cress
ice = ice cube, crushed ice
"""
RULES = []
for line in RULES_TEXT.strip().splitlines():
    target, rest = line.split(" = ")
    inc, _, exc = rest.partition(" ! ")
    RULES.append((target, inc.split(", "), exc.split(", ") if exc else []))

# 没被规则匹配到时，去掉这些修饰词
FILLER = set("""fresh freshly chopped minced sliced shredded grated large small medium boneless skinless
extra virgin low sodium reduced fat free nonfat non lowfat organic raw unsalted salted plain pure warm
cold boiling cooked finely coarsely lean baby frozen dried dry granulated packed all purpose sharp of a
cracked coarse kosher sea table ripe peeled cubed halved seedless thinly firm softened melted beaten light
dark whole uncooked flat leaf italian lite skim part percent cut into piece head stalk rib sprig bunch
fillet breast half thigh clove""".split())

# 去掉修饰词后的同义词合并（"" 表示丢掉）
ALIAS = {
    "pepper": "black pepper", "bay": "bay leaf", "gingerroot": "ginger", "green cabbage": "cabbage",
    "green pea": "pea", "dill weed": "dill", "red kidney bean": "kidney bean", "sherry wine": "sherry",
    "taco seasoning mix": "taco seasoning", "semi sweet chocolate chip": "chocolate chip",
    "semisweet chocolate chip": "chocolate chip", "white chocolate chip": "chocolate chip",
    "milk chocolate chip": "chocolate chip", "semisweet chocolate": "chocolate",
    "bittersweet chocolate": "chocolate", "unsweetened chocolate": "chocolate",
    "white chocolate": "chocolate", "prepared mustard": "mustard", "dijon mustard": "mustard",
    "yellow mustard": "mustard", "grain mustard": "mustard", "prepared horseradish": "horseradish",
    "slivered almond": "almond", "roasted peanut": "peanut", "cocoa": "cocoa powder",
    "unsweetened cocoa": "cocoa powder", "unsweetened cocoa powder": "cocoa powder",
    "tabasco sauce": "hot sauce", "hot pepper sauce": "hot sauce", "pineapple chunk": "canned pineapple",
    "crushed pineapple": "canned pineapple", "pineapple tidbit": "canned pineapple",
    "kalamata olive": "olive", "green olive": "olive", "black olive": "olive", "golden raisin": "raisin",
    "pesto sauce": "pesto", "crabmeat": "crab", "crab meat": "crab", "miniature marshmallow": "marshmallow",
    "flaked coconut": "coconut", "sweetened flaked coconut": "coconut", "flax seed": "flaxseed",
    "miracle whip": "mayonnaise", "ranch dressing": "salad dressing", "dressing": "salad dressing",
    "sweet paprika": "paprika", "vegetable shortening": "shortening", "canned pumpkin": "pumpkin puree",
    "vegetable": "mixed vegetable", "asparagus spear": "asparagus", "toasted sesame seed": "sesame seed",
    "dill pickle": "pickle", "nonstick cooking spray": "", "cooking spray": "", "vegetable oil cooking spray": "", "splenda granular": "",
    "splenda sugar substitute": "", "fruit": "",
}

NO_SINGULAR = {"molasses", "hummus", "asparagus", "couscous", "swiss", "brussels", "grits", "citrus",
               "oats", "dates"}


def singular(w):
    """简单去复数"""
    if w in NO_SINGULAR or len(w) <= 3 or w.endswith(("ss", "us", "is")):
        return w
    if w in ("chilies", "chiles", "chilis"):
        return "chili"
    if w in ("leaves", "halves", "loaves"):
        return w[:-3] + "f"
    if w.endswith("ies"):
        return w[:-3] + "y"
    if w.endswith("oes") or w.endswith(("ches", "shes", "sses", "xes")):
        return w[:-2]
    if w.endswith("s"):
        return w[:-1]
    return w


def has(s, word):
    return re.search(rf"\b{re.escape(word)}\b", s) is not None


def canonicalize(raw):
    """原始食材名 -> 标准食材名列表（一般 1 个，"salt and pepper" 拆成 2 个）"""
    s = str(raw).lower().replace("&", " and ").replace("-", " ").replace("'", "")
    s = re.sub(r"\(.*?\)", " ", s)
    s = re.sub(r"[^a-z\s]", " ", s)
    words = [singular(w) for w in s.split()]
    s = " ".join(words)
    if "salt" in words and "pepper" in words and "and" in words:
        return ["salt", "black pepper"]
    for target, inc, exc in RULES:
        if any(has(s, w) for w in inc) and not any(has(s, w) for w in exc):
            return [target]
    # 没有规则命中：去掉修饰词（ground 只在肉类前保留）
    keep = []
    for i, w in enumerate(words):
        next_w = words[i + 1] if i + 1 < len(words) else ""
        if w == "ground" and next_w not in ("beef", "turkey", "pork", "chicken", "lamb", "sausage"):
            continue
        if w not in FILLER:
            keep.append(w)
    c = " ".join(keep)
    c = ALIAS.get(c, c)
    return [c] if c else []
