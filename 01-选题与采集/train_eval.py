# -*- coding: utf-8 -*-
"""
建模与评估脚本：预测南宁市未来 3 小时 PM2.5 浓度。

流程：
  1) 按时间顺序切分训练集/测试集（前 80% 训练，后 20% 测试，避免用到未来信息）
  2) 以"持续性预测"（用当前浓度当作未来浓度）作为参照基线
  3) 比较岭回归、随机森林、梯度提升树三类模型
  4) 输出 MAE / RMSE / R2 / 相对基线的技能得分，并绘制对比图与特征重要性图

输出：outputs/metrics.csv、outputs/test_predictions.csv、outputs/*.png
"""

import os
import warnings

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PATH = os.path.join(BASE_DIR, "data", "processed", "dataset.csv")
OUT_DIR = os.path.join(BASE_DIR, "outputs")
FIG_DIR = os.path.join(BASE_DIR, "outputs", "figures")

# 中文字体（Windows 自带微软雅黑）
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

# 不作为特征的列：时间戳、标签及其派生列
DROP_COLS = ["time", "y", "y_grade"]


def load_data():
    df = pd.read_csv(DATA_PATH, encoding="utf-8-sig", parse_dates=["time"])
    df = df.sort_values("time").reset_index(drop=True)
    feature_cols = [c for c in df.columns if c not in DROP_COLS]
    return df, feature_cols


def split_by_time(df, train_ratio=0.8):
    """按时间顺序切分，保证训练集全部早于测试集。"""
    n = int(len(df) * train_ratio)
    return df.iloc[:n].copy(), df.iloc[n:].copy()


def evaluate(name, y_true, y_pred, baseline_mae=None):
    mae = mean_absolute_error(y_true, y_pred)
    rmse = np.sqrt(mean_squared_error(y_true, y_pred))
    r2 = r2_score(y_true, y_pred)
    skill = 1 - mae / baseline_mae if baseline_mae else np.nan
    return {"模型": name, "MAE": mae, "RMSE": rmse, "R2": r2, "相对基线MAE改进": skill}


