# -*- coding: utf-8 -*-
"""
阶段二 · 第四步：探索性数据分析（EDA）。

围绕「未来 3 小时 PM2.5 预测」任务提出 6 个问题，逐题给出图表与统计结论：
  Q1 浓度与等级如何分布？样本是否均衡？
  Q2 浓度是否存在日变化与周变化？
  Q3 气象条件与浓度是什么关系？
  Q4 序列的时间结构有多强（自相关与过程长度）？
  Q5 协同污染物与浓度是什么关系？AHI 口径是否一致？
  Q6 三个数据源的覆盖与一致性如何？

输出：outputs/figures_eda/*.png、outputs/tables/eda_stats.json
运行：python src/stage2_eda.py
"""

import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROC = os.path.join(BASE_DIR, "data", "processed")
FIG = os.path.join(BASE_DIR, "outputs", "figures_eda")
TAB = os.path.join(BASE_DIR, "outputs", "tables")

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
C_MAIN, C_ACC, C_GREY = "#2C6E9B", "#C0392B", "#999999"


def acf(x, nlags=48):
    x = np.asarray(x, dtype=float)
    x = x - x.mean()
    denom = np.sum(x * x)
    return np.array([1.0] + [np.sum(x[k:] * x[:-k]) / denom for k in range(1, nlags + 1)])


