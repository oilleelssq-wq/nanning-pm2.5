# -*- coding: utf-8 -*-
"""
阶段三 第 1—2 步：建模任务设定、参照方法与五种以上机器学习方法的初始比较。

- 数据：data/final/dataset_main.csv，训练集再按时间切 dev/val（80/20），测试集全程不参与
- 指标：MAE（主）、RMSE、R²、偏差、峰值段（y≥35）MAE
- 参照：持续性基线（直接把 t 时刻浓度当作 t+3 时刻预测）
- 模型：Ridge、KNN、SVR、MLP、随机森林、极端随机树、梯度提升树、直方图梯度提升树，均用库默认参数
- 产出：outputs/tables3/model_compare.csv、val_predictions.csv；outputs/figures3/model_compare.png
运行：python src/stage3_compare.py
"""

import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from stage3_common import (FIG, TAB, build_model, feature_cols, load, metrics,
                           peak_recall, split_dev_val)

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

MODELS = ["Ridge", "KNN", "SVR", "MLP", "RandomForest", "ExtraTrees",
          "GradientBoosting", "HistGradientBoosting"]


def main():
    df = load("main")
    feats = feature_cols(df)
    dev, val = split_dev_val(df)
    print(f"dev {len(dev)} 条 / val {len(val)} 条；特征 {len(feats)} 个")

    rows = []
    # 参照方法：持续性基线
    base_pred = val["pm2_5"].values
    r = metrics(val["y"], base_pred, "持续性基线")
    r.update(peak_recall(val["y"], base_pred))
    rows.append(r)

    preds = pd.DataFrame({"time": val["time"].values, "y": val["y"].values,
                          "持续性基线": base_pred})
    for key in MODELS:
        model = build_model(key)
        model.fit(dev[feats], dev["y"])
        p = model.predict(val[feats])
        preds[key] = p
        r = metrics(val["y"], p, key)
        r.update(peak_recall(val["y"], p))
        rows.append(r)
        print(f"{key:22s} MAE {r['MAE']:.3f} RMSE {r['RMSE']:.3f} "
              f"R2 {r['R2']:.3f} 峰值段 {r['峰值段MAE']:.3f} 召回 {r['峰值召回']}")

    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(TAB, "model_compare.csv"), index=False, encoding="utf-8-sig")
    preds.to_csv(os.path.join(TAB, "val_predictions.csv"), index=False, encoding="utf-8-sig")

    # 误差对比图
    ml = out[out["方案"] != "持续性基线"]
    fig, axes = plt.subplots(1, 2, figsize=(12.6, 4.4))
    order = out.sort_values("MAE")
    ax = axes[0]
    bars = ax.barh(order["方案"], order["MAE"],
                   color=["#999999" if n == "持续性基线" else "#2C6E9B" for n in order["方案"]])
    for b, v in zip(bars, order["MAE"]):
        ax.text(v + 0.05, b.get_y() + b.get_height() / 2, f"{v:.2f}", va="center", fontsize=8)
    ax.set_xlabel("验证集 MAE (μg/m³)")
    ax.set_title("各方案整体误差（低者优）")
    ax.invert_yaxis()
    ax.grid(axis="x", alpha=0.25)

    ax = axes[1]
    order2 = out.sort_values("峰值段MAE")
    bars = ax.barh(order2["方案"], order2["峰值段MAE"],
                   color=["#999999" if n == "持续性基线" else "#C0392B" for n in order2["方案"]])
    for b, v in zip(bars, order2["峰值段MAE"]):
        ax.text(v + 0.08, b.get_y() + b.get_height() / 2, f"{v:.2f}", va="center", fontsize=8)
    ax.set_xlabel("峰值段 MAE (μg/m³，y≥35)")
    ax.set_title(f"峰值段误差（{int(ml['峰值段样本'].iloc[0])} 个样本）")
    ax.invert_yaxis()
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "model_compare.png"), dpi=160)
    plt.close(fig)
    print("已输出 model_compare.csv / val_predictions.csv / model_compare.png")


if __name__ == "__main__":
    main()