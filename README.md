# 南宁市 PM2.5 未来 3 小时浓度预测（机器学习项目实践）

项目仓库：https://github.com/oilleelssq-wq/nanning-pm2.5

本项目用三个真实数据源构建「未来 3 小时 PM2.5 浓度」预测模型，覆盖数据采集、质量检查、多源整合、探索性分析、候选数据集构建、特征工程、多模型比较、参数调整、案例分析、模型改进与稳定性检验的完整流程。

- 实践一：三源数据采集、特征工程、多模型训练与评估。
- 实践二：数据盘点与质量检查、多源整合与样本溯源、6 个问题的探索性分析、6 套候选数据集比较、最终数据集与字段说明/划分记录。
- 实践三：参照方法与 8 种机器学习方法对照、网格调参、5 种数据方案比较、4 个案例分析、5 种改进方案、2×5 轮稳定性检验、预留测试集评价与模型保存。

## 一、项目结构

```
nanning-pm25/
├── src/
│   ├── collect_data.py         # 三源采集（S1 空气质量 / S2 历史气象 / S3 站点实况）
│   ├── stage2_quality.py       # 阶段二：数据盘点、7 类质量检查、6 条清洗规则
│   ├── stage2_integrate.py     # 阶段二：多源匹配统计、重复生成检查、单条样本溯源
│   ├── stage2_eda.py           # 阶段二：6 个探索性分析问题与图表
│   ├── stage2_candidates.py    # 阶段二：6 套候选数据集构建与汇总
│   ├── stage2_validate.py      # 阶段二：同一模型下候选数据集的可用性验证
│   ├── stage2_finalize.py      # 阶段二：最终数据集落盘、字段说明、划分记录与核验
│   ├── stage3_common.py        # 阶段三：数据加载、时间切分、指标、模型工厂
│   ├── stage3_compare.py       # 阶段三：参照方法与 8 种方法的初始对照
│   ├── stage3_tune.py          # 阶段三：3 组网格搜索
│   ├── stage3_schemes.py       # 阶段三：5 种数据方案比较
│   ├── stage3_cases.py         # 阶段三：误差拆解与 4 个代表性案例
│   ├── stage3_improve.py       # 阶段三：5 种改进方案
│   ├── stage3_stability.py     # 阶段三：2 种划分 × 5 个种子
│   ├── stage3_final.py         # 阶段三：预留测试集评价与模型保存
│   ├── build_dataset_report.py # 阶段二：生成数据集报告 DOCX
│   ├── build_model_report.py   # 阶段三：生成建模实验报告 DOCX
│   ├── build_features.py       # 阶段一：对齐时间戳、构造特征宽表
│   └── train_eval.py           # 阶段一：模型训练、评估与图表
├── data/
│   ├── raw/                    # 原始数据（脚本生成，不入库）
│   ├── clean/                  # 清洗后单源数据（脚本生成，不入库）
│   ├── processed/              # 阶段一特征宽表 dataset.csv（脚本生成，不入库）
│   ├── candidates/             # 6 套候选数据集 C1—C6
│   └── final/                  # 最终数据集、字段说明、划分记录
├── models/
│   ├── model_et.joblib         # S1：调参后的极端随机树
│   ├── model_final.joblib      # S2：概率加权组合（树 + 岭回归 + 超标分类器）
│   └── manifest.json           # 任务定义、特征清单、训练区间、测试指标
├── outputs/
│   ├── tables/                 # 阶段二：质量检查、整合统计、EDA、候选集汇总
│   ├── tables3/                # 阶段三：模型对照、调参、数据方案、改进、稳定性、测试
│   ├── figures/                # 阶段一图表
│   ├── figures_eda/            # 阶段二图表（q1—q6）
│   └── figures3/               # 阶段三图表（模型对照、调参、方案、误差、改进、稳定性、测试）
├── requirements.txt
└── README.md
```

## 二、环境与安装

- Python 3.10 及以上（本项目在 3.13 上运行通过）
- Windows / macOS / Linux 均可

```bash
python -m pip install -r requirements.txt
```

## 三、运行步骤

阶段一（建模基线）：

```bash
python src/collect_data.py --days 98   # 采集三源数据（S3 为快照，可反复运行积累）
python src/build_features.py           # 对齐并构造特征，输出 data/processed/dataset.csv
python src/train_eval.py               # 训练、评估与出图
```

阶段二（数据质量与数据集）：

