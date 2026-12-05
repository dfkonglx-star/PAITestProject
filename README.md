# PantryWise 智能冰箱食谱助手

这是我们的人工智能原理课程项目。功能是记录冰箱里的食材和到期日，优先推荐能用掉**快过期食材**的菜，减少食物浪费。全部在本地运行，不需要登录。

## 功能
- **我的冰箱**：添加、删除食材。选好食材后会自动填一个建议到期日，用红/橙/绿三种标签表示是否临期
- **单菜推荐**：按临期程度给食谱打分；可以筛选「不缺料」的菜，也可以设置最小匹配度
- **缺料替代**：缺某样食材时，在替代关系图里找冰箱里能代替的东西（最多 2 步，例如 缺 buttermilk → milk → soy milk）
- **双菜组合**：用遗传算法找两道菜的组合，让它们一起用掉尽量多的临期食材
- **拍照识别**：用 YOLO 识别照片里的食材和数量，确认后导入冰箱（没有模型时可以用「模拟识别」体验流程）

## 怎么运行
需要 Python 3.10 以上。
```bash
git clone <仓库地址>
cd <仓库文件夹>
pip install -r requirements.txt
streamlit run app.py                # 浏览器会自动打开网页
```
清洗好的数据（`data/`）和训练好的模型（`models/best.pt`）都已经在仓库里，**下载下来就能直接运行**。

其他命令：
```bash
python scripts/prepare_data.py      # 重新清洗数据（要先下载原始数据，见 raw_data/README.md）
python -m pytest -q                 # 跑单元测试
```

## 数据
`raw_data/` 里放原始数据：Food.com 的 `RAW_recipes.csv`，以及 USDA FoodKeeper 的 `foodkeeper.json`。`RAW_recipes.csv` 太大没有上传，下载方法见 [`raw_data/README.md`](raw_data/README.md)。
`prepare_data.py` 会做这几件事：
1. 自动识别 csv 的列名和 FoodKeeper 的产品表
2. 统一食材名：转小写、去复数、去掉 chopped/fresh 这类修饰词，再按规则表合并同类，例如 cheddar cheese 合并为 cheese
3. 取出现最多的 280 种食材作为标准词库，再加上替代表里的 5 种，一共 285 种
4. 只保留满足以下条件的食谱：所需食材 2～8 种、步骤完整。从约 7 万道符合条件的菜里随机选 2500 道
5. 从 FoodKeeper 读取默认保存天数。牛奶、番茄、面包、豆腐等按马来西亚的气候缩短了天数
6. 生成 67 条食材替代关系，每条带相似度和说明

脚本最后会打印 **「还差的数据」**：列出没有保质期数据的易坏食材，以及 YOLO 数据集是否还没放进来。

> 马来西亚天气又热又湿，保质期只能当参考，要以食材的实际状态为准。

## 算法
**单菜评分**：`得分 = 匹配食材的紧迫度之和 ÷ 食谱需要的食材数`。紧迫度按剩余天数算：≤1 天（含已过期）记 3 分，2～3 天记 2 分，更久记 1 分。

**缺料替代**：把替代关系存成一个无向图，从缺的食材出发做 BFS，走 1～2 步，找冰箱里有的食材。先比步数，步数少的优先；步数一样再比相似度，相似度等于路径上每条边相似度的乘积。

**遗传算法**：每个个体是两道菜的编号 `[i, j]`，算法流程如下。
- 先随机生成初始种群
- 每一代保留最好的 2 个个体（精英保留）
- 再用锦标赛选择挑父母，交叉生成子代（各拿父母的一道菜），然后变异（随机换掉一道菜）
- 如果子代和已有个体重复，就换成一个随机个体，保持种群多样性
- 适应度 = 用掉食材的紧迫度之和 + 6 × 临期食材覆盖率 − 缺料数 − 1.5 × 库存冲突数

我们用 8 组不同的冰箱、每组 10 个随机种子做了测试。遗传算法 80 次全部找到了和穷举一样的最优解，每次大约 0.15 秒。

## YOLO 识别
**数据集**：Roboflow 上的 aicook（MIT 许可），30 类常见食材，516 张冰箱照片（训练 362 / 验证 103 / 测试 51）。

**训练**：在 COCO 预训练的 YOLO11n 上做迁移学习，冻结前 10 层，用 Google Colab 的 T4 GPU 训练。设定最多 100 轮，第 44 轮时因为连续 15 轮没进步提前停止，最好的是第 31 轮。

**验证集结果**：

| Precision | Recall | mAP50 | mAP50-95 |
|---|---|---|---|
| 0.933 | 0.963 | 0.972 | 0.639 |

训练曲线、混淆矩阵等图在 [`docs/yolo_results/`](docs/yolo_results/)。

> 这个数据集的照片都来自同一个冰箱，所以验证集成绩偏乐观，换成别的冰箱、光线或者摆放方式，准确率会下降。数据集里也没有 tempeh、kangkung 这类本地食材。

**重新训练**：把数据集放到 `raw_data/yolo_dataset/`，然后用 `colab_train.ipynb` 在 Colab 上训练（步骤写在笔记本里），或者在有 GPU 的电脑上运行：
```bash
python scripts/train_detector.py --check     # 先检查类别名能不能对上词库
python scripts/train_detector.py --device 0  # 训练，默认 yolo11n.pt
```
训练好的权重会复制到 `models/best.pt`。如果数据集的类别名对不上词库，要在 `detector.py` 的 `ALIASES` 里补上映射。

## 文件结构
```
app.py                      Streamlit 网页界面
utils.py                    基础工具：读取数据、剩余天数、紧迫度
recommender.py              单菜评分、缺料替代、遗传算法
detector.py                 YOLO 识别和模拟识别
scripts/prepare_data.py     数据清洗主流程（调用下面三个文件）
scripts/clean_names.py      统一食材名
scripts/shelf_life.py       保质期
scripts/substitutes.py      食材替代关系
scripts/train_detector.py   YOLO 训练
scripts/cluster_recipes.py  （可选）K-Means 菜式分类
colab_train.ipynb           在 Google Colab 上训练 YOLO 的笔记本
tests/test_recommender.py   单元测试
data/                       清洗后的数据
raw_data/                   原始数据（大文件没上传）
models/best.pt              训练好的 YOLO 模型
docs/                       分工文档、YOLO 训练结果图
user_data/fridge.json       冰箱数据（运行后自动生成，不上传）
```
