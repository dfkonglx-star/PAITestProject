"""打包 Colab 训练需要的文件 -> colab_upload.zip（再拖进 Colab 左边的文件栏）
运行：python scripts/make_colab_zip.py"""
import sys
import zipfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")   # Windows 终端显示中文
sys.stderr.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
dataset = ROOT / "raw_data" / "yolo_dataset"
if not (dataset / "data.yaml").exists():
    sys.exit("找不到 raw_data/yolo_dataset/data.yaml，请先下载数据集（见 raw_data/README.md）")

files = [ROOT / "detector.py", ROOT / "scripts" / "train_detector.py", ROOT / "data" / "recipes_lite.json"]
files += [p for p in dataset.rglob("*") if p.is_file()]
with zipfile.ZipFile(ROOT / "colab_upload.zip", "w") as z:
    for f in files:
        z.write(f, "pantrywise/" + f.relative_to(ROOT).as_posix())
print(f"已生成 colab_upload.zip（{len(files)} 个文件）")
