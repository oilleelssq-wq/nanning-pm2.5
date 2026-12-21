# 03 建模实验

本目录对应实践三：指标设定、8 种方法对照、网格调参、5 种数据方案、4 个案例分析、5 种改进方案、稳定性检验与预留测试集评价。

## 文件

| 文件 | 作用 | 主要产物 |
|---|---|---|
| `stage3_common.py` | 数据加载、时间切分、指标（MAE/RMSE/R²/偏差/峰值段 MAE）、模型工厂 | 被其余脚本 import |
| `stage3_compare.py` | 持续性基线与 8 种方法（岭回归、KNN、SVR、MLP、RF、ET、GBDT、HistGBT）同一验证集对照 | `outputs/tables3/model_compare.csv`、`figures3/model_compare.png` |
| `stage3_tune.py` | 岭回归 / 极端随机树 / 直方图梯度提升三组网格搜索 | `outputs/tables3/tuning_*.csv`、`figures3/tuning.png` |
| `stage3_schemes.py` | 5 种数据方案（主集、冷启动、峰值加权、日间、近期 60 天）比较 | `outputs/tables3/data_schemes.csv`、`figures3/data_schemes.png` |
| `stage3_cases.py` | 按小时/月份/浓度段拆解误差，给出 4 个代表性案例 | `outputs/tables3/case_details.csv`、`figures3/error_analysis.png` |
| `stage3_improve.py` | 组合模型、概率加权、两阶段、残差修正等 5 种改进 | `outputs/tables3/improvement.csv`、`figures3/improvement.png` |
| `stage3_stability.py` | 2 种划分 × 5 个种子共 10 轮稳定性检验 | `outputs/tables3/stability.csv`、`figures3/stability.png` |
| `stage3_final.py` | 预留测试集最终评价，保存 `models/model_et.joblib`、`model_final.joblib`、`manifest.json` | `outputs/tables3/final_test.csv`、`figures3/final_test.png` |
| `build_model_report.py` | 生成建模实验报告 DOCX（本地保留，不入库） | — |

## 运行

```bash
python 03-建模实验/stage3_compare.py
python 03-建模实验/stage3_tune.py
python 03-建模实验/stage3_schemes.py
python 03-建模实验/stage3_cases.py
python 03-建模实验/stage3_improve.py
python 03-建模实验/stage3_stability.py
python 03-建模实验/stage3_final.py
```

依赖阶段二的 `data/final/dataset_main.csv` 及各候选集。整体运行时间约 10 分钟（`stage3_stability.py` 最慢）。

## 关键结论

1. 线性模型并不弱：岭回归 MAE 3.682 与极端随机树 3.700 持平，远好于 SVR（6.321）和 MLP（8.348）——36 个特征已被手工设计得很"线性"，复杂模型没有额外信息可用。
2. 调参收益有限：极端随机树从 3.700 调到 3.664（−1.0%），三组网格都很快触顶，说明瓶颈在特征与数据而不是超参数。
3. 数据方案里只有"峰值加权"在峰值段有改善（−0.366），整体 MAE 几乎不变；"加长历史"（冷启动 +0.101）和"只用近期"（+0.080）都没有帮助。
4. 组合模型（ET + 岭回归 1:1）把偏差从 +0.392 压到 −0.076，MAE 3.512，是实践三验证集上的最优方案。
5. 预留测试集（474 条）：S1 极端随机树 MAE 4.087（R² 0.806）、S2 概率加权组合 4.111（R² 0.805）；峰值段 S1 始终优于 S2，10 轮稳定性检验中 S2 的 MAE 每轮都更低但峰值段更差——两个方案各有用途，这一点在阶段四的部署选择中被直接使用。