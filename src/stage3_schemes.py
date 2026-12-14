# -*- coding: utf-8 -*-
"""
阶段三 第 4 步：数据方案比较。

统一模型（调参后的极端随机树：n_estimators=300、max_features=0.5、min_samples_leaf=1）、
统一指标（MAE / RMSE / R² / 峰值段 MAE），每次只改一项数据设置：

1. 主用数据集（基准）
2. 冷启动集：去掉全部滞后与滚动特征
3. 峰值加权集：y≥35 样本权重 3 倍
4. 日间集：仅 06:00—22:00 样本
5. 近期样本：主用数据集只用最近 60 天训练（缩短训练时间范围）

各方案在自身验证集上评价；日间集的验证集仅含日间样本，单独标注。
产出：outputs/tables3/data_schemes.csv、figures3/data_schemes.png
运行：python src/stage3_schemes.py
"""

import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesRegressor

from stage3_common import FIG, TAB, feature_cols, load, metrics, peak_recall, split_dev_val

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

PARAMS = dict(n_estimators=300, max_features=0.5, min_samples_leaf=1,
              random_state=42, n_jobs=-1)


def run_scheme(name, df, note, train_mask=None, val_filter=None, weighted=False):
    dev, val = split_dev_val(df)
    if val_filter is not None:
        dev = dev[val_filter(dev)].reset_index(drop=True)
        val = val[val_filter(val)].reset_index(drop=True)
    if train_mask is not None:
        dev = dev[train_mask(dev)].reset_index(drop=True)

    feats = feature_cols(df)
    model = ExtraTreesRegressor(**PARAMS)
    if weighted and "sample_weight" in dev.columns:
        model.fit(dev[feats], dev["y"], sample_weight=dev["sample_weight"])
    else:
        model.fit(dev[feats], dev["y"])
    pred = model.predict(val[feats])
    r = metrics(val["y"], pred, name)
    r.update(peak_recall(val["y"], pred))
    r.update({"说明": note, "训练样本": len(dev), "验证样本": len(val),
              "特征数": len(feats),
              "训练时间范围": f"{dev['time'].min():%m-%d %H}—{dev['time'].max():%m-%d %H}"})
    return r, pd.DataFrame({"time": val["time"].values, "y": val["y"].values,
                            "pred": pred, "方案": name})


def main():
    rows, preds = [], []

    df = load("main")
    r, p = run_scheme("主用数据集", df, "基准：36 个特征、全训练期")
    rows.append(r); preds.append(p)

    df_c = load("coldstart")
    r, p = run_scheme("冷启动集", df_c, "去掉全部滞后与滚动特征（30 个特征）")
    rows.append(r); preds.append(p)

    df_p = load("peakweighted")
    r, p = run_scheme("峰值加权集", df_p, "y≥35 样本权重 3 倍", weighted=True)
    rows.append(r); preds.append(p)

    df_d = load("daytime")
    r, p = run_scheme("日间集", df_d, "仅 06:00—22:00 样本，验证集同步限制",
                      val_filter=lambda d: d["hour"].between(6, 22))
    rows.append(r); preds.append(p)

    df_r = load("main")
    t_end = df_r[df_r["split"] == "train"]["time"].max()
    cutoff = t_end - pd.Timedelta(days=60)
    r, p = run_scheme("近期60天", df_r, "只用训练集中最近 60 天的样本",
                      train_mask=lambda d: d["time"] >= cutoff)
    rows.append(r); preds.append(p)

    out = pd.DataFrame(rows)
    out = out[["方案", "说明", "训练样本", "验证样本", "特征数", "训练时间范围",
               "MAE", "RMSE", "R2", "偏差", "峰值段MAE", "峰值召回", "误报率"]]
    out.to_csv(os.path.join(TAB, "data_schemes.csv"), index=False, encoding="utf-8-sig")
    pd.concat(preds).to_csv(os.path.join(TAB, "scheme_predictions.csv"),
                            index=False, encoding="utf-8-sig")
    print(out.to_string(index=False))

    fig, axes = plt.subplots(1, 2, figsize=(12.6, 4.2))
    x = np.arange(len(out))
    ax = axes[0]
    ax.bar(x - 0.2, out["MAE"], 0.4, label="整体 MAE", color="#2C6E9B")
    ax.bar(x + 0.2, out["峰值段MAE"], 0.4, label="峰值段 MAE", color="#C0392B")
    ax.set_xticks(x)
    ax.set_xticklabels(out["方案"], rotation=20, fontsize=9)
    ax.set_ylabel("MAE (μg/m³)")
    ax.set_title("数据方案比较：误差")
    ax.legend(frameon=False, fontsize=8)
    ax.grid(axis="y", alpha=0.25)

    ax = axes[1]
    ax.bar(x, out["训练样本"], color="#7F8C8D")
    for i, v in enumerate(out["训练样本"]):
        ax.text(i, v + 15, str(v), ha="center", fontsize=8)
    ax.set_xticks(x)
    ax.set_xticklabels(out["方案"], rotation=20, fontsize=9)
    ax.set_ylabel("训练样本数")
    ax.set_title("各方案训练样本量")
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "data_schemes.png"), dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    main()