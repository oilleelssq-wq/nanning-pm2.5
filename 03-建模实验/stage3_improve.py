# -*- coding: utf-8 -*-
"""
阶段三 第 6 步：针对案例分析发现的问题实施改进。

案例与误差拆解暴露两个问题：峰值段系统性低估（35—75 段平均偏差 −4.38）、
清洁时段高估（<35 段平均偏差 +0.88），且上午 6—8 时高估明显。
据此实施三类改进，均在相同 dev/val 划分与指标下比较：

- M1 组合模型：极端随机树与岭回归按 1:1 平均，利用线性与树模型误差互补
- M2 两阶段软混合：先估计超标概率 p，再用低浓度回归与峰值回归按 p 加权
- M3 两阶段硬切换：p≥0.5 时取峰值回归，否则取低浓度回归
- M4 概率抬升：在基准预测上加 3×p，抵消峰值段低估

产出：outputs/tables3/improvement.csv、figures3/improvement.png
运行：python src/stage3_improve.py
"""

import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingClassifier
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from stage3_common import FIG, TAB, feature_cols, load, metrics, peak_recall, split_dev_val

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

ET = dict(n_estimators=300, max_features=0.5, min_samples_leaf=1,
          random_state=42, n_jobs=-1)


def evaluate(name, y, pred, note):
    r = metrics(y, pred, name)
    r.update(peak_recall(y, pred))
    r["说明"] = note
    return r


def main():
    df = load("main")
    feats = feature_cols(df)
    dev, val = split_dev_val(df)
    y_val = val["y"].values

    base = ExtraTreesRegressor(**ET).fit(dev[feats], dev["y"])
    p_base = base.predict(val[feats])

    ridge = Pipeline([("sc", StandardScaler()), ("m", Ridge(alpha=0.3))]).fit(dev[feats], dev["y"])
    p_ridge = ridge.predict(val[feats])

    clf = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, random_state=42)
    clf.fit(dev[feats], (dev["y"] >= 35).astype(int))
    p_peak = clf.predict_proba(val[feats])[:, 1]

    low = dev["y"] < 35
    reg_low = ExtraTreesRegressor(**ET).fit(dev.loc[low, feats], dev.loc[low, "y"])
    reg_high = ExtraTreesRegressor(**dict(ET, n_estimators=200, min_samples_leaf=1)).fit(
        dev.loc[~low, feats], dev.loc[~low, "y"])
    p_low = reg_low.predict(val[feats])
    p_high = reg_high.predict(val[feats])

    variants = [
        ("M0 基准（调参极端随机树）", p_base, "第 3 步入选参数"),
        ("M1 组合模型", 0.5 * p_base + 0.5 * p_ridge, "树模型与线性模型 1:1 平均"),
        ("M2 两阶段软混合", p_peak * p_high + (1 - p_peak) * p_low, "按超标概率加权两个分段回归"),
        ("M3 两阶段硬切换", np.where(p_peak >= 0.5, p_high, p_low), "超标概率 ≥0.5 取峰值回归"),
        ("M4 概率抬升", p_base + 3.0 * p_peak, "基准预测加 3×超标概率"),
        ("M5 概率加权组合", p_peak * p_base + (1 - p_peak) * (0.5 * p_base + 0.5 * p_ridge),
         "按超标概率在树模型与组合模型间加权"),
    ]

    rows = [evaluate(n, y_val, p, note) for n, p, note in variants]
    out = pd.DataFrame(rows)[["方案", "说明", "MAE", "RMSE", "R2", "偏差",
                              "峰值段MAE", "峰值召回", "误报率"]]
    out.to_csv(os.path.join(TAB, "improvement.csv"), index=False, encoding="utf-8-sig")
    print(out.to_string(index=False))

    pd.DataFrame({"time": val["time"].values, "y": y_val, "p_peak": p_peak,
                  **{n: p for n, p, _ in variants}}).to_csv(
        os.path.join(TAB, "improvement_predictions.csv"), index=False, encoding="utf-8-sig")

    fig, axes = plt.subplots(1, 2, figsize=(12.4, 4.2))
    x = np.arange(len(out))
    ax = axes[0]
    ax.bar(x - 0.2, out["MAE"], 0.4, label="整体 MAE", color="#2C6E9B")
    ax.bar(x + 0.2, out["峰值段MAE"], 0.4, label="峰值段 MAE", color="#C0392B")
    ax.set_xticks(x)
    ax.set_xticklabels([n.split(" ")[0] for n in out["方案"]], fontsize=9)
    ax.set_ylabel("MAE (μg/m³)")
    ax.set_title("改进前后误差对比")
    ax.legend(frameon=False, fontsize=8)
    ax.grid(axis="y", alpha=0.25)

    ax = axes[1]
    ax.bar(x, out["峰值召回"], 0.5, color="#27AE60", label="峰值召回")
    ax.plot(x, out["误报率"], "o-", color="#8E44AD", label="误报率")
    ax.set_xticks(x)
    ax.set_xticklabels([n.split(" ")[0] for n in out["方案"]], fontsize=9)
    ax.set_ylim(0, 1)
    ax.set_title("峰值预警能力")
    ax.legend(frameon=False, fontsize=8)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "improvement.png"), dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    main()