def main():
    os.makedirs(FIG, exist_ok=True)
    os.makedirs(TAB, exist_ok=True)

    df = pd.read_csv(os.path.join(PROC, "merged_hourly.csv"), encoding="utf-8-sig", parse_dates=["time"])
    df = df.sort_values("time").reset_index(drop=True)
    df["hour"] = df["time"].dt.hour
    df["dow"] = df["time"].dt.day_of_week
    df["month"] = df["time"].dt.month
    df["y3"] = df["pm2_5"].shift(-3)

    S = {}

    # ---------------- Q1 分布与等级 ----------------
    grade_bins = [-1, 35, 75, 115, 150, 1000]
    grade_names = ["优", "良", "轻度污染", "中度污染", "重度及以上"]
    df["grade"] = pd.cut(df["pm2_5"], bins=grade_bins, labels=grade_names)
    gcount = df["grade"].value_counts().reindex(grade_names).fillna(0).astype(int)

    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
    axes[0].hist(df["pm2_5"], bins=40, color=C_MAIN, alpha=0.85, edgecolor="white")
    axes[0].axvline(35, color=C_ACC, ls="--", lw=1.2)
    axes[0].text(37, axes[0].get_ylim()[1] * 0.85, "一级限值 35", color=C_ACC, fontsize=9)
    axes[0].set_xlabel("PM2.5 浓度 (μg/m³)")
    axes[0].set_ylabel("小时数")
    axes[0].set_title("(a) 逐小时浓度分布")
    axes[1].bar(range(len(gcount)), gcount.values, color=[C_MAIN, "#7FB3D5", "#F5B041", "#E67E22", C_ACC])
    axes[1].set_xticks(range(len(gcount)))
    axes[1].set_xticklabels(gcount.index, fontsize=9)
    axes[1].set_ylabel("小时数")
    axes[1].set_title("(b) 按 GB 3095—2012 分级的样本构成")
    for i, v in enumerate(gcount.values):
        axes[1].text(i, v, f"{v}\n{v / len(df):.1%}", ha="center", va="bottom", fontsize=8)
    for ax in axes:
        ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "q1_distribution.png"), dpi=160)
    plt.close(fig)

    S["Q1"] = {
        "n": int(len(df)), "mean": round(float(df["pm2_5"].mean()), 2),
        "median": round(float(df["pm2_5"].median()), 2),
        "std": round(float(df["pm2_5"].std()), 2),
        "p95": round(float(df["pm2_5"].quantile(0.95)), 2),
        "max": round(float(df["pm2_5"].max()), 2),
        "min": round(float(df["pm2_5"].min()), 2),
        "skew": round(float(df["pm2_5"].skew()), 2),
        "grade": {k: int(v) for k, v in gcount.items()},
        "grade_pct": {k: round(v / len(df) * 100, 1) for k, v in gcount.items()},
        "over35": int((df["pm2_5"] >= 35).sum()),
        "over35_pct": round(float((df["pm2_5"] >= 35).mean() * 100), 1),
    }

    # ---------------- Q2 日变化与周变化 ----------------
    hstat = df.groupby("hour")["pm2_5"].agg(["mean", lambda s: s.quantile(0.25),
                                             lambda s: s.quantile(0.75)])
    hstat.columns = ["mean", "q25", "q75"]
    dow_mean = df.groupby("dow")["pm2_5"].mean()
    dow_data = [df.loc[df["dow"] == d, "pm2_5"].values for d in range(7)]

    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
    axes[0].plot(hstat.index, hstat["mean"], color=C_MAIN, marker="o", ms=3, label="小时均值")
    axes[0].fill_between(hstat.index, hstat["q25"], hstat["q75"], color=C_MAIN, alpha=0.18,
                         label="25—75 分位")
    axes[0].set_xticks(range(0, 24, 3))
    axes[0].set_xlabel("小时")
    axes[0].set_ylabel("PM2.5 (μg/m³)")
    axes[0].set_title("(a) 日变化")
    axes[0].legend(frameon=False, fontsize=8)
    bp = axes[1].boxplot(dow_data, patch_artist=True, widths=0.6,
                         tick_labels=["一", "二", "三", "四", "五", "六", "日"])
    for b in bp["boxes"]:
        b.set(facecolor="#BFD8EA", edgecolor=C_MAIN)
    axes[1].set_ylabel("PM2.5 (μg/m³)")
    axes[1].set_title("(b) 一周各天分布")
    for ax in axes:
        ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "q2_diurnal.png"), dpi=160)
    plt.close(fig)

    peak_h = int(hstat["mean"].idxmax())
    low_h = int(hstat["mean"].idxmin())
    S["Q2"] = {
        "peak_hour": peak_h, "peak_mean": round(float(hstat["mean"].max()), 2),
        "low_hour": low_h, "low_mean": round(float(hstat["mean"].min()), 2),
        "ratio": round(float(hstat["mean"].max() / hstat["mean"].min()), 2),
        "night_mean": round(float(df.loc[df["hour"].isin([22, 23, 0, 1, 2, 3, 4, 5]), "pm2_5"].mean()), 2),
        "noon_mean": round(float(df.loc[df["hour"].isin([12, 13, 14, 15, 16]), "pm2_5"].mean()), 2),
        "dow_mean": {int(k): round(float(v), 2) for k, v in dow_mean.items()},
        "dow_range": round(float(dow_mean.max() - dow_mean.min()), 2),
    }

    # ---------------- Q3 气象条件 ----------------
    def bin_mean(series, target, bins):
        g = pd.cut(series, bins=bins, include_lowest=True)
        out = df.groupby(g, observed=True)[target].agg(["mean", "count"])
        out["label"] = [f"{int(round(i.left))}—{int(round(i.right))}" for i in out.index]
        return out

    ws_bin = bin_mean(df["wind_speed"], "pm2_5", [0, 2, 4, 6, 8, 10, 14, 25])
    rh_bin = bin_mean(df["humidity"], "pm2_5", [0, 50, 60, 70, 80, 90, 100])

    fig = plt.figure(figsize=(11, 4.0))
    ax1 = fig.add_subplot(131)
    ax1.bar(range(len(ws_bin)), ws_bin["mean"], color=C_MAIN)
    ax1.set_xticks(range(len(ws_bin)))
    ax1.set_xticklabels(ws_bin["label"], rotation=45, fontsize=8)
    ax1.set_xlabel("风速区间 (km/h)")
    ax1.set_ylabel("PM2.5 均值 (μg/m³)")
    ax1.set_title("(a) 风速与浓度")

    ax2 = fig.add_subplot(132)
    ax2.bar(range(len(rh_bin)), rh_bin["mean"], color="#4A7C59")
    ax2.set_xticks(range(len(rh_bin)))
    ax2.set_xticklabels(rh_bin["label"], rotation=45, fontsize=8)
    ax2.set_xlabel("相对湿度区间 (%)")
    ax2.set_title("(b) 湿度与浓度")

    ax3 = fig.add_subplot(133, projection="polar")
    dirs = np.arange(0, 360, 30)
    dval = [df.loc[(df["wind_direction"] >= d) & (df["wind_direction"] < d + 30), "pm2_5"].mean() for d in dirs]
    ax3.bar(np.deg2rad(dirs), dval, width=np.deg2rad(28), color=C_MAIN, alpha=0.8)
    ax3.set_theta_zero_location("N")
    ax3.set_theta_direction(-1)
    ax3.set_title("(c) 风向与浓度均值", fontsize=10, pad=18)
    for ax in (ax1, ax2):
        ax.grid(axis="y", alpha=0.25)
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    fig.savefig(os.path.join(FIG, "q3_weather.png"), dpi=160)
    plt.close(fig)

    S["Q3"] = {
        "corr_wind": round(float(df["pm2_5"].corr(df["wind_speed"])), 3),
        "corr_humidity": round(float(df["pm2_5"].corr(df["humidity"])), 3),
        "corr_temp": round(float(df["pm2_5"].corr(df["temperature"])), 3),
        "corr_pressure": round(float(df["pm2_5"].corr(df["pressure"])), 3),
        "corr_precip": round(float(df["pm2_5"].corr(df["precipitation"])), 3),
        "ws_low_mean": round(float(ws_bin["mean"].iloc[0]), 2),
        "ws_high_mean": round(float(ws_bin["mean"].iloc[-1]), 2),
        "rh_low_mean": round(float(rh_bin["mean"].iloc[0]), 2),
        "rh_high_mean": round(float(rh_bin["mean"].iloc[-1]), 2),
        "calm_hours": int((df["wind_speed"] < 2).sum()),
        "rain_hours": int((df["precipitation"] > 0).sum()),
        "rain_mean": round(float(df.loc[df["precipitation"] > 0, "pm2_5"].mean()), 2),
        "norain_mean": round(float(df.loc[df["precipitation"] == 0, "pm2_5"].mean()), 2),
    }

    # ---------------- Q4 时间结构与持续性 ----------------
    ac = acf(df["pm2_5"].interpolate(), nlags=48)
    mstat = df.groupby("month")["pm2_5"].mean()

    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
    axes[0].bar(range(1, 49), ac[1:], color=C_MAIN, width=0.8)
    axes[0].axhline(0, color="black", lw=0.8)
    for lag in (1, 3, 24):
        axes[0].annotate(f"{ac[lag]:.3f}", (lag, ac[lag]), textcoords="offset points",
                         xytext=(0, 6), ha="center", fontsize=8, color=C_ACC)
    axes[0].set_xlabel("滞后 (小时)")
    axes[0].set_ylabel("自相关系数")
    axes[0].set_title("(a) 自相关函数（前 48 阶）")
    axes[1].bar([f"{m} 月" for m in mstat.index], mstat.values, color="#7FB3D5")
    for i, v in enumerate(mstat.values):
        axes[1].text(i, v, f"{v:.1f}", ha="center", va="bottom", fontsize=9)
    axes[1].set_ylabel("PM2.5 月均值 (μg/m³)")
    axes[1].set_title("(b) 月均浓度（覆盖不到完整月份）")
    for ax in axes:
        ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "q4_temporal.png"), dpi=160)
    plt.close(fig)

    # 连续高浓度过程：连续 >=35 的片段
    over = (df["pm2_5"] >= 35).astype(int)
    groups = (over.diff() != 0).cumsum()
    runs = over.groupby(groups).agg(["sum", "size"])
    episodes = runs[runs["sum"] > 0]["sum"]

    S["Q4"] = {
        "acf1": round(float(ac[1]), 4), "acf3": round(float(ac[3]), 4),
        "acf24": round(float(ac[24]), 4), "acf48": round(float(ac[48]), 4),
        "month_mean": {int(k): round(float(v), 2) for k, v in mstat.items()},
        "episodes": int(len(episodes)),
        "episode_mean_len": round(float(episodes.mean()), 2) if len(episodes) else 0,
        "episode_max_len": int(episodes.max()) if len(episodes) else 0,
        "episode_hours": int(episodes.sum()),
    }

    # ---------------- Q5 协同污染物与 AQI 口径 ----------------
    day_o3 = df.groupby("hour")["o3"].mean()
    day_no2 = df.groupby("hour")["no2"].mean()
    aqi_calc = df["us_aqi"] - df["pm2_5"].apply(
        lambda c: round(0 + 50 / 12.0 * c) if c <= 12 else
        (round(51 + 49 / 23.3 * (c - 12.1)) if c <= 35.4 else
         round(101 + 49 / 19.9 * (c - 35.5)) if c <= 55.4 else np.nan))

    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
    axes[0].scatter(df["pm10"], df["pm2_5"], s=6, alpha=0.4, color=C_MAIN)
    lim = [0, max(df["pm10"].max(), 60)]
    axes[0].plot(lim, lim, color=C_ACC, ls="--", lw=1)
    axes[0].set_xlabel("PM10 (μg/m³)")
    axes[0].set_ylabel("PM2.5 (μg/m³)")
    axes[0].set_title("(a) PM2.5 与 PM10")
    axes[1].plot(day_o3.index, day_o3.values, color="#B9770E", marker="o", ms=3, label="O3")
    ax2 = axes[1].twinx()
    ax2.plot(day_no2.index, day_no2.values, color=C_ACC, marker="s", ms=3, label="NO2")
    ax2.set_ylabel("NO2 (μg/m³)")
    axes[1].set_xlabel("小时")
    axes[1].set_ylabel("O3 (μg/m³)")
    axes[1].set_title("(b) O3 与 NO2 的日变化")
    axes[1].set_xticks(range(0, 24, 3))
    lines1, labels1 = axes[1].get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    axes[1].legend(lines1 + lines2, labels1 + labels2, frameon=False, fontsize=8, loc="upper left")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "q5_pollutants.png"), dpi=160)
    plt.close(fig)

    S["Q5"] = {
        "corr_pm10": round(float(df["pm2_5"].corr(df["pm10"])), 3),
        "corr_no2": round(float(df["pm2_5"].corr(df["no2"])), 3),
        "corr_co": round(float(df["pm2_5"].corr(df["co"])), 3),
        "corr_o3": round(float(df["pm2_5"].corr(df["o3"])), 3),
        "ratio_pm25_pm10": round(float((df["pm2_5"] / df["pm10"]).median()), 3),
        "o3_peak_hour": int(day_o3.idxmax()), "o3_peak": round(float(day_o3.max()), 1),
        "no2_peak_hour": int(day_no2.idxmax()), "no2_peak": round(float(day_no2.max()), 1),
        "aqi_gap_median": round(float(aqi_calc.median()), 1),
        "aqi_gap_gt10": int((aqi_calc > 10).sum()),
    }

    # ---------------- Q6 三源覆盖与一致性 ----------------
    expect = pd.date_range(df["time"].min(), df["time"].max(), freq="h")
    missing_hours = len(expect) - len(df)
    obs = df.dropna(subset=["obs_pm25"])

    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
    axes[0].plot(df["time"], df["pm2_5"], color=C_MAIN, lw=0.7, label="S1 浓度")
    axes[0].scatter(obs["time"], obs["obs_pm25"], color=C_ACC, s=45, zorder=5, label="S3 站点观测")
    axes[0].scatter(obs["time"], obs["obs_temp"] * 0, color="none")
    axes[0].set_ylabel("PM2.5 (μg/m³)")
    axes[0].set_title("(a) 覆盖范围与 S3 观测位置")
    axes[0].legend(frameon=False, fontsize=8)

    labels = ["S1 (CAMS)", "S3 (站点换算)"]
    vals = [float(obs["pm2_5"].iloc[0]), float(obs["obs_pm25"].iloc[0])]
    axes[1].bar(labels, vals, color=[C_MAIN, C_ACC], width=0.5)
    for i, v in enumerate(vals):
        axes[1].text(i, v, f"{v:.1f}", ha="center", va="bottom", fontsize=9)
    axes[1].set_ylabel("PM2.5 (μg/m³)")
    axes[1].set_title(f"(b) 同一时刻两源对比（{obs['time'].iloc[0]:%m-%d %H:%M}）")
    for ax in axes:
        ax.grid(axis="y", alpha=0.25)
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "q6_coverage.png"), dpi=160)
    plt.close(fig)

    S["Q6"] = {
        "hour_start": str(df["time"].min()), "hour_end": str(df["time"].max()),
        "n_hours": int(len(df)), "missing_hours": int(missing_hours),
        "obs_time": str(obs["time"].iloc[0]),
        "cams_pm25": round(float(obs["pm2_5"].iloc[0]), 1),
        "obs_pm25": round(float(obs["obs_pm25"].iloc[0]), 1),
        "gap_pct": round(float((obs["obs_pm25"].iloc[0] - obs["pm2_5"].iloc[0])
                               / obs["obs_pm25"].iloc[0] * 100), 1),
        "cams_temp": round(float(obs["temperature"].iloc[0]), 1),
        "obs_temp": round(float(obs["obs_temp"].iloc[0]), 1),
    }

    with open(os.path.join(TAB, "eda_stats.json"), "w", encoding="utf-8") as f:
        json.dump(S, f, ensure_ascii=False, indent=2)
    print(json.dumps(S, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
