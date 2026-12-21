# -*- coding: utf-8 -*-
"生成开题报告所需的描述性统计与样本摘录"

import json
import os

import pandas as pd

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
df = pd.read_csv(os.path.join(BASE, "data/processed/dataset.csv"), encoding="utf-8-sig",
                 parse_dates=["time"])

stats = {
    "rows": int(len(df)),
    "cols": int(df.shape[1]),
    "start": str(df["time"].min()),
    "end": str(df["time"].max()),
    "pm25_mean": round(float(df["pm2_5"].mean()), 2),
    "pm25_median": round(float(df["pm2_5"].median()), 2),
    "pm25_max": round(float(df["pm2_5"].max()), 2),
    "pm25_p95": round(float(df["pm2_5"].quantile(0.95)), 2),
    "pm25_min": round(float(df["pm2_5"].min()), 2),
    "grade_counts": df["y_grade"].value_counts().to_dict(),
    "grade_ratio": (df["y_grade"].value_counts(normalize=True).round(4) * 100).to_dict(),
    "corr_windspeed": round(float(df["pm2_5"].corr(df["wind_speed"])), 3),
    "corr_humidity": round(float(df["pm2_5"].corr(df["humidity"])), 3),
    "corr_pm10": round(float(df["pm2_5"].corr(df["pm10"])), 3),
    "corr_lag1": round(float(df["pm2_5"].corr(df["pm25_lag1"])), 3),
    "hour_mean": df.groupby("hour")["pm2_5"].mean().round(1).to_dict(),
    "missing_raw": {},
}

# 原始数据缺失情况
for f in ["air_quality_raw.csv", "weather_raw.csv"]:
    r = pd.read_csv(os.path.join(BASE, "data/raw", f), encoding="utf-8-sig")
    stats["missing_raw"][f] = {"rows": int(len(r)), "nulls": int(r.isna().sum().sum())}

# 摘一条较高浓度的样本做逐字段说明
df["date"] = df["time"].dt.strftime("%Y-%m-%d %H:%M")
sample = df.loc[df["y"].idxmax()]
fields = ["time", "pm2_5", "pm10", "co", "no2", "so2", "o3", "us_aqi",
          "temperature", "humidity", "wind_speed", "wind_direction",
          "precipitation", "pressure", "cloud_cover",
          "pm25_lag1", "pm25_roll3", "pm25_roll24", "hour", "dayofweek", "y", "y_grade"]
stats["sample"] = {k: (str(sample[k]) if k == "time" else
                        round(float(sample[k]), 2) if isinstance(sample[k], (int, float)) else str(sample[k]))
                    for k in fields}
stats["feature_count"] = int(len([c for c in df.columns if c not in ["time", "y", "y_grade", "date"]]))

with open(os.path.join(BASE, "outputs", "report_stats.json"), "w", encoding="utf-8") as f:
    json.dump(stats, f, ensure_ascii=False, indent=2)

print(json.dumps(stats, ensure_ascii=False, indent=2))
