# -*- coding: utf-8 -*-
"""
阶段二 · 第三步：多源整合与匹配结果核查。

任务
  1) S1（空气质量）与 S2（气象）按整点时间戳内连接，统计匹配 / 未匹配记录；
  2) S3（站点实况）与整点序列按"精确时间戳"与"最近整点"两种规则匹配，比较结果；
  3) 检查合并后是否重复生成样本；
  4) 取一条整合后的样本，回溯它在三个源中的原始记录。

输出：data/processed/merged_hourly.csv、outputs/tables/integration_*.csv
运行：python src/stage2_integrate.py
"""

import os

import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLEAN = os.path.join(BASE_DIR, "data", "clean")
PROC = os.path.join(BASE_DIR, "data", "processed")
TAB = os.path.join(BASE_DIR, "outputs", "tables")


def main():
    os.makedirs(PROC, exist_ok=True)
    os.makedirs(TAB, exist_ok=True)

    aq = pd.read_csv(os.path.join(CLEAN, "air_quality_clean.csv"), encoding="utf-8-sig", parse_dates=["time"])
    wx = pd.read_csv(os.path.join(CLEAN, "weather_clean.csv"), encoding="utf-8-sig", parse_dates=["time"])
    cn = pd.read_csv(os.path.join(CLEAN, "weather_cn_clean.csv"), encoding="utf-8-sig",
                     parse_dates=["obs_timestamp"])

    stats = []

    # ---------------- 1. S1 × S2：按整点时间戳内连接 ----------------
    merged = aq.merge(wx, on="time", how="outer", indicator=True, suffixes=("", "_wx"))
    only_aq = merged[merged["_merge"] == "left_only"]
    only_wx = merged[merged["_merge"] == "right_only"]
    both = merged[merged["_merge"] == "both"]

    stats.append({"匹配对象": "S1 × S2", "匹配键": "time（整点时间戳）", "匹配方式": "内连接",
                  "左表记录": len(aq), "右表记录": len(wx), "匹配成功": len(both),
                  "仅左表": len(only_aq), "仅右表": len(only_wx)})

    # 未匹配记录举例（若有）
    unmatched_examples = []
    for tag, df in [("仅 S1 有", only_aq), ("仅 S2 有", only_wx)]:
        for _, r in df.head(3).iterrows():
            unmatched_examples.append({"来源": tag, "时间": str(r["time"]),
                                       "说明": "另一数据源在该整点无记录"})

    # ---------------- 2. S3 与整点序列的匹配 ----------------
    hourly = both.drop(columns=["_merge"]).sort_values("time").reset_index(drop=True)

    exact = hourly[hourly["time"].isin(cn["obs_timestamp"])]
    stats.append({"匹配对象": "S3 × 整点序列", "匹配键": "obs_timestamp 精确相等", "匹配方式": "精确匹配",
                  "左表记录": len(cn), "右表记录": len(hourly), "匹配成功": len(exact),
                  "仅左表": len(cn) - len(exact), "仅右表": len(hourly) - len(exact)})

    # 最近整点规则：把观测时刻向下取整到小时再匹配
    cn["hour_key"] = cn["obs_timestamp"].dt.floor("h")
    nearest = hourly[hourly["time"].isin(cn["hour_key"])]
    stats.append({"匹配对象": "S3 × 整点序列", "匹配键": "obs_timestamp 向下取整到小时", "匹配方式": "最近整点匹配",
                  "左表记录": len(cn), "右表记录": len(hourly), "匹配成功": len(nearest),
                  "仅左表": len(cn) - len(nearest), "仅右表": len(hourly) - len(nearest)})

    if len(exact) == 0:
        unmatched_examples.append({
            "来源": "仅 S3 有", "时间": str(cn["obs_timestamp"].iloc[0]),
            "说明": f"观测时刻 {cn['obs_timestamp'].iloc[0].strftime('%H:%M')} 不在整点上，"
                    f"精确匹配失败；改用最近整点规则后匹配到 {cn['hour_key'].iloc[0]}"})

    pd.DataFrame(unmatched_examples).to_csv(os.path.join(TAB, "integration_unmatched.csv"),
                                            index=False, encoding="utf-8-sig")

    # ---------------- 3. 重复生成检查 ----------------
    dup_after = int(hourly["time"].duplicated().sum())
    dup_check = pd.DataFrame([{
        "检查项": "合并后时间戳唯一", "预期": "唯一", "实际重复数": dup_after,
        "结论": "未重复生成样本" if dup_after == 0 else "存在重复，需去重",
    }, {
        "检查项": "合并后行数与匹配成功数一致", "预期": f"{len(both)} 行",
        "实际重复数": len(hourly) - len(both),
        "结论": "一致" if len(hourly) == len(both) else "不一致",
    }])
    dup_check.to_csv(os.path.join(TAB, "integration_dupcheck.csv"), index=False, encoding="utf-8-sig")

    # ---------------- 4. 单条样本溯源 ----------------
    key_time = cn["hour_key"].iloc[0]
    aq_row = aq[aq["time"] == key_time].iloc[0]
    wx_row = wx[wx["time"] == key_time].iloc[0]
    cn_row = cn[cn["hour_key"] == key_time].iloc[0]

    trace = []
    for col in ["pm2_5", "pm10", "co", "no2", "so2", "o3", "us_aqi", "flag_clean_air"]:
        trace.append({"字段": col, "来源": "S1 空气质量", "原始值": aq_row[col],
                      "整合后取值": aq_row[col], "说明": "直接沿用"})
    for col in ["temperature", "humidity", "dew_point", "precipitation",
                "pressure", "wind_speed", "wind_direction", "cloud_cover"]:
        trace.append({"字段": col, "来源": "S2 历史气象", "原始值": wx_row[col],
                      "整合后取值": wx_row[col], "说明": "直接沿用"})
    trace.append({"字段": "pm25_est（站点观测）", "来源": "S3 站点实况",
                  "原始值": round(float(cn_row["pm25_est"]), 1),
                  "整合后取值": "作为核验列 obs_pm25",
                  "说明": f"由分指数 {cn_row['aqi_pm25']:.0f} 按 HJ 633—2012 换算"})
    trace.append({"字段": "temp（站点观测）", "来源": "S3 站点实况",
                  "原始值": cn_row["temp"], "整合后取值": "作为核验列 obs_temp",
                  "说明": f"与 S2 同时刻 {wx_row['temperature']} ℃ 对比，偏差 "
                          f"{cn_row['temp'] - wx_row['temperature']:.1f} ℃"})
    trace_df = pd.DataFrame(trace)
    trace_df.to_csv(os.path.join(TAB, "integration_trace.csv"), index=False, encoding="utf-8-sig")

    # 写入整合后的整点表（附 S3 核验列）
    merged_out = hourly.copy()
    merged_out["obs_pm25"] = merged_out["time"].map(dict(zip(cn["hour_key"], cn["pm25_est"])))
    merged_out["obs_temp"] = merged_out["time"].map(dict(zip(cn["hour_key"], cn["temp"])))
    merged_out.to_csv(os.path.join(PROC, "merged_hourly.csv"), index=False, encoding="utf-8-sig")

    pd.DataFrame(stats).to_csv(os.path.join(TAB, "integration_stats.csv"), index=False, encoding="utf-8-sig")

    print("== 匹配统计 ==")
    print(pd.DataFrame(stats).to_string(index=False))
    print("\n== 重复检查 ==")
    print(dup_check.to_string(index=False))
    print("\n== 未匹配示例 ==")
    print(pd.DataFrame(unmatched_examples).to_string(index=False))
    print("\n== 样本溯源（时间 " + str(key_time) + "）==")
    print(trace_df.to_string(index=False))
    print(f"\n整合后：{len(merged_out)} 行 × {merged_out.shape[1]} 列")


if __name__ == "__main__":
    main()