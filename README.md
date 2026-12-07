# 南宁市 PM2.5 未来 3 小时浓度预测（机器学习项目实践）

项目仓库：https://github.com/oilleelssq-wq/nanning-pm2.5

本项目用三个真实数据源构建「未来 3 小时 PM2.5 浓度」预测模型，覆盖数据采集、质量检查、多源整合、探索性分析、候选数据集构建、特征工程、多模型对比与评估的完整流程。

- 实践一：三源数据采集、特征工程、多模型训练与评估。
- 实践二：数据盘点与质量检查、多源整合与样本溯源、6 个问题的探索性分析、6 套候选数据集比较、最终数据集与字段说明/划分记录。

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
│   ├── build_dataset_report.py # 阶段二：生成数据集报告 DOCX
│   ├── build_features.py       # 阶段一：对齐时间戳、构造特征宽表
│   └── train_eval.py           # 阶段一：模型训练、评估与图表
├── data/
│   ├── raw/                    # 原始数据（脚本生成，不入库）
│   ├── clean/                  # 清洗后单源数据（脚本生成，不入库）
│   ├── processed/              # 阶段一特征宽表 dataset.csv（脚本生成，不入库）
│   ├── candidates/             # 6 套候选数据集 C1—C6
│   └── final/                  # 最终数据集、字段说明、划分记录
├── outputs/
│   ├── tables/                 # 质量检查、整合统计、EDA 统计、候选集汇总、核验结果
│   ├── figures/                # 阶段一图表（概览、预测对比、散点、特征重要性）
│   └── figures_eda/            # 阶段二图表（q1—q6、候选集验证）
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

阶段一（建模）：

```bash
# 1) 采集三个数据源（--days 98 表示回溯 98 天；S3 为逐时快照，可反复运行以积累序列）
python src/collect_data.py --days 98

# 2) 对齐并构造特征，输出 data/processed/dataset.csv
python src/build_features.py

# 3) 训练、评估与出图，输出 outputs/metrics.csv 等
python src/train_eval.py
```

阶段二（数据质量与数据集，独立于阶段一，可单独运行）：

```bash
python src/stage2_quality.py      # 盘点 + 质量检查 + 清洗 -> data/clean, outputs/tables
python src/stage2_integrate.py    # 匹配统计 + 重复检查 + 样本溯源 -> data/processed/merged_hourly.csv
python src/stage2_eda.py          # 6 个分析问题 -> outputs/figures_eda, outputs/tables/eda_stats.json
python src/stage2_candidates.py   # 6 套候选集 -> data/candidates, candidate_summary.csv
python src/stage2_validate.py     # 候选集可用性验证 -> candidate_validation.csv/.png
python src/stage2_finalize.py     # 最终数据集 -> data/final（含 data_dictionary、split_log、核验表）
```

只采集实况快照、不采样历史数据时，可用 `python src/collect_data.py --skip-s3` 跳过第三源。

## 四、数据源

| 编号 | 数据源 | 入口 | 采集方式 | 采集范围 | 采集数量 |
|---|---|---|---|---|---|
| S1 | Open-Meteo 空气质量 API（CAMS 模式场） | https://air-quality-api.open-meteo.com/v1/air-quality | 按经纬度请求逐小时 JSON，本地落盘 CSV | 2026-08-31—2026-12-07，逐小时，南宁市中心（22.8170°N, 108.3665°E） | 2 376 条 × 7 字段 |
| S2 | Open-Meteo 历史气象 API（ERA5 再分析） | https://archive-api.open-meteo.com/v1/archive | 同上 | 同期逐小时，8 个气象要素 | 2 376 条 × 8 字段 |
| S3 | 中国天气网实况接口（中国气象局观测） | http://d1.weather.com.cn/sk_2d/101300101.html | 解析页面内 JSON 快照，按采集时间追加 | 当前实况（南宁站），需逐时定时运行积累 | 每次 1 条 × 14 字段 |

## 五、方法

- 任务：以 t 时刻的观测为输入，预测 t+3h 的 PM2.5 浓度（回归）。
- 特征：污染物滞后（1/2/3/6/12/24/48 h）、滑动均值与波动、浓度变化量、六项污染物、气象要素、风向正弦余弦分解与风矢量、小时/星期/月份周期编码。
- 数据划分：按时间顺序前 80% 训练、后 20% 测试，严格不使用未来信息。
- 模型：持续性基线、岭回归、随机森林、梯度提升树。

## 六、阶段一结果（测试集 465 个样本，2026-11-18—12-07）

| 模型 | MAE | RMSE | R² | 相对基线 MAE 改进 |
|---|---|---|---|---|
| 持续性基线 | 4.865 | 7.738 | 0.684 | — |
| 岭回归 | 4.529 | 6.247 | 0.794 | 6.9% |
| 随机森林 | 4.372 | 6.398 | 0.784 | 10.1% |
| 梯度提升树 | 4.287 | 6.210 | 0.796 | 11.9% |

