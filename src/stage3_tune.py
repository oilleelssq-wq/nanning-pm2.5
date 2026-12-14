# -*- coding: utf-8 -*-
"""
阶段三 第 3 步：参数调整。

从初始比较中选出三个有改进空间的模型做网格搜索：
- Ridge：正则强度 alpha
- ExtraTrees：树数量、每次分裂的候选特征比例、叶节点最小样本
- HistGradientBoosting：学习率、迭代轮数、叶节点数、L2 正则
数据划分、输入特征、指标与第 2 步完全一致（dev 训练、val 验证）。
产出：outputs/tables3/tuning_<model>.csv、tuning_summary.csv、figures3/tuning.png
运行：python src/stage3_tune.py
"""

import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from stage3_common import FIG, TAB, feature_cols, load, metrics, split_dev_val

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

GRIDS = {
    "Ridge": [
        {"alpha": 0.1}, {"alpha": 0.3}, {"alpha": 1.0}, {"alpha": 3.0},
        {"alpha": 10.0}, {"alpha": 30.0}, {"alpha": 100.0},
    ],
    "ExtraTrees": [
        {"n_estimators": 300, "max_features": 1.0, "min_samples_leaf": 1},
        {"n_estimators": 300, "max_features": 0.5, "min_samples_leaf": 1},
        {"n_estimators": 300, "max_features": 0.5, "min_samples_leaf": 2},
        {"n_estimators": 500, "max_features": 0.5, "min_samples_leaf": 2},
        {"n_estimators": 500, "max_features": 0.3, "min_samples_leaf": 2},
        {"n_estimators": 500, "max_features": 0.5, "min_samples_leaf": 4},
        {"n_estimators": 300, "max_features": 0.5, "min_samples_leaf": 6},
    ],
    "HistGradientBoosting": [
        {"learning_rate": 0.05, "max_iter": 300, "max_leaf_nodes": 15, "l2_regularization": 0.0},
        {"learning_rate": 0.05, "max_iter": 500, "max_leaf_nodes": 15, "l2_regularization": 1.0},
        {"learning_rate": 0.03, "max_iter": 800, "max_leaf_nodes": 15, "l2_regularization": 1.0},
        {"learning_rate": 0.05, "max_iter": 500, "max_leaf_nodes": 31, "l2_regularization": 1.0},
        {"learning_rate": 0.05, "max_iter": 500, "max_leaf_nodes": 7, "l2_regularization": 0.0},
        {"learning_rate": 0.02, "max_iter": 1200, "max_leaf_nodes": 15, "l2_regularization": 1.0},
        {"learning_rate": 0.08, "max_iter": 300, "max_leaf_nodes": 15, "l2_regularization": 5.0},
    ],
}


def make(name, p, seed=42):
    if name == "Ridge":
        return Pipeline([("sc", StandardScaler()), ("m", Ridge(alpha=p["alpha"]))])
    if name == "ExtraTrees":
        return ExtraTreesRegressor(random_state=seed, n_jobs=-1, **p)
    return HistGradientBoostingRegressor(random_state=seed, **p)


def main():
    df = load("main")
    feats = feature_cols(df)
    dev, val = split_dev_val(df)

    summary = []
    curves = {}
    for name, grid in GRIDS.items():
        rows = []
        for p in grid:
            model = make(name, p)
            model.fit(dev[feats], dev["y"])
            pred = model.predict(val[feats])
            r = metrics(val["y"], pred)
            rows.append({"参数": ", ".join(f"{k}={v}" for k, v in p.items()), **r})
        t = pd.DataFrame(rows).sort_values("MAE").reset_index(drop=True)
        t.to_csv(os.path.join(TAB, f"tuning_{name}.csv"), index=False, encoding="utf-8-sig")
        best = t.iloc[0]
        summary.append({"模型": name, "初始MAE": None, "最优参数": best["参数"],
                        "最优MAE": best["MAE"], "最优RMSE": best["RMSE"],
                        "最优峰值MAE": best["峰值段MAE"]})
        curves[name] = t
        print(f"\n== {name} ==")
        print(t.to_string(index=False))

    pd.DataFrame(summary).to_csv(os.path.join(TAB, "tuning_summary.csv"),
                                index=False, encoding="utf-8-sig")

    fig, axes = plt.subplots(1, 3, figsize=(14.4, 4.0))
    for ax, (name, t) in zip(axes, curves.items()):
        ax.plot(range(len(t)), t["MAE"], "o-", color="#2C6E9B", label="MAE")
        ax.plot(range(len(t)), t["峰值段MAE"], "s--", color="#C0392B", label="峰值段 MAE")
        ax.set_title(name)
        ax.set_xlabel("参数组合（按 MAE 升序）")
        ax.set_ylabel("μg/m³")
        ax.grid(alpha=0.25)
        ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "tuning.png"), dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    main()