```bash
python src/stage2_quality.py      # 盘点 + 质量检查 + 清洗
python src/stage2_integrate.py    # 匹配统计 + 重复检查 + 样本溯源
python src/stage2_eda.py          # 6 个分析问题
python src/stage2_candidates.py   # 6 套候选集
python src/stage2_validate.py     # 候选集可用性验证
python src/stage2_finalize.py     # 最终数据集与核验
```

阶段三（模型训练、比较与改进，依赖阶段二的 data/final）：

```bash
python src/stage3_compare.py      # 第 1—2 步：指标设定、参照方法与 8 种方法对照
python src/stage3_tune.py         # 第 3 步：岭回归 / 极端随机树 / 直方图梯度提升 三组网格
python src/stage3_schemes.py      # 第 4 步：5 种数据方案比较
python src/stage3_cases.py        # 第 5 步：误差拆解与 4 个案例
python src/stage3_improve.py      # 第 6 步：组合、两阶段、概率抬升等 5 种改进
python src/stage3_stability.py    # 第 7 步：2 种划分 × 5 个种子
python src/stage3_final.py        # 第 8—9 步：测试集评价与模型保存（models/）
```

## 四、数据源

| 编号 | 数据源 | 入口 | 采集方式 | 采集范围 | 采集数量 |
|---|---|---|---|---|---|
| S1 | Open-Meteo 空气质量 API（CAMS 模式场） | https://air-quality-api.open-meteo.com/v1/air-quality | 按经纬度请求逐小时 JSON，本地落盘 CSV | 2026-08-31—2026-12-07，逐小时，南宁市中心（22.8170°N, 108.3665°E） | 2 376 条 × 7 字段 |
| S2 | Open-Meteo 历史气象 API（ERA5 再分析） | https://archive-api.open-meteo.com/v1/archive | 同上 | 同期逐小时，8 个气象要素 | 2 376 条 × 8 字段 |
| S3 | 中国天气网实况接口（中国气象局观测） | http://d1.weather.com.cn/sk_2d/101300101.html | 解析页面内 JSON 快照，按采集时间追加 | 当前实况（南宁站） | 每次 1 条 × 14 字段 |

## 五、方法与评价指标

- 任务：以 t 时刻观测为输入，预测 t+3 h 的 PM2.5 浓度（回归），输出单位为 μg/m³。
- 输入：36 个特征（六项污染物、八项气象要素、时间与风向循环编码、风矢量、1/2/3 h 滞后与差分、3 h 滑动均值）。
- 划分：训练集 1 896 条（2026-08-31 03:00—11-18 02:00）、预留测试集 474 条（11-18 03:00—12-07 20:00）；训练集内部再按时间切 dev 1 516 / val 380，测试集只在最终评价时使用。
- 指标：MAE（主）、RMSE、R²、平均偏差；业务指标为峰值段 MAE（y≥35）、峰值召回与误报率。

## 六、阶段一结果（测试集 465 个样本）

| 模型 | MAE | RMSE | R² | 相对基线 MAE 改进 |
|---|---|---|---|---|
| 持续性基线 | 4.865 | 7.738 | 0.684 | — |
| 岭回归 | 4.529 | 6.247 | 0.794 | 6.9% |
| 随机森林 | 4.372 | 6.398 | 0.784 | 10.1% |
| 梯度提升树 | 4.287 | 6.210 | 0.796 | 11.9% |

## 七、阶段二：数据质量与数据集

1. 盘点：S1 2 376 条 × 7 字段、S2 2 376 条 × 8 字段、S3 1 条 × 14 字段，覆盖 2 376 个整点，无缺小时。
2. 质量检查：7 类规则；S3 有 4 处格式/单位问题、S2 有 9 条 `wind_direction=360`；AQI 口径有 2 255 条偏差（多污染物最大分指数与 PM2.5 分指数的定义差异）。
3. 清洗：R1 风向归一 9 条、R2 口径换算 1 条、R3 极低值标记 27 条、R5 去重 0 条、R6 滞后边界删除 48 行。
4. 整合：S1×S2 按整点时间戳内连接 2 376 条全匹配；S3 精确匹配 0/1，最近整点匹配 1/1；合并无重复样本。
5. 探索性分析：6 个问题（分布、日变化、气象影响、时间依赖、污染物协同、数据覆盖）。
6. 候选数据集：C1 基础、C2 长记忆、C3 同期、C4 峰值加权、C5 日间、C6 干期。
7. 最终数据集：主用 C1，辅助保留 C3/C4/C5，四套均通过重复时间戳、空值、时间不重叠核验。

