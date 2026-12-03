"""拍照识别：YOLO 本地推理 -> 按类别数数量 -> 映射到标准食材名
没有 models/best.pt 时可以用 simulate() 生成模拟结果，方便测试导入流程。"""
import random
from pathlib import Path

MODEL_PATH = Path(__file__).resolve().parent / "models" / "best.pt"

# 模型类别名 -> 标准食材名（数据集类别名不一样时在这里加）
ALIASES = {
    "eggs": "egg", "capsicum": "bell pepper", "pepper": "bell pepper", "chilli": "chili pepper",
    "chili": "chili pepper", "spring onion": "green onion", "scallion": "green onion",
    "red onion": "onion", "chicken breast": "chicken", "chicken wing": "chicken", "minced beef": "ground beef",
    "steak": "beef", "prawn": "shrimp", "fish fillet": "fish", "milk carton": "milk", "toast": "bread",
    "cheddar": "cheese", "mozzarella": "cheese", "yoghurt": "yogurt", "cherry tomato": "tomato",
    "pak choy": "bok choy", "pak choi": "bok choy", "beancurd": "tofu", "bean curd": "tofu",
    "brinjal": "eggplant", "aubergine": "eggplant", "courgette": "zucchini", "coriander": "cilantro",
    "shiitake": "mushroom",
}


def to_standard(label, vocab):
    """'Eggs' -> 'egg'，'spring_onion' -> 'green onion'；对不上返回 None"""
    s = label.lower().replace("_", " ").replace("-", " ").strip()
    for name in (s, s.rstrip("s"), s[:-2] if s.endswith("es") else s, s[:-3] + "y" if s.endswith("ies") else s):
        name = ALIASES.get(name, name)
        if name in vocab:
            return name
    last = s.split()[-1] if s else ""          # 'red apple' -> 'apple'
    return last if last in vocab else None


def status():
    """返回 (能不能用, 提示文字)"""
    if not MODEL_PATH.exists():
        return False, ("还没有训练好的模型 models/best.pt。放入 YOLO 数据集后运行 "
                       "`python scripts/train_detector.py`；现在可以先用「模拟拍照识别」。")
    try:
        import ultralytics  # noqa: F401
    except ImportError:
        return False, "找到了 models/best.pt，但还没安装 ultralytics：`pip install ultralytics`"
    return True, "模型已就绪：models/best.pt"


def count(labels, confs, vocab, min_conf=0.35):
    """把检测框按食材合并计数，返回 [{label, name, qty, conf}]"""
    groups = {}
    for label, c in zip(labels, confs):
        if c < min_conf:
            continue
        name = to_standard(label, vocab)
        key = name or label
        g = groups.setdefault(key, {"label": label, "name": name, "qty": 0, "confs": []})
        g["qty"] += 1
        g["confs"].append(c)
    result = []
    for g in groups.values():
        result.append({"label": g["label"], "name": g["name"], "qty": g["qty"],
                       "conf": sum(g["confs"]) / len(g["confs"])})
    return sorted(result, key=lambda d: (d["name"] is None, -d["qty"]))


_model = None


def detect(image, vocab, min_conf=0.35):
    """真正的 YOLO 识别，返回 (结果列表, 画了框的图片)"""
    global _model
    from PIL import Image
    from ultralytics import YOLO
    if _model is None:
        _model = YOLO(str(MODEL_PATH))
    res = _model.predict(image, conf=min_conf, verbose=False)[0]
    labels = [res.names[int(c)] for c in res.boxes.cls.tolist()]
    boxed = Image.fromarray(res.plot()[..., ::-1])   # BGR 转 RGB
    return count(labels, res.boxes.conf.tolist(), vocab, min_conf), boxed


def simulate(vocab, seed=None):
    """模拟识别结果：随机挑几种食材，外加一个对不上词库的标签"""
    rng = random.Random(seed)
    pool = ["Eggs", "tomato", "milk", "onion", "carrot", "chicken", "cheese", "capsicum",
            "potato", "lemon", "cabbage", "mushroom", "beancurd", "bread"]
    labels, confs = [], []
    for label in rng.sample(pool, 5):
        for _ in range(rng.randint(1, 5)):
            labels.append(label)
            confs.append(round(rng.uniform(0.55, 0.97), 2))
    labels.append("plastic_bag")
    confs.append(0.61)
    return count(labels, confs, vocab)
