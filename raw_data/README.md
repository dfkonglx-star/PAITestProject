# 原始数据

GitHub 上只放了 `foodkeeper.json`。另外两份数据太大，要自己下载。

**只是运行网站的话，不需要下载任何东西**：清洗好的数据已经在 `data/` 里，训练好的模型在 `models/best.pt`。

| 文件 | 大小 | 什么时候需要 | 怎么拿 |
|---|---|---|---|
| `foodkeeper.json` | 0.6 MB | 重新清洗数据时 | 已经在仓库里（来源：USDA FoodKeeper） |
| `RAW_recipes.csv` | 290 MB | 重新清洗数据时（A、B、C） | Kaggle 搜 **Food.com Recipes and Interactions**，下载后只要 `RAW_recipes.csv`，放进这个文件夹 |
| `yolo_dataset/` | 90 MB | 重新训练模型时（E） | Roboflow Universe 搜 **aicook**，导出格式选 YOLOv11，解压到 `raw_data/yolo_dataset/`（里面要有 `data.yaml`） |

放好以后的样子：
```
raw_data/
  foodkeeper.json
  RAW_recipes.csv
  yolo_dataset/
    data.yaml
    train/  valid/  test/
```