## 八、阶段三：模型训练、比较与改进

初始对照（验证集 380 条，默认参数）：

| 方法 | MAE | RMSE | R² | 峰值段 MAE |
|---|---|---|---|---|
| 持续性基线 | 4.865 | 7.738 | 0.684 | 10.362 |
| 岭回归 | 3.682 | 5.240 | 0.761 | 7.861 |
| KNN（k=5） | 5.928 | 8.233 | 0.409 | 16.710 |
| SVR（RBF） | 6.321 | 8.131 | 0.424 | 15.907 |
| MLP（64-32） | 8.348 | 10.660 | 0.010 | 7.672 |
| 随机森林 | 3.998 | 5.571 | 0.730 | 8.066 |
| 极端随机树 | 3.700 | 5.177 | 0.766 | 6.158 |
| 梯度提升树 | 4.015 | 5.805 | 0.706 | 9.576 |
| 直方图梯度提升树 | 3.847 | 5.396 | 0.746 | 7.406 |

调参后极端随机树（300 树、`max_features=0.5`、`min_samples_leaf=1`）MAE 3.664、峰值段 6.574。
数据方案比较：冷启动 +0.101、峰值加权 −0.012（峰值 +0.366）、日间集不同验证集不可直比、近期 60 天 +0.080。
改进：组合模型（极端随机树 + 岭回归 1:1）MAE 3.512（−4.1%）、偏差由 +0.392 降至 −0.076；两阶段方案失败（峰值样本不足）。

预留测试集（474 条）最终结果：

| 方案 | MAE | RMSE | R² | 偏差 | 峰值段 MAE |
|---|---|---|---|---|---|
| 持续性基线 | 4.839 | 7.687 | 0.684 | +0.002 | 10.362 |
| 岭回归 | 4.538 | 6.429 | 0.779 | −1.469 | 9.163 |
| S1 极端随机树 | 4.087 | 6.028 | 0.806 | −0.728 | 10.648 |
| S2 概率加权组合 | 4.111 | 6.033 | 0.805 | −1.166 | 10.314 |

稳定性：2 种划分 × 5 个种子共 10 轮，S2 的 MAE 每轮都低于 S1（差 −0.13 至 −0.18），标准差 0.009—0.035；峰值段 S1 始终优于 S2。

## 九、使用已保存的模型

```python
import joblib, pandas as pd

bundle = joblib.load('models/model_final.joblib')   # S2 组合模型
feats = bundle['features']                          # 36 个输入特征，顺序以此为准
df = pd.read_csv('data/final/dataset_main.csv', encoding='utf-8-sig', parse_dates=['time'])
row = df[df['split'] == 'test'].tail(1)

p_et = bundle['et'].predict(row[feats])
p_ridge = bundle['ridge'].predict(row[feats])
p_peak = bundle['clf'].predict_proba(row[feats])[:, 1]
pred = p_peak * p_et + (1 - p_peak) * (0.5 * p_et + 0.5 * p_ridge)
print(round(float(pred[0]), 2))
```

- `models/model_et.joblib`：S1 单模型，整体误差最低，适合逐小时出数。
- `models/model_final.joblib`：S2 组合模型，验证集稳定更优、偏差接近 0，适合交叉核对。
- `models/manifest.json`：任务定义、特征清单、训练/测试区间、入选理由与测试指标。

## 十、仓库与数据说明

- 入库内容：`src/`、`models/`、`outputs/`、`data/candidates/`、`data/final/`、`requirements.txt`、`README.md`；`data/raw`、`data/clean`、`data/processed` 与 `*.docx` 不入库，前者可由脚本复现，后者含个人信息。
- 三个数据源均为公开可访问接口，未绕过任何登录、验证或访问限制；脚本内置重试与请求间隔。
- Open-Meteo 为模式/再分析产品，与实际监测站浓度存在偏差（实测样本上低 44.8%）；`us_aqi` 为美国 EPA 口径，不可与中国 HJ 633—2012 口径直接比较。
- 数据时间均为 `Asia/Shanghai` 时区。
- 模型适用边界：时间仅覆盖 2026-08 末至 12 月初，空间仅南宁市中心单点；浓度超过 60 μg/m³ 时系统性低估，重污染预警不宜单独依赖树模型。