def main():
    os.makedirs(FIG_DIR, exist_ok=True)
    df, features = load_data()
    train, test = split_by_time(df)

    print(f"训练集: {len(train)} 条 ({train['time'].min()} ~ {train['time'].max()})")
    print(f"测试集: {len(test)} 条 ({test['time'].min()} ~ {test['time'].max()})")

    X_train, y_train = train[features], train["y"]
    X_test, y_test = test[features], test["y"]

    results = []
    preds = {}

    # ---------- 0. 基线：持续性预测（y_hat = 当前 PM2.5）----------
    base_pred = test["pm2_5"].values
    base_mae = mean_absolute_error(y_test, base_pred)
    results.append(evaluate("持续性基线", y_test, base_pred))
    preds["持续性基线"] = base_pred

    # ---------- 1. 岭回归：线性参照，需先标准化 ----------
    ridge = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
    ridge.fit(X_train, y_train)
    p_ridge = ridge.predict(X_test)
    results.append(evaluate("岭回归", y_test, p_ridge, baseline_mae=base_mae))
    preds["岭回归"] = p_ridge

    # ---------- 2. 随机森林：能自动捕捉非线性与交互 ----------
    rf = RandomForestRegressor(n_estimators=300, min_samples_leaf=2,
                               max_features=1 / 3, n_jobs=-1, random_state=42)
    rf.fit(X_train, y_train)
    p_rf = rf.predict(X_test)
    results.append(evaluate("随机森林", y_test, p_rf, baseline_mae=base_mae))
    preds["随机森林"] = p_rf

    # ---------- 3. 梯度提升树：逐棵拟合残差，通常精度更高 ----------
    hgb = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.06,
                                        max_depth=None, random_state=42)
    hgb.fit(X_train, y_train)
    p_hgb = hgb.predict(X_test)
    results.append(evaluate("梯度提升树", y_test, p_hgb, baseline_mae=base_mae))
    preds["梯度提升树"] = p_hgb

    metrics = pd.DataFrame(results)
    metrics.to_csv(os.path.join(OUT_DIR, "metrics.csv"), index=False, encoding="utf-8-sig")
    print("\n=== 测试集评估结果 ===")
    print(metrics.to_string(index=False, float_format=lambda v: f"{v:.4f}"))

    # 分段误差：低浓度与较高浓度样本上的表现差异（体现样本不平衡带来的困难）
    seg = []
    for name, p in preds.items():
        for seg_name, mask in [("低浓度(<35)", y_test < 35), ("较高浓度(>=35)", y_test >= 35)]:
            seg.append({"模型": name, "样本段": seg_name, "样本数": int(mask.sum()),
                        "MAE": mean_absolute_error(y_test[mask], p[mask]),
                        "RMSE": np.sqrt(mean_squared_error(y_test[mask], p[mask]))})
    seg_df = pd.DataFrame(seg)
    seg_df.to_csv(os.path.join(OUT_DIR, "segment_metrics.csv"), index=False, encoding="utf-8-sig")
    print("\n=== 分浓度段误差 ===")
    print(seg_df.to_string(index=False, float_format=lambda v: f"{v:.4f}"))

    # 保存测试集逐条预测，便于复现图表与误差分析
    out_pred = test[["time", "pm2_5", "y"]].copy()
    for k, v in preds.items():
        out_pred[k] = v
    out_pred.to_csv(os.path.join(OUT_DIR, "test_predictions.csv"), index=False, encoding="utf-8-sig")

    # ---------------- 图 1：测试集时序对比 ----------------
    fig, ax = plt.subplots(figsize=(11, 4.2))
    ax.plot(out_pred["time"], out_pred["y"], label="实测 PM2.5", color="#333333", lw=1.2)
    ax.plot(out_pred["time"], out_pred["持续性基线"], label="持续性基线",
            color="#999999", lw=1.0, ls="--")
    ax.plot(out_pred["time"], out_pred["梯度提升树"], label="梯度提升树预测",
            color="#C0392B", lw=1.2)
    ax.set_ylabel("PM2.5 浓度 (μg/m³)")
    ax.set_title("测试集：未来 3 小时 PM2.5 预测与实测对比")
    ax.legend(frameon=False, ncol=3)
    ax.grid(alpha=0.25)
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "test_timeseries.png"), dpi=160)
    plt.close(fig)

    # ---------------- 图 2：预测-实测散点 ----------------
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.6), sharey=True)
    for ax, name in zip(axes, ["持续性基线", "岭回归", "梯度提升树"]):
        ax.scatter(y_test, preds[name], s=10, alpha=0.55, color="#2C6E9B")
        lim = [0, max(y_test.max(), 60)]
        ax.plot(lim, lim, color="#C0392B", lw=1, ls="--")
        ax.set_title(name)
        ax.set_xlabel("实测 (μg/m³)")
    axes[0].set_ylabel("预测 (μg/m³)")
    fig.suptitle("测试集预测值与实测值对比（虚线为理想预测 y=x）", y=1.02)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "pred_scatter.png"), dpi=160, bbox_inches="tight")
    plt.close(fig)

    # ---------------- 图 3：特征重要性（置换重要性，反映真实预测贡献）----------------
    perm = permutation_importance(rf, X_test, y_test, n_repeats=8,
                                  random_state=42, scoring="neg_mean_absolute_error")
    imp = pd.Series(perm.importances_mean, index=features).sort_values(ascending=False).head(15)
    fig, ax = plt.subplots(figsize=(7.2, 4.6))
    ax.barh(imp.index[::-1], imp.values[::-1], color="#4A7C59")
    ax.set_xlabel("置换重要性（MAE 平均上升量）")
    ax.set_title("影响未来 3 小时 PM2.5 预测的主要特征")
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "feature_importance.png"), dpi=160)
    plt.close(fig)

    # ---------------- 图 4：数据概览 ----------------
    fig, axes = plt.subplots(2, 1, figsize=(11, 5.2), sharex=True)
    axes[0].plot(df["time"], df["pm2_5"], color="#2C6E9B", lw=0.8)
    axes[0].axhline(35, color="#C0392B", ls="--", lw=1)
    axes[0].text(df["time"].iloc[5], 37, "国标一级限值 35", color="#C0392B", fontsize=8)
    axes[0].set_ylabel("PM2.5 (μg/m³)")
    axes[0].set_title("2026-09-03 ~ 2026-11-30 逐小时 PM2.5 序列")
    axes[1].plot(df["time"], df["wind_speed"], color="#4A7C59", lw=0.8)
    axes[1].set_ylabel("风速 (km/h)")
    axes[1].set_title("同期风速变化（扩散条件越差，浓度越容易累积）")
    for ax in axes:
        ax.grid(alpha=0.25)
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "data_overview.png"), dpi=160)
    plt.close(fig)

    print(f"\n图表已保存到 {FIG_DIR}")
    return metrics


if __name__ == "__main__":
    main()
