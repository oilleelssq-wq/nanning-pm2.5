# -*- coding: utf-8 -*-
"""
阶段二 · 第六步与第七步：确定最终数据集、保存并核验。

最终选择
  主用 C2 长记忆集：用于主预测模型；
  保留 C3 同期集（冷启动对照）、C4 峰值加权集（峰值灵敏度）、C5 日间集（日间服务场景）。
  每套按时间顺序 80% 训练 / 20% 测试，划分以时间戳为界，不随机打乱。

输出 data/final/：数据集 CSV、字段说明 data_dictionary.csv、划分记录 split_log.csv
运行：python src/stage2_finalize.py
"""

import os

import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAND = os.path.join(BASE_DIR, "data", "candidates")
FINAL = os.path.join(BASE_DIR, "data", "final")
TAB = os.path.join(BASE_DIR, "outputs", "tables")

# 字段说明：名称 -> (类型, 单位, 说明, 来源)
DICT = {
    "time": ("datetime", "—", "整点时间戳（Asia/Shanghai）", "整合键"),
    "pm2_5": ("float", "μg/m³", "当前小时 PM2.5 浓度", "S1 空气质量"),
    "pm10": ("float", "μg/m³", "当前小时 PM10 浓度", "S1 空气质量"),
    "co": ("float", "μg/m³", "当前小时一氧化碳浓度", "S1 空气质量"),
    "no2": ("float", "μg/m³", "当前小时二氧化氮浓度", "S1 空气质量"),
    "so2": ("float", "μg/m³", "当前小时二氧化硫浓度", "S1 空气质量"),
    "o3": ("float", "μg/m³", "当前小时臭氧浓度", "S1 空气质量"),
    "us_aqi": ("float", "无量纲", "接口提供的美国 EPA 口径 AQI（多污染物最大分指数）", "S1 空气质量"),
    "flag_clean_air": ("int", "0/1", "PM2.5 低于 3 μg/m³ 的极清洁时段标记", "清洗规则 R3"),
    "temperature": ("float", "℃", "2 米气温", "S2 历史气象"),
    "humidity": ("float", "%", "2 米相对湿度", "S2 历史气象"),
    "dew_point": ("float", "℃", "2 米露点温度", "S2 历史气象"),
    "precipitation": ("float", "mm", "小时降水量", "S2 历史气象"),
    "pressure": ("float", "hPa", "地面气压", "S2 历史气象"),
    "wind_speed": ("float", "km/h", "10 米风速", "S2 历史气象"),
    "wind_direction": ("float", "°", "10 米风向（0° 为正北，顺时针）", "S2 历史气象"),
    "cloud_cover": ("float", "%", "总云量", "S2 历史气象"),
    "wind_dir_sin": ("float", "—", "风向正弦分量（循环编码）", "特征构建"),
    "wind_dir_cos": ("float", "—", "风向余弦分量（循环编码）", "特征构建"),
    "wind_u": ("float", "km/h", "东西向风分量（负值为西风输送）", "特征构建"),
    "wind_v": ("float", "km/h", "南北向风分量（负值为北风输送）", "特征构建"),
    "temp_dew_gap": ("float", "℃", "气温与露点之差，越小越接近饱和", "特征构建"),
    "is_raining": ("int", "0/1", "当前小时是否降水", "特征构建"),
    "hour": ("int", "时", "小时（0—23）", "特征构建"),
    "dow": ("int", "—", "星期（0=周一）", "特征构建"),
    "month": ("int", "月", "月份", "特征构建"),
    "hour_sin": ("float", "—", "小时正弦编码", "特征构建"),
    "hour_cos": ("float", "—", "小时余弦编码", "特征构建"),
    "dow_sin": ("float", "—", "星期正弦编码", "特征构建"),
    "dow_cos": ("float", "—", "星期余弦编码", "特征构建"),
    "is_weekend": ("int", "0/1", "是否周末", "特征构建"),
    "pm25_lag1": ("float", "μg/m³", "1 小时前 PM2.5", "滞后特征"),
    "pm25_lag2": ("float", "μg/m³", "2 小时前 PM2.5", "滞后特征"),
    "pm25_lag3": ("float", "μg/m³", "3 小时前 PM2.5", "滞后特征"),
    "pm25_lag6": ("float", "μg/m³", "6 小时前 PM2.5", "滞后特征"),
    "pm25_lag12": ("float", "μg/m³", "12 小时前 PM2.5", "滞后特征"),
    "pm25_lag24": ("float", "μg/m³", "24 小时前 PM2.5", "滞后特征"),
    "pm25_lag48": ("float", "μg/m³", "48 小时前 PM2.5", "滞后特征"),
    "pm25_diff1": ("float", "μg/m³", "相对 1 小时前的变化量", "滞后特征"),
    "pm25_diff3": ("float", "μg/m³", "相对 3 小时前的变化量", "滞后特征"),
    "pm25_roll3": ("float", "μg/m³", "近 3 小时滑动均值", "滞后特征"),
    "pm25_roll6": ("float", "μg/m³", "近 6 小时滑动均值", "滞后特征"),
    "pm25_roll24": ("float", "μg/m³", "近 24 小时滑动均值", "滞后特征"),
    "pm25_roll24_std": ("float", "μg/m³", "近 24 小时滑动标准差（过程剧烈程度）", "滞后特征"),
    "pm25_max24": ("float", "μg/m³", "近 24 小时最大值", "滞后特征"),
    "y": ("float", "μg/m³", "标签：t+3 小时 PM2.5 浓度", "标签"),
    "y_grade": ("category", "—", "标签按 GB 3095—2012 分级", "标签"),
    "target_bin": ("int", "0/1", "标签是否达到 35 μg/m³（两阶段建模用）", "标签"),
    "sample_weight": ("float", "—", "样本权重（y≥35 取 3，其余取 1）", "C4 专用"),
    "split": ("category", "—", "train / test，按时间顺序切分", "划分记录"),
}


