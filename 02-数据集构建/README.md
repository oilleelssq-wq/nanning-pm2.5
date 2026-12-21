# 02 数据集构建

本目录对应实践二：数据盘点与质量检查、多源整合与样本溯源、探索性分析、6 套候选数据集、最终数据集与字段说明。

## 文件

| 文件 | 作用 | 主要产物 |
|---|---|---|
| `stage2_quality.py` | 盘点三源字段与时间覆盖；7 类质量规则检查；6 条清洗规则 | `outputs/tables/inventory.csv`、`quality_checks.csv`、`quality_summary.json` |
| `stage2_integrate.py` | S1×S2 按整点内连接、S3 最近整点匹配、重复样本检查、单条样本溯源 | `outputs/tables/integration_*.csv` |
| `stage2_eda.py` | 6 个探索性问题（分布、日变化、气象影响、时间依赖、污染物协同、覆盖） | `outputs/figures_eda/q1—q6.png` |
| `stage2_candidates.py` | 构建 C1 基础、C2 长记忆、C3 同期、C4 峰值加权、C5 日间、C6 干期 | `data/candidates/C1—C6.csv` |
| `stage2_validate.py` | 用同一模型（极端随机树）比较 6 套候选集，判断差异是否真实 | `outputs/tables/candidate_validation.csv` |
| `stage2_finalize.py` | 最终数据集落盘、字段说明、划分记录与四项核验 | `data/final/dataset_*.csv`、`data_dictionary.csv`、`split_log.csv` |
| `build_dataset_report.py` | 生成数据集报告 DOCX（本地保留，不入库） | — |

## 运行

```bash
python 02-数据集构建/stage2_quality.py
python 02-数据集构建/stage2_integrate.py
python 02-数据集构建/stage2_eda.py
python 02-数据集构建/stage2_candidates.py
python 02-数据集构建/stage2_validate.py
python 02-数据集构建/stage2_finalize.py
```

依赖阶段一的 `data/raw/`。脚本按顺序执行，后一步读取前一步落盘的结果。

## 关键结论

1. 质量检查发现 4 类真问题：S3 的格式/单位污染、S2 的 `wind_direction=360`（应为 0）、AQI 口径混用（美国 EPA 与中国 HJ 633—2012）、极低值疑似仪器下限。对应清洗规则 R1—R6 全部落成代码，可复现。
2. 整合阶段 S1×S2 时间戳 100% 匹配，S3 仅 1 条可对齐，因此 S3 不进入训练特征，只作为口径校验证据。
3. 6 套候选集的差异在验证集上多数不显著（冷启动 +0.101、峰值加权 −0.012），说明"加更多历史"不是当前瓶颈；因此主数据集选结构最简单的 C1，其余三套作为敏感性与鲁棒性对照保留。
4. 最终主数据集 `data/final/dataset_main.csv`：2 370 行 × 41 列（36 特征 + 时间 + 切分 + 目标 + 辅助列），训练 1 896 条、测试 474 条，切分点 2026-11-18 03:00，四项核验（重复时间戳、空值、时间不重叠、样本数守恒）全部通过。