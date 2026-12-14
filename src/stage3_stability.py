# -*- coding: utf-8 -*-
"""
阶段三 第 7 步：稳定性检验。

两套代表性方案：
- S1 基准：调参后的极端随机树（M0）
- S2 改进：概率加权组合模型（M5）

每轮改变一项实验设置：
1. 固定划分，换 5 个随机种子（42、7、2024、123、999）重新训练；
2. 把验证集比例由 20% 改为 25%（划分边界改变），再用同样 5 个种子重跑。
两套方案在每轮使用完全相同的划分与指标，记录 MAE、峰值段 MAE、峰值召回。
产出：outputs/tables3/stability.csv、figures3/stability.png
运行：python src/stage3_stability.py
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

SEEDS = [42, 7, 2024, 123, 999]


def run_once(df, feats, val_ratio, seed):
    dev, val = split_dev_val(df, val_ratio)
    et = ExtraTreesRegressor(n_estimators=300, max_features=0.5, min_samples_leaf=1,
                             random_state=seed, n_jobs=-1).fit(dev[feats], dev["y"])
    ridge = Pipeline([("sc", StandardScaler()),
                      ("m", Ridge(alpha=0.3))]).fit(dev[feats], dev["y"])
    clf = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05,
                                         random_state=seed).fit(dev[feats], (dev["y"] >= 35).astype(int))
    p_et = et.predict(val[feats])
    p_ridge = ridge.predict(val[feats])
    p_peak = clf.predict_proba(val[feats])[:, 1]
    p_mix = p_peak * p_et + (1 - p_peak) * (0.5 * p_et + 0.5 * p_ridge)

    rows = []
    for name, pred in (("S1 基准", p_et), ("S2 改进", p_mix)):
        m = metrics(val["y"], pred)
        m.update(peak_recall(val["y"], pred))
        rows.append({"验证比例": f"{int((1 - val_ratio) * 100)}/{int(val_ratio * 100)}",
                     "随机种子": seed, "方案": name,
                     "MAE": m["MAE"], "RMSE": m["RMSE"], "R2": m["R2"],
                     "峰值段MAE": m["峰值段MAE"], "峰值召回": m["峰值召回"]})
    return rows


def main():
    df = load("main")
    feats = feature_cols(df)
    rows = []
    for ratio in (0.2, 0.25):
        for seed in SEEDS:
            rows.extend(run_once(df, feats, ratio, seed))
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(TAB, "stability.csv"), index=False, encoding="utf-8-sig")

    agg = (out.groupby(["验证比例", "方案"])
           .agg(MAE均值=("MAE", "mean"), MAE标准差=("MAE", "std"),
                峰值MAE均值=("峰值段MAE", "mean"), 峰值MAE标准差=("峰值段MAE", "std"),
                召回均值=("峰值召回", "mean"))
           .round(3).reset_index())
    agg.to_csv(os.path.join(TAB, "stability_summary.csv"), index=False, encoding="utf-8-sig")
    print(agg.to_string(index=False))

    # 每轮两方案差值，判断优劣是否反转
    wide = out.pivot_table(index=["验证比例", "随机种子"], columns="方案", values="MAE")
    wide["差值(S2-S1)"] = (wide["S2 改进"] - wide["S1 基准"]).round(3)
    wide.to_csv(os.path.join(TAB, "stability_diff.csv"), encoding="utf-8-sig")
    print("\n每轮两方案 MAE 差值（负值表示改进方案更好）：")
    print(wide.to_string())

    fig, axes = plt.subplots(1, 2, figsize=(12.4, 4.2))
    for ax, metric, title in ((axes[0], "MAE", "整体 MAE"),
                              (axes[1], "峰值段MAE", "峰值段 MAE")):
        for i, (ratio, g) in enumerate(out.groupby("验证比例")):
            for j, (name, gg) in enumerate(g.groupby("方案")):
                xs = np.arange(len(SEEDS)) + i * 6 + j * 0.3
                ax.plot(xs, gg.sort_values("随机种子")[metric], "o-",
                        label=f"{ratio} {name}", ms=4)
        ax.set_xticks(np.arange(len(SEEDS)) + 6 * 0.5)
        ax.set_xticklabels([str(s) for s in SEEDS])
        ax.set_xlabel("随机种子（左：80/20 划分，右：75/25 划分）")
        ax.set_ylabel("μg/m³")
        ax.set_title(f"{title} 的种子波动")
        ax.grid(alpha=0.25)
        ax.legend(frameon=False, fontsize=7, ncol=2)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "stability.png"), dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    main()