已知问题：高浓度段（≥35 μg/m³，58 个样本）上梯度提升树 MAE 10.38，与持续性基线 10.36 基本持平，说明模型对峰值几乎没有额外信息；阶段二据此设计了峰值加权数据集（见下）。

## 七、阶段二：数据质量与数据集

七个步骤的产出都在 `outputs/tables/` 与 `data/` 下，报告见仓库外单独提交的《南宁市PM2.5预测数据集报告.docx》（含隐私信息，不入库）。

1. 盘点：S1 2 376 条 × 7 字段、S2 2 376 条 × 8 字段、S3 1 条 × 14 字段，覆盖 2026-08-31 00:00—12-07 23:00 共 2 376 个整点，无缺小时。
2. 质量检查（`quality_checks.csv`）：主键唯一、时间连续、完整性、取值范围、内部一致性、格式与单位、整行重复共 7 类规则。结构性检查全部通过；检出 S3 的 4 处格式/单位问题、S2 的 9 条 `wind_direction=360`；AQI 口径核对有 2 255 条偏差（中位 16），原因是 `us_aqi` 为多污染物最大分指数，属定义差异而非错误。
3. 清洗（`fix_examples.csv`）：R1 风向端点归一 9 条、R2 S3 口径换算 1 条、R3 极低值标记 27 条（保留原值）、R5 整行去重 0 条、R6 滞后边界删除 48 行（2.0%）。
4. 整合（`integration_stats.csv`）：S1×S2 以内连接按整点时间戳合并，2 376 条全部匹配；S3 精确匹配 0/1（观测时刻 14:35 非整点），改用最近整点规则后 1/1 命中；合并结果无重复样本，单条样本溯源见 `integration_trace.csv`。
5. 探索性分析（`eda_stats.json`、`outputs/figures_eda/`）：6 个问题覆盖分布、日变化、气象影响、时间依赖、污染物协同、数据覆盖。关键结论：均值 18.71、偏度 1.46，≥35 μg/m³ 仅 10.8%；峰值 23 时、谷值 15 时（1.89 倍）；风速相关系数 −0.478、湿度 +0.338；ACF 1/3/24/48 阶为 0.97/0.85/0.52/0.38。
6. 候选数据集（`candidate_summary.csv`）：C1 基础集、C2 长记忆集、C3 同期集、C4 峰值加权集、C5 日间集、C6 干期集。
7. 最终数据集（`data/final/`、`final_check.csv`）：主用 C1，保留 C3/C4/C5 作辅助集，四套均通过重复时间戳、空值、时间不重叠核验。

候选集在同一模型（梯度提升树）下的验证结果（`candidate_validation.csv`）：

| 数据集 | 特征数 | 样本 | MAE | 高浓度段 MAE |
|---|---|---|---|---|
| C1 基础集 | 36 | 2 370 | 4.062 | 10.350 |
| C2 长记忆集 | 44 | 2 325 | 4.347 | 10.529 |
| C3 同期集 | 30 | 2 373 | 4.542 | 10.765 |
| C4 峰值加权集 | 36 | 2 370 | 4.090 | 8.949 |

长记忆未带来增益（短滞后已吸收主要信息），峰值加权在整体误差几乎不变的情况下把高浓度段 MAE 降低 13.5%，因此主用基础集、峰值场景用加权集。

## 八、如何读取最终数据集

```python
import pandas as pd

# 主用数据集：2 370 行 × 41 列，UTF-8 with BOM
df = pd.read_csv('data/final/dataset_main.csv', encoding='utf-8-sig', parse_dates=['time'])

train = df[df['split'] == 'train']   # 1 896 行，2026-08-31 03:00—11-18 02:00
test = df[df['split'] == 'test']     # 474 行，2026-11-18 03:00—12-07 20:00
feats = [c for c in df.columns
         if c not in ('time', 'y', 'y_grade', 'target_bin', 'split')]
```

- 字段含义见 `data/final/data_dictionary.csv`（41 行，含类型、单位、说明、来源）。
- 切分边界与各组样本数见 `data/final/split_log.csv`（8 行，覆盖四套数据集）。
- 四套数据集：`dataset_main*`（主用）、`dataset_peakweighted*`（峰值加权，含 `sample_weight`）、`dataset_daytime*`（06:00—22:00）、`dataset_coldstart*`（无滞后特征，冷启动对照）。

## 九、仓库与数据说明

- 仓库入库内容：`src/`、`outputs/`、`data/candidates/`、`data/final/`、`requirements.txt`、`README.md`；`data/raw`、`data/clean`、`data/processed` 与 `*.docx` 不入库，前者可由脚本复现，后者含个人信息。
- 三个数据源均为公开可访问接口，未绕过任何登录、验证或访问限制；脚本内置重试与请求间隔，避免高频请求。
- Open-Meteo 数据为模式/再分析产品，与实际监测站浓度存在偏差（实测样本上低 44.8%）；中国天气网的 AQI 为 HJ 633—2012 口径，Open-Meteo 的 `us_aqi` 为美国 EPA 口径，两者不可直接比较，只作趋势核验。
- 数据时间均为 `Asia/Shanghai` 时区，对齐时统一转换为本地时间。