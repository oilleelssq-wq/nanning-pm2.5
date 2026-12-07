# -*- coding: utf-8 -*-
"""
阶段二 · 第五步：构建并比较 6 套候选数据集。

任务统一为「用 t 时刻信息预测 t+3 小时 PM2.5 浓度」，差异来自样本范围、
输入信息与样本组织规则：
  C1 基础集     短滞后（1/2/3h）+ 同期污染物与气象 + 时间特征，全样本
  C2 长记忆集   C1 + 12/24/48h 滞后与 24h 滚动统计
  C3 同期集     不含任何滞后，只用 t 时刻观测（可冷启动）
  C4 峰值加权集 C2 特征 + 对 y≥35 样本加权 3 倍
  C5 日间集     C2 特征，仅保留 06:00—22:00 样本（日间服务场景）
  C6 干期集     C2 特征，剔除降水小时（聚焦静稳累积过程）

输出：data/candidates/C1..C6.csv、outputs/tables/candidate_summary.csv
运行：python src/stage2_candidates.py
"""

import os

import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROC = os.path.join(BASE_DIR, "data", "processed")
CAND = os.path.join(BASE_DIR, "data", "candidates")
TAB = os.path.join(BASE_DIR, "outputs", "tables")

HORIZON = 3

# 长记忆特征（仅在 C2 及之后的数据集中使用）
LONG_LAG_COLS = ["pm25_lag6", "pm25_lag12", "pm25_lag24", "pm25_lag48",
                 "pm25_roll6", "pm25_roll24", "pm25_roll24_std", "pm25_max24"]


def add_time_features(d):
    d["hour"] = d["time"].dt.hour
    d["dow"] = d["time"].dt.day_of_week
    d["month"] = d["time"].dt.month
    d["hour_sin"] = np.sin(2 * np.pi * d["hour"] / 24)
    d["hour_cos"] = np.cos(2 * np.pi * d["hour"] / 24)
    d["dow_sin"] = np.sin(2 * np.pi * d["dow"] / 7)
    d["dow_cos"] = np.cos(2 * np.pi * d["dow"] / 7)
    d["is_weekend"] = (d["dow"] >= 5).astype(int)
    return d


def add_weather_features(d):
    # 风向为循环量，拆成正余弦；再由风速合成 u/v 输送分量
    d["wind_dir_sin"] = np.sin(np.deg2rad(d["wind_direction"]))
    d["wind_dir_cos"] = np.cos(np.deg2rad(d["wind_direction"]))
    d["wind_u"] = -d["wind_speed"] * d["wind_dir_sin"]
    d["wind_v"] = -d["wind_speed"] * d["wind_dir_cos"]
    d["temp_dew_gap"] = d["temperature"] - d["dew_point"]
    d["is_raining"] = (d["precipitation"] > 0).astype(int)
    return d


def add_short_lags(d):
    for lag in (1, 2, 3):
        d[f"pm25_lag{lag}"] = d["pm2_5"].shift(lag)
    d["pm25_diff1"] = d["pm2_5"] - d["pm25_lag1"]
    d["pm25_diff3"] = d["pm2_5"] - d["pm25_lag3"]
    d["pm25_roll3"] = d["pm2_5"].rolling(3).mean()
    return d


def add_long_lags(d):
    for lag in (6, 12, 24, 48):
        d[f"pm25_lag{lag}"] = d["pm2_5"].shift(lag)
    d["pm25_roll6"] = d["pm2_5"].rolling(6).mean()
    d["pm25_roll24"] = d["pm2_5"].rolling(24).mean()
    d["pm25_roll24_std"] = d["pm2_5"].rolling(24).std()
    d["pm25_max24"] = d["pm2_5"].rolling(24).max()
    return d


def prefix_features(d):
    """公共特征列（不含标签与辅助列）。"""
    drop = ["time", "y", "y_grade", "grade", "target_bin", "sample_weight",
            "obs_pm25", "obs_temp", "split"]
    return [c for c in d.columns if c not in drop]


def build_base():
    df = pd.read_csv(os.path.join(PROC, "merged_hourly.csv"), encoding="utf-8-sig", parse_dates=["time"])
    df = df.sort_values("time").reset_index(drop=True)
    df = add_time_features(df)
    df = add_weather_features(df)
    df = add_short_lags(df)
    df = add_long_lags(df)
    df["y"] = df["pm2_5"].shift(-HORIZON)
    df["y_grade"] = pd.cut(df["y"], bins=[-1, 35, 75, 115, 150, 1000],
                           labels=["优", "良", "轻度污染", "中度污染", "重度及以上"])
    df["target_bin"] = (df["y"] >= 35).astype(int)
    return df


