# -*- coding: utf-8 -*-
"""
阶段二 · 候选数据集的可用性验证（轻量，用于支撑最终选择）。

用同一模型（梯度提升树）在同一任务上分别训练 C1—C4，比较整体误差与
高浓度段（y≥35）误差，说明数据集设计差异带来的实际影响。
注意：本步不追求最优精度，只用于检验数据集是否可用、差异是否有意义。

输出：outputs/tables/candidate_validation.csv、outputs/figures_eda/candidate_validation.png
运行：python src/stage2_validate.py
"""

import os
import warnings

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error

warnings.filterwarnings("ignore")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAND = os.path.join(BASE_DIR, "data", "candidates")
TAB = os.path.join(BASE_DIR, "outputs", "tables")
FIG = os.path.join(BASE_DIR, "outputs", "figures_eda")

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


def run(cid, name, use_weight=False):
    df = pd.read_csv(os.path.join(CAND, f"{cid}.csv"), encoding="utf-8-sig", parse_dates=["time"])
    df = df.sort_values("time").reset_index(drop=True)
    feats = [c for c in df.columns if c not in ("time", "y", "y_grade", "target_bin", "sample_weight")]
    n = int(len(df) * 0.8)
    tr, te = df.iloc[:n], df.iloc[n:]

    model = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.06, random_state=42)
    if use_weight and "sample_weight" in tr.columns:
        model.fit(tr[feats], tr["y"], sample_weight=tr["sample_weight"])
    else:
        model.fit(tr[feats], tr["y"])
    pred = model.predict(te[feats])
    y = te["y"].values

    base = te["pm2_5"].values  # 持续性基线
    mask = y >= 35
    return {
        "候选集": name, "特征数": len(feats), "训练样本": len(tr), "测试样本": len(te),
        "MAE": round(mean_absolute_error(y, pred), 3),
        "RMSE": round(np.sqrt(mean_squared_error(y, pred)), 3),
        "高浓度段MAE": round(mean_absolute_error(y[mask], pred[mask]), 3),
        "高浓度段样本": int(mask.sum()),
        "基线MAE": round(mean_absolute_error(y, base), 3),
        "基线高浓度MAE": round(mean_absolute_error(y[mask], base[mask]), 3),
    }


def main():
    rows = [
        run("C1", "C1 基础集"),
        run("C2", "C2 长记忆集"),
        run("C3", "C3 同期集"),
        run("C4", "C4 峰值加权集", use_weight=True),
    ]
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(TAB, "candidate_validation.csv"), index=False, encoding="utf-8-sig")
    print(out.to_string(index=False))

    fig, ax = plt.subplots(figsize=(7.6, 3.8))
    x = np.arange(len(out))
    w = 0.36
    ax.bar(x - w / 2, out["MAE"], w, label="整体 MAE", color="#2C6E9B")
    ax.bar(x + w / 2, out["高浓度段MAE"], w, label="高浓度段 MAE（y≥35）", color="#C0392B")
    ax.plot(x, out["基线MAE"], "k--", lw=1, label="持续性基线整体 MAE")
    ax.set_xticks(x)
    ax.set_xticklabels(out["候选集"], fontsize=9)
    ax.set_ylabel("MAE (μg/m³)")
    ax.set_title("四套候选数据集在同一模型下的误差对比")
    ax.legend(frameon=False, fontsize=8)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "candidate_validation.png"), dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    main()