# -*- coding: utf-8 -*-
"""
阶段三 第 8—9 步：确定最终方案、用预留测试集测试、保存模型。

- 训练：使用 dataset_main 的完整训练集（1896 条，2026-08-31 03:00—11-18 02:00）
- 测试：预留测试集（474 条，2026-11-18 03:00—12-07 20:00），只在本次使用
- 对比：持续性基线、岭回归、调参极端随机树（S1）、概率加权组合（S2，入选）
- 保存：models/model_et.joblib（S1）、models/model_final.joblib（S2 组合）、models/manifest.json
产出：outputs/tables3/final_test.csv、test_predictions.csv、test_segment.csv、figures3/final_test.png
运行：python src/stage3_final.py
"""

import json
import os

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingClassifier
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from stage3_common import (FIG, MODEL_DIR, TAB, feature_cols, load, metrics,
                           peak_recall)

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

ET_PARAMS = dict(n_estimators=300, max_features=0.5, min_samples_leaf=1,
                 random_state=42, n_jobs=-1)


def main():
    df = load("main")
    feats = feature_cols(df)
    tr = df[df["split"] == "train"].reset_index(drop=True)
    te = df[df["split"] == "test"].reset_index(drop=True)

    et = ExtraTreesRegressor(**ET_PARAMS).fit(tr[feats], tr["y"])
    ridge = Pipeline([("sc", StandardScaler()), ("m", Ridge(alpha=0.3))]).fit(tr[feats], tr["y"])
    clf = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05,
                                         random_state=42).fit(tr[feats], (tr["y"] >= 35).astype(int))

    p_et = et.predict(te[feats])
    p_ridge = ridge.predict(te[feats])
    p_peak = clf.predict_proba(te[feats])[:, 1]
    p_mix = p_peak * p_et + (1 - p_peak) * (0.5 * p_et + 0.5 * p_ridge)
    p_base = te["pm2_5"].values

    y = te["y"].values
    rows = []
    for name, pred, note in (
        ("持续性基线", p_base, "参照方法"),
        ("岭回归", p_ridge, "线性模型，alpha=0.3"),
        ("S1 调参极端随机树", p_et, "300 树、max_features=0.5"),
        ("S2 概率加权组合（入选）", p_mix, "树模型 + 岭回归，按超标概率加权"),
    ):
        m = metrics(y, pred, name)
        m.update(peak_recall(y, pred))
        m["说明"] = note
        rows.append(m)
    out = pd.DataFrame(rows)[["方案", "说明", "MAE", "RMSE", "R2", "偏差",
                              "峰值段MAE", "峰值召回", "误报率"]]
    out.to_csv(os.path.join(TAB, "final_test.csv"), index=False, encoding="utf-8-sig")
    print(out.to_string(index=False))

    # 测试集逐条结果与分段误差
    pred_df = pd.DataFrame({"time": te["time"], "y": y, "S2_pred": p_mix, "S1_pred": p_et,
                            "持续_pred": p_base, "p_peak": p_peak})
    pred_df.to_csv(os.path.join(TAB, "test_predictions.csv"), index=False, encoding="utf-8-sig")

    seg = pd.cut(y, [-1, 35, 75, 500], labels=["<35", "35—75", "≥75"])
    sg = (pred_df.groupby(seg, observed=True)
          .apply(lambda d: pd.Series({
              "样本": len(d),
              "S2_MAE": round(np.mean(np.abs(d["S2_pred"] - d["y"])), 3),
              "S1_MAE": round(np.mean(np.abs(d["S1_pred"] - d["y"])), 3),
              "持续_MAE": round(np.mean(np.abs(d["持续_pred"] - d["y"])), 3),
          }))
          .reset_index())
    sg.to_csv(os.path.join(TAB, "test_segment.csv"), index=False, encoding="utf-8-sig")
    print("\n分段误差：")
    print(sg.to_string(index=False))

    # 保存模型
    joblib.dump({"model": et, "features": feats, "params": ET_PARAMS,
                 "train_range": [str(tr["time"].min()), str(tr["time"].max())]},
                os.path.join(MODEL_DIR, "model_et.joblib"), compress=3)
    joblib.dump({"et": et, "ridge": ridge, "clf": clf, "features": feats,
                 "et_params": ET_PARAMS,
                 "ridge_alpha": 0.3, "clf_params": {"max_iter": 300, "learning_rate": 0.05},
                 "train_range": [str(tr["time"].min()), str(tr["time"].max())],
                 "test_metrics": out.set_index("方案").to_dict(orient="index")},
                os.path.join(MODEL_DIR, "model_final.joblib"), compress=3)
    manifest = {
        "task": "南宁市 PM2.5 未来 3 小时浓度预测",
        "target": "y = t+3 小时 PM2.5 浓度（μg/m³）",
        "features": feats,
        "train_rows": int(len(tr)), "test_rows": int(len(te)),
        "train_range": [str(tr["time"].min()), str(tr["time"].max())],
        "test_range": [str(te["time"].min()), str(te["time"].max())],
        "final_model": "S2 概率加权组合（极端随机树 + 岭回归，按超标概率加权）",
        "files": {"model_et.joblib": "S1 极端随机树单模型",
                  "model_final.joblib": "S2 入选组合模型"},
        "test_metrics": out.to_dict(orient="records"),
    }
    with open(os.path.join(MODEL_DIR, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)
    print("\n模型已保存到 models/")

    # 图：测试集时间序列 + 散点
    fig, axes = plt.subplots(2, 1, figsize=(12.4, 6.6), height_ratios=[1.4, 1])
    ax = axes[0]
    ax.plot(te["time"], y, lw=1.0, label="实测", color="#333333")
    ax.plot(te["time"], p_mix, lw=0.9, label="S2 组合预测", color="#2C6E9B", alpha=0.85)
    ax.plot(te["time"], p_base, lw=0.8, label="持续性基线", color="#C0392B", alpha=0.6, ls="--")
    ax.axhline(35, color="#8E44AD", lw=0.8, ls=":")
    ax.set_ylabel("PM2.5 (μg/m³)")
    ax.set_title("预留测试集：实测与预测（虚线为 35 μg/m³ 阈值）")
    ax.legend(frameon=False, fontsize=8, ncol=3)
    ax.grid(alpha=0.25)

    ax = axes[1]
    ax.scatter(y, p_mix, s=12, alpha=0.65, color="#2C6E9B", edgecolor="none", label="S2 组合")
    lim = [0, max(y.max(), p_mix.max()) + 3]
    ax.plot(lim, lim, "k--", lw=1)
    ax.set_xlim(lim); ax.set_ylim(lim)
    ax.set_xlabel("实测 (μg/m³)")
    ax.set_ylabel("预测 (μg/m³)")
    ax.set_title("测试集预测—实测散点")
    ax.legend(frameon=False, fontsize=8)
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "final_test.png"), dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    main()