def stats_of(df, name, adjust, basis, feat_cols, weighted=False):
    n = len(df)
    y = df["y"]
    w = df["sample_weight"] if weighted else pd.Series(1.0, index=df.index)
    over_ratio = float((w[y >= 35].sum() / w.sum()) * 100)
    return {
        "方案": name, "调整内容": adjust, "设计依据": basis,
        "特征数": len(feat_cols), "样本数": n,
        "时间覆盖": f"{df['time'].min():%m-%d} — {df['time'].max():%m-%d}",
        "时间覆盖率": f"{n / 2376:.1%}",
        "目标均值": round(float(y.mean()), 2),
        "目标中位数": round(float(y.median()), 2),
        "目标P95": round(float(y.quantile(0.95)), 1),
        "y≥35样本数": int((y >= 35).sum()),
        "y≥35占比": f"{over_ratio:.1f}%",
        "训练/测试": f"{int(n * 0.8)} / {n - int(n * 0.8)}",
    }


def main():
    os.makedirs(CAND, exist_ok=True)
    os.makedirs(TAB, exist_ok=True)

    base = build_base()
    rows = []
    saved = {}

    # ---------------- C1 基础集 ----------------
    c1 = base.copy()
    # 只保留短滞后，长记忆列留给 C2
    feat1 = [c for c in prefix_features(c1) if c not in LONG_LAG_COLS]
    c1 = c1.dropna(subset=feat1 + ["y"]).reset_index(drop=True)
    rows.append(stats_of(c1, "C1 基础集", "短滞后 1/2/3h + 同期污染物与气象 + 时间特征；删除滞后与标签空值",
                         "以最少的特征覆盖惯性、扩散条件与日变化", feat1))
    saved["C1"] = (c1, feat1)

    # ---------------- C2 长记忆集 ----------------
    c2 = base.copy()
    feat2 = prefix_features(c2)
    c2 = c2.dropna(subset=feat2 + ["y"]).reset_index(drop=True)
    rows.append(stats_of(c2, "C2 长记忆集", "C1 + 6/12/24/48h 滞后、6/24h 滚动均值与 24h 波动",
                         "Q4 显示 24h、48h 自相关仍达 0.52、0.38，长记忆携带过程前史", feat2))
    saved["C2"] = (c2, feat2)

    # ---------------- C3 同期集（无滞后）----------------
    c3 = base.copy()
    lag_cols = [c for c in c3.columns if c.startswith("pm25_")]
    feat3 = [c for c in prefix_features(c3) if c not in lag_cols]
    c3 = c3.dropna(subset=["y"]).reset_index(drop=True)
    c3 = c3.dropna(subset=feat3).reset_index(drop=True)
    rows.append(stats_of(c3, "C3 同期集", "去掉全部滞后与滚动特征，仅用 t 时刻观测",
                         "验证无历史序列时（新站点冷启动）能达到什么水平", feat3))
    saved["C3"] = (c3, feat3)

    # ---------------- C4 峰值加权集 ----------------
    c4 = c1.copy()
    c4["sample_weight"] = np.where(c4["y"] >= 35, 3.0, 1.0)
    feat4 = feat1
    rows.append(stats_of(c4, "C4 峰值加权集", "C1 样本不变，y≥35 的样本权重 ×3",
                         "Q1 显示超标样本仅 10.8%，加权以提高峰值时段的等效占比", feat4, weighted=True))
    saved["C4"] = (c4, feat4)

    # ---------------- C5 日间集 ----------------
    c5 = c1[c1["hour"].between(6, 22)].reset_index(drop=True)
    feat5 = feat1
    rows.append(stats_of(c5, "C5 日间集", "C1 特征，仅保留 06:00—22:00 的样本",
                         "预警面向白天户外活动，夜间样本对日间服务是噪声", feat5))
    saved["C5"] = (c5, feat5)

    # ---------------- C6 干期集 ----------------
    c6 = c1[c1["precipitation"] == 0].reset_index(drop=True)
    feat6 = feat1
    rows.append(stats_of(c6, "C6 干期集", "C1 特征，剔除降水小时（461 小时）",
                         "Q3 显示降水时段浓度显著更低，湿清除主导的样本与静稳累积机理不同", feat6))
    saved["C6"] = (c6, feat6)

    summary = pd.DataFrame(rows)
    summary.to_csv(os.path.join(TAB, "candidate_summary.csv"), index=False, encoding="utf-8-sig")

    for k, (v, feats) in saved.items():
        keep = ["time"] + feats + ["y", "y_grade", "target_bin"]
        for extra in ("sample_weight",):
            if extra in v.columns:
                keep.append(extra)
        v[keep].to_csv(os.path.join(CAND, f"{k}.csv"), index=False, encoding="utf-8-sig")

    print(summary.to_string(index=False))
    print("\n各候选集已写入 data/candidates/")


if __name__ == "__main__":
    main()