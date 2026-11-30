# -*- coding: utf-8 -*-
"""
特征构建脚本：把三个数据源的原始表按小时对齐，生成建模用宽表。

输出：data/processed/dataset.csv
  每行 = 某个整点时刻的观测 + 历史滞后特征 + 气象特征 + 时间特征
  标签 y = 未来 3 小时后的 PM2.5 浓度（预测提前期为 3 小时）
"""

import os

import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(BASE_DIR, "data", "raw")
PROCESSED_DIR = os.path.join(BASE_DIR, "data", "processed")

HORIZON = 3  # 预测提前期（小时）


def load_merged():
    """S1 + S2 按时间戳内连接；S3 为逐次快照，单独返回用于核验。"""
    aq = pd.read_csv(os.path.join(RAW_DIR, "air_quality_raw.csv"), encoding="utf-8-sig")
    wx = pd.read_csv(os.path.join(RAW_DIR, "weather_raw.csv"), encoding="utf-8-sig")

    aq["time"] = pd.to_datetime(aq["time"])
    wx["time"] = pd.to_datetime(wx["time"])
    merged = aq.merge(wx, on="time", how="inner").sort_values("time").reset_index(drop=True)
    return merged


def build_features(df):
    """构造时间特征、气象派生特征和污染物滞后特征。"""
    d = df.copy()

    # ---- 时间特征（污染物浓度有明显日变化与周变化规律）----
    d["hour"] = d["time"].dt.hour
    d["dayofweek"] = d["time"].dt.day_of_week
    d["month"] = d["time"].dt.month
    d["hour_sin"] = np.sin(2 * np.pi * d["hour"] / 24)
    d["hour_cos"] = np.cos(2 * np.pi * d["hour"] / 24)
    d["dow_sin"] = np.sin(2 * np.pi * d["dayofweek"] / 7)
    d["dow_cos"] = np.cos(2 * np.pi * d["dayofweek"] / 7)
    d["is_weekend"] = (d["dayofweek"] >= 5).astype(int)

    # ---- 气象派生特征 ----
    # 风向为 0-360 度循环量，拆成正弦/余弦避免 359° 与 1° 被当成两端
    d["wind_dir_sin"] = np.sin(np.deg2rad(d["wind_direction"]))
    d["wind_dir_cos"] = np.cos(np.deg2rad(d["wind_direction"]))
    d["wind_u"] = -d["wind_speed"] * d["wind_dir_sin"]  # 东西向分量
    d["wind_v"] = -d["wind_speed"] * d["wind_dir_cos"]  # 南北向分量
    d["temp_dewpoint_gap"] = d["temperature"] - d["dew_point"]  # 干湿状况（近似相对湿度判据）
    d["is_raining"] = (d["precipitation"] > 0).astype(int)

    # ---- 污染物滞后特征：PM2.5 自身的时间惯性 ----
    for lag in [1, 2, 3, 6, 12, 24, 48]:
        d[f"pm25_lag{lag}"] = d["pm2_5"].shift(lag)
    d["pm25_diff1"] = d["pm2_5"] - d["pm25_lag1"]
    d["pm25_diff3"] = d["pm2_5"] - d["pm25_lag3"]
    d["pm25_roll3"] = d["pm2_5"].rolling(3).mean()
    d["pm25_roll6"] = d["pm2_5"].rolling(6).mean()
    d["pm25_roll24"] = d["pm2_5"].rolling(24).mean()
    d["pm25_roll24_std"] = d["pm2_5"].rolling(24).std()
    d["pm25_max24"] = d["pm2_5"].rolling(24).max()
    d["pm25_roll24_lead"] = d["pm2_5"].shift(HORIZON)  # 仅用于检查标签定义，建模前删除

    # ---- 标签：未来 3 小时 PM2.5 浓度 ----
    d["y"] = d["pm2_5"].shift(-HORIZON)

    # 删除因滞后/标签造成的边界空值
    d = d.dropna(subset=["y", "pm25_lag48", "pm25_roll24_std"]).reset_index(drop=True)
    d = d.drop(columns=["pm25_roll24_lead"])

    # 中国《环境空气质量标准》PM2.5 24h 平均浓度分级，用于结果解释
    d["y_grade"] = pd.cut(d["y"], bins=[-1, 35, 75, 115, 150, 1000],
                          labels=["优", "良", "轻度污染", "中度污染", "重度及以上"])
    return d


def main():
    os.makedirs(PROCESSED_DIR, exist_ok=True)
    merged = load_merged()
    feat = build_features(merged)
    out = os.path.join(PROCESSED_DIR, "dataset.csv")
    feat.to_csv(out, index=False, encoding="utf-8-sig")
    print(f"数据集规模: {feat.shape[0]} 行 / {feat.shape[1]} 列")
    print(f"时间范围: {feat['time'].min()} ~ {feat['time'].max()}")
    print("标签分布(未来3h PM2.5 等级):")
    print(feat["y_grade"].value_counts().to_string())
    print(f"已保存 -> {out}")


if __name__ == "__main__":
    main()