def split_by_time(df, ratio=0.8):
    n = int(len(df) * ratio)
    df = df.copy()
    df["split"] = "train"
    df.loc[n:, "split"] = "test"
    return df, n


def main():
    os.makedirs(FINAL, exist_ok=True)
    os.makedirs(TAB, exist_ok=True)

    plan = [
        ("C1", "dataset_main", "主预测模型：短滞后 + 同期污染物与气象 + 时间特征"),
        ("C3", "dataset_coldstart", "冷启动对照：无任何滞后，验证新站点可用性"),
        ("C4", "dataset_peakweighted", "峰值灵敏度：y≥35 样本加权 3 倍"),
        ("C5", "dataset_daytime", "日间服务：仅 06:00—22:00 样本"),
    ]

    log = []
    for cid, out_name, purpose in plan:
        df = pd.read_csv(os.path.join(CAND, f"{cid}.csv"), encoding="utf-8-sig", parse_dates=["time"])
        df, n_train = split_by_time(df)
        feats = [c for c in df.columns if c not in ("time", "y", "y_grade", "target_bin", "split", "sample_weight")]
        df.to_csv(os.path.join(FINAL, f"{out_name}.csv"), index=False, encoding="utf-8-sig")
        df[df["split"] == "train"].to_csv(os.path.join(FINAL, f"{out_name}_train.csv"), index=False, encoding="utf-8-sig")
        df[df["split"] == "test"].to_csv(os.path.join(FINAL, f"{out_name}_test.csv"), index=False, encoding="utf-8-sig")

        for seg in ("train", "test"):
            sub = df[df["split"] == seg]
            log.append({
                "数据集": out_name, "用途": purpose, "划分": seg,
                "起": f"{sub['time'].min():%Y-%m-%d %H:%M}",
                "止": f"{sub['time'].max():%Y-%m-%d %H:%M}",
                "样本数": len(sub), "特征数": len(feats),
                "y≥35样本数": int((sub["y"] >= 35).sum()),
                "y均值": round(float(sub["y"].mean()), 2),
            })

    split_log = pd.DataFrame(log)
    split_log.to_csv(os.path.join(FINAL, "split_log.csv"), index=False, encoding="utf-8-sig")

    # 字段说明：只对主数据集实际存在的字段生成
    main_df = pd.read_csv(os.path.join(FINAL, "dataset_main.csv"), encoding="utf-8-sig", nrows=5)
    rows = []
    for col in main_df.columns:
        t, unit, desc, src = DICT.get(col, ("float", "—", "未登记", "—"))
        rows.append({"字段": col, "类型": t, "单位": unit, "说明": desc, "来源": src})
    pd.DataFrame(rows).to_csv(os.path.join(FINAL, "data_dictionary.csv"), index=False, encoding="utf-8-sig")

    # 核验：文件可回读、无重复时间戳、训练集全部早于测试集
    check = []
    for cid, out_name, _ in plan:
        d = pd.read_csv(os.path.join(FINAL, f"{out_name}.csv"), encoding="utf-8-sig", parse_dates=["time"])
        tr, te = d[d["split"] == "train"], d[d["split"] == "test"]
        check.append({
            "数据集": out_name, "行数": len(d), "列数": d.shape[1],
            "重复时间戳": int(d["time"].duplicated().sum()),
            "空值数": int(d.isna().sum().sum()),
            "训练集结束": f"{tr['time'].max():%Y-%m-%d %H:%M}",
            "测试集开始": f"{te['time'].min():%Y-%m-%d %H:%M}",
            "时间不重叠": "是" if tr["time"].max() < te["time"].min() else "否",
        })
    check_df = pd.DataFrame(check)
    check_df.to_csv(os.path.join(TAB, "final_check.csv"), index=False, encoding="utf-8-sig")

    print("== 划分记录 ==")
    print(split_log.to_string(index=False))
    print("\n== 交付前核验 ==")
    print(check_df.to_string(index=False))
    print("\n== 字段说明（前 10 行）==")
    print(pd.DataFrame(rows).head(10).to_string(index=False))


if __name__ == "__main__":
    main()