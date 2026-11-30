# 南宁市 PM2.5 小时浓度预测（机器学习项目实践一）

项目仓库：https://github.com/oilleelssq-wq/nanning-pm2.5

本项目用三个真实数据源构建「未来 3 小时 PM2.5 浓度」预测模型，包含数据采集、特征构建、多模型对比、评估与可视化全流程，可直接复现。

## 一、项目结构

```
nanning-pm25/
├── src/
│   ├── collect_data.py      # 三个数据源的采集脚本（S1/S2/S3）
│   ├── build_features.py    # 多源对齐 + 特征工程，生成建模宽表
│   └── train_eval.py        # 模型训练、评估、图表输出
├── data/
│   ├── raw/                 # 原始数据（脚本自动生成，默认不入库）
│   └── processed/           # 特征宽表 dataset.csv（脚本自动生成）
├── outputs/
│   ├── metrics.csv          # 测试集各模型 MAE / RMSE / R² / 技能得分
│   ├── segment_metrics.csv  # 分浓度段的误差
│   ├── test_predictions.csv # 测试集逐条预测（可做误差分析）
│   └── figures/             # 数据概览、预测对比、散点、特征重要性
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

在项目根目录下依次执行（每一步都依赖上一步产物）：

```bash
# 1) 采集三个数据源（默认回溯 90 天；S3 为逐时快照，可反复运行以积累序列）
python src/collect_data.py --days 90

# 2) 对齐时间戳并构造特征，输出 data/processed/dataset.csv
python src/build_features.py

# 3) 训练与评估，输出 outputs/ 下的指标表与图表
python src/train_eval.py
```

只采集一次实况快照、不采样历史数据时可用 `python src/collect_data.py --skip-s3` 跳过第三源。

## 四、数据源

| 编号 | 数据源 | 入口 | 采集方式 | 采集范围 | 采集数量 |
|---|---|---|---|---|---|
| S1 | Open-Meteo 空气质量 API（CAMS 模式场） | https://air-quality-api.open-meteo.com/v1/air-quality | 按经纬度请求逐小时 JSON，本地落盘 CSV | 2026-09-01—2026-11-30，逐小时，南宁市中心（22.8170°N, 108.3665°E） | 2 184 条 × 8 字段 |
| S2 | Open-Meteo 历史气象 API（ERA5 再分析） | https://archive-api.open-meteo.com/v1/archive | 同上 | 同期逐小时，8 个气象要素 | 2 184 条 × 8 字段 |
| S3 | 中国天气网实况接口（中国气象局观测） | http://d1.weather.com.cn/sk_2d/101300101.html | 解析页面内 JSON 快照，按采集时间追加 | 当前实况（南宁站），需逐时定时运行积累 | 每次 1 条 × 14 字段 |

## 五、方法

- 任务：以 t 时刻的观测为输入，预测 t+3h 的 PM2.5 浓度（回归）。
- 特征：污染物滞后（1/2/3/6/12/24/48 h）、滑动均值与波动、浓度变化量、六项污染物、气象要素、风向正弦余弦分解、小时/星期周期编码，共 43 维。
- 数据划分：按时间顺序前 80% 训练（2026-09-03—11-13），后 20% 测试（11-13—11-30），严格不使用未来信息。
- 模型：持续性基线、岭回归、随机森林、梯度提升树。

## 六、当前结果（测试集 427 个样本）

| 模型 | MAE | RMSE | R² | 相对基线 MAE 改进 |
|---|---|---|---|---|
| 持续性基线 | 5.109 | 7.793 | 0.625 | — |
| 岭回归 | 4.861 | 6.763 | 0.717 | 4.9% |
| 随机森林 | 4.752 | 6.735 | 0.720 | 7.0% |
| 梯度提升树 | 4.553 | 6.602 | 0.731 | 10.9% |

已知问题：高浓度段（≥35 μg/m³，67 个样本）上梯度提升树 MAE 10.49，反而高于持续性基线 8.03，说明模型对峰值存在系统性低估；后续准备用样本加权、分位数回归与两阶段（先判是否超标再预测浓度）处理。

## 七、上传到 GitHub / Gitee

本机未安装 git，可在装好 Git 后于项目根目录执行：

```bash
git init
git add .
git commit -m "南宁PM2.5预测：数据采集、特征工程与模型对比"
git branch -M main
git remote add origin https://github.com/oilleelssq-wq/nanning-pm2.5.git
git push -u origin main
```

仓库中默认不包含 `data/`（由脚本生成），`outputs/` 保留指标与图表，便于他人核对结果。若学校要求提交数据，可删掉 `.gitignore` 中的 `data/` 行后再提交。

## 八、数据说明与合规

- 三个数据源均为公开可访问接口，未绕过任何登录、验证或访问限制；脚本内置重试与请求间隔，避免高频请求。
- Open-Meteo 数据为模式/再分析产品，与实际监测站浓度存在偏差；中国天气网的 AQI 为中国的 HJ 633—2012 口径，Open-Meteo 的 `us_aqi` 为美国 EPA 口径，两者不可直接比较，只作趋势核验。
- 数据时间均为 `Asia/Shanghai` 时区，对齐时统一转换为本地时间。
