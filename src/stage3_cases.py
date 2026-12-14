# -*- coding: utf-8 -*-
"""
阶段三 第 5 步：模型表现分析与代表性案例。

在验证集上按小时、按真实浓度段、按月份拆解误差，并挑选四个代表性案例逐条回溯：
- 峰值段低估最严重的一例
- 3 小时内快速上升的一例
- 降水时段的一例
- 清洁时段高估的一例
产出：outputs/tables3/error_by_hour.csv、error_by_segment.csv、error_by_month.csv、
      case_details.csv、figures3/error_analysis.png
运行：python src/stage3_cases.py
"""

import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesRegressor

from stage3_common import FIG, TAB, feature_cols, load, metrics, split_dev_val

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

PARAMS = dict(n_estimators=300, max_features=0.5, min_samples_leaf=1,
              random_state=42, n_jobs=-1)


def main():
    df = load("main")
    feats = feature_cols(df)
    dev, val = split_dev_val(df)
    model = ExtraTreesRegressor(**PARAMS).fit(dev[feats], dev["y"])
    val = val.copy()
    val["pred"] = model.predict(val[feats])
    val["err"] = val["pred"] - val["y"]
    val["abs_err"] = val["err"].abs()
    val["y_grade"] = pd.cut(val["y"], [-1, 35, 75, 115, 150, 500],
                            labels=["<35", "35—75", "75—115", "115—150", ">150"])

    by_hour = (val.groupby("hour")
               .agg(样本=("y", "size"), 真值均值=("y", "mean"), 预测均值=("pred", "mean"),
                    偏差=("err", "mean"), MAE=("abs_err", "mean"))
               .round(2).reset_index())
    by_hour.to_csv(os.path.join(TAB, "error_by_hour.csv"), index=False, encoding="utf-8-sig")

    by_seg = (val.groupby("y_grade", observed=True)
              .agg(样本=("y", "size"), 真值均值=("y", "mean"), 预测均值=("pred", "mean"),
                   偏差=("err", "mean"), MAE=("abs_err", "mean"))
              .round(2).reset_index())
    by_seg.to_csv(os.path.join(TAB, "error_by_segment.csv"), index=False, encoding="utf-8-sig")

    by_month = (val.groupby("month")
                .agg(样本=("y", "size"), 真值均值=("y", "mean"), 预测均值=("pred", "mean"),
                     偏差=("err", "mean"), MAE=("abs_err", "mean"))
                .round(2).reset_index())
    by_month.to_csv(os.path.join(TAB, "error_by_month.csv"), index=False, encoding="utf-8-sig")

    print("== 按真实浓度段 ==")
    print(by_seg.to_string(index=False))
    print("\n== 按小时（前 6 个误差最大）==")
    print(by_hour.sort_values("MAE", ascending=False).head(6).to_string(index=False))
    print("\n== 按月 ==")
    print(by_month.to_string(index=False))

    # ---------- 四个代表性案例 ----------
    peak = val[val["y"] >= 35].sort_values("abs_err", ascending=False).head(1)
    rise = val[(val["y"] >= 35) & (val["pm25_diff3"] >= val["pm25_diff3"].quantile(0.9))]
    rise = (rise if len(rise) else val.sort_values("pm25_diff3", ascending=False).head(1))
    rise = rise.sort_values("abs_err", ascending=False).head(1)
    rain = val[(val["is_raining"] == 1) & (val["y"] >= 35)]
    rain = (rain if len(rain) else val[val["is_raining"] == 1])
    rain = rain.sort_values("abs_err", ascending=False).head(1)
    clean = val[val["y"] < 8].sort_values("err", ascending=False).head(1)

    cases = []
    for tag, row in (("峰值低估", peak), ("快速上升", rise),
                     ("降水时段", rain), ("清洁时段高估", clean)):
        if len(row) == 0:
            continue
        r = row.iloc[0]
        cases.append({
            "案例": tag, "时间": r["time"].strftime("%Y-%m-%d %H:%M"),
            "实测t+3": round(r["y"], 1), "预测": round(r["pred"], 1),
            "误差": round(r["err"], 1),
            "当前PM2.5": round(r["pm2_5"], 1), "3h变化": round(r["pm25_diff3"], 1),
            "1h变化": round(r["pm25_diff1"], 1),
            "风速": round(r["wind_speed"], 1), "湿度": round(r["humidity"], 0),
            "降水": round(r["precipitation"], 2), "小时": int(r["hour"]),
            "附近真值": " / ".join(f"{v:.1f}" for v in
                                val[(val["time"] >= r["time"] - pd.Timedelta(hours=3)) &
                                    (val["time"] <= r["time"] + pd.Timedelta(hours=6))]["y"]),
        })
    cd = pd.DataFrame(cases)
    cd.to_csv(os.path.join(TAB, "case_details.csv"), index=False, encoding="utf-8-sig")
    print("\n== 代表性案例 ==")
    print(cd.to_string(index=False))

    # ---------- 图 ----------
    fig, axes = plt.subplots(1, 3, figsize=(14.6, 4.2))
    ax = axes[0]
    ax.bar(by_hour["hour"], by_hour["MAE"], color="#2C6E9B")
    ax.plot(by_hour["hour"], by_hour["偏差"], "o-", color="#C0392B", ms=3, label="平均偏差")
    ax.axhline(0, color="k", lw=0.8)
    ax.set_xlabel("小时")
    ax.set_ylabel("μg/m³")
    ax.set_title("按小时的 MAE 与平均偏差")
    ax.legend(frameon=False, fontsize=8)
    ax.grid(alpha=0.25)

    ax = axes[1]
    ax.scatter(val["y"], val["pred"], s=12, alpha=0.6, color="#2C6E9B", edgecolor="none")
    lim = [0, max(val["y"].max(), val["pred"].max()) + 3]
    ax.plot(lim, lim, "k--", lw=1, label="y = x")
    ax.set_xlim(lim); ax.set_ylim(lim)
    ax.set_xlabel("实测 t+3 (μg/m³)")
    ax.set_ylabel("预测 (μg/m³)")
    ax.set_title("验证集预测—实测")
    ax.legend(frameon=False, fontsize=8)
    ax.grid(alpha=0.25)

    ax = axes[2]
    ax.bar(by_seg["y_grade"].astype(str), by_seg["MAE"], color="#7F8C8D")
    for i, (m, n) in enumerate(zip(by_seg["MAE"], by_seg["样本"])):
        ax.text(i, m + 0.15, f"{m:.1f}\n(n={n})", ha="center", fontsize=7)
    ax.set_xlabel("真实浓度段 (μg/m³)")
    ax.set_ylabel("MAE (μg/m³)")
    ax.set_title("按浓度段的误差")
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "error_analysis.png"), dpi=160)
    plt.close(fig)
    print("\n已输出误差拆解表与图")


if __name__ == "__main__":
    main()