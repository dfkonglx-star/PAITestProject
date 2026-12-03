"""
YOLO 迁移学习：在预训练模型上用自己的食材数据集微调，训练完把 best.pt 复制到 models/
数据集放在 raw_data/yolo_dataset/（标准 YOLO 格式，含 data.yaml）

python scripts/train_detector.py                 # 默认 yolo11n.pt，50 轮
python scripts/train_detector.py --epochs 100 --model yolo11s.pt --device 0
python scripts/train_detector.py --check         # 只检查类别名能不能对上标准词库
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from detector import MODEL_PATH, to_standard  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")   # Windows 终端显示中文
sys.stderr.reconfigure(encoding="utf-8")

parser = argparse.ArgumentParser()
parser.add_argument("--data", default=str(ROOT / "raw_data" / "yolo_dataset" / "data.yaml"))
parser.add_argument("--model", default="yolo11n.pt")
parser.add_argument("--epochs", type=int, default=50)
parser.add_argument("--imgsz", type=int, default=640)
parser.add_argument("--batch", type=int, default=16)
parser.add_argument("--device", default=None)        # "0" = 第一块 GPU，"cpu" = CPU
parser.add_argument("--check", action="store_true")
args = parser.parse_args()

if not Path(args.data).exists():
    sys.exit(f"找不到 {args.data}，请先把 YOLO 数据集放到 raw_data/yolo_dataset/")
try:
    import yaml
    from ultralytics import YOLO
except ImportError:
    sys.exit("请先安装：pip install ultralytics")

# 检查类别名能否映射到标准词库
names = yaml.safe_load(open(args.data, encoding="utf-8"))["names"]
names = list(names.values()) if isinstance(names, dict) else names
vocab = set(json.loads((ROOT / "data" / "recipes_lite.json").read_text(encoding="utf-8"))["vocab"])
bad = []
for n in names:
    print(f"  {n:20} -> {to_standard(n, vocab)}")
    if to_standard(n, vocab) is None:
        bad.append(n)
if bad:
    print(f"这些类别对不上词库，请在 detector.py 的 ALIASES 里加映射：{bad}")
if args.check:
    sys.exit()

model = YOLO(args.model)        # 第一次会自动下载 COCO 预训练权重
model.train(data=args.data, epochs=args.epochs, imgsz=args.imgsz, batch=args.batch, device=args.device,
            patience=15, freeze=10, workers=2, project=str(ROOT / "runs"), name="pantrywise", exist_ok=True)
MODEL_PATH.parent.mkdir(exist_ok=True)
shutil.copy(model.trainer.best, MODEL_PATH)
print(f"训练完成，权重已复制到 {MODEL_PATH}")
