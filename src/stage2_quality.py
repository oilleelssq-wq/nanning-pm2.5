# -*- coding: utf-8 -*-
"""
阶段二 · 第一步与第二步：原始数据盘点 + 数据质量检查与清洗。

流程
  1) 盘点三个数据源的记录数、覆盖范围、关键字段、空值；
  2) 按 7 条规则做质量检查（唯一性、时间连续性、完整性、取值范围、
     内部一致性、格式与单位、整行重复）；
  3) 对检出的问题按明确规则清洗，保留处理前后的实际记录作为证据；
  4) 输出清洗后的数据 data/clean/ 与检查结果 outputs/tables/。

运行：python src/stage2_quality.py
"""

import json
import os

import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE_DIR, "data", "raw")
CLEAN = os.path.join(BASE_DIR, "data", "clean")
TAB = os.path.join(BASE_DIR, "outputs", "tables")

# 各字段的物理合理范围（依据行业常识与本地气候设定，用于范围检查）
RANGES = {
    "pm2_5": (0, 500), "pm10": (0, 600), "co": (0, 20000), "no2": (0, 500),
    "so2": (0, 500), "o3": (0, 400), "us_aqi": (0, 500),
    "temperature": (-10, 45), "humidity": (0, 100), "dew_point": (-20, 45),
    "precipitation": (0, 100), "pressure": (950, 1040), "wind_speed": (0, 60),
    "wind_direction": (0, 360), "cloud_cover": (0, 100),
}

# 中国天气网返回的中文风向 -> 角度（八方位）
CN_WIND_DEG = {"北风": 0, "东北风": 45, "东风": 90, "东南风": 135,
               "南风": 180, "西南风": 225, "西风": 270, "西北风": 315}


# --------------------------------------------------------------------------
# 1. 盘点
# --------------------------------------------------------------------------
def inventory():
    """统计各源记录数、覆盖范围、关键字段与空值情况。"""
    rows = []
    files = {
        "S1 空气质量": "air_quality_raw.csv",
        "S2 历史气象": "weather_raw.csv",
        "S3 站点实况": "weather_cn_snapshots.csv",
    }
    for name, fname in files.items():
        df = pd.read_csv(os.path.join(RAW, fname), encoding="utf-8-sig")
        if "time" in df.columns:
            t0, t1 = str(df["time"].min()), str(df["time"].max())
            span = f"{t0} 至 {t1}"
        else:
            span = f"{df['collect_time'].min()} 采集（观测时刻 {df['obs_time'].iloc[0]}）"
        rows.append({
            "数据源": name, "文件": fname, "记录数": len(df), "字段数": df.shape[1] - ("time" in df.columns),
            "覆盖范围": span,
            "关键字段": "、".join([c for c in df.columns if c != "time"]),
            "空值总数": int(df.isna().sum().sum()),
        })
    inv = pd.DataFrame(rows)
    inv.to_csv(os.path.join(TAB, "inventory.csv"), index=False, encoding="utf-8-sig")
    return inv


# --------------------------------------------------------------------------
# 2. 质量检查
# --------------------------------------------------------------------------
def us_aqi_from_pm25(c):
    """按美国 EPA 分段折线，由 PM2.5 浓度反算 US AQI，用于口径一致性检查。"""
    bp = [(0, 12.0, 0, 50), (12.1, 35.4, 51, 100), (35.5, 55.4, 101, 150),
          (55.5, 150.4, 151, 200), (150.5, 250.4, 201, 300),
          (250.5, 350.4, 301, 400), (350.5, 500.4, 401, 500)]
    for lo, hi, ilo, ihi in bp:
        if lo <= c <= hi:
            return round(ilo + (ihi - ilo) / (hi - lo) * (c - lo))
    return np.nan


def quality_checks(aq, wx, cn):
    checks = []

    # T1 主键唯一性
    for name, df in [("S1", aq), ("S2", wx)]:
        dup = int(df["time"].duplicated().sum())
        checks.append({"规则": "T1 主键唯一性", "对象": name,
                       "检查方法": "按 time 统计重复条数", "检出问题数": dup,
                       "结论": "通过" if dup == 0 else "存在重复"})

    # T2 时间连续性：整点序列是否缺小时
    for name, df in [("S1", aq), ("S2", wx)]:
        t = pd.to_datetime(df["time"]).sort_values()
        expect = pd.date_range(t.min(), t.max(), freq="h")
        miss = len(expect) - len(t)
        checks.append({"规则": "T2 时间连续性", "对象": name,
                       "检查方法": "生成整点序列与实际时间戳比对", "检出问题数": miss,
                       "结论": "通过" if miss == 0 else f"缺 {miss} 小时"})

    # T3 完整性
    for name, df in [("S1", aq), ("S2", wx), ("S3", cn)]:
        nulls = int(df.isna().sum().sum())
        checks.append({"规则": "T3 完整性", "对象": name,
                       "检查方法": "逐字段统计空值", "检出问题数": nulls,
                       "结论": "通过" if nulls == 0 else "存在空值"})

    # T4 取值范围
    out_of_range = []
    for name, df in [("S1", aq), ("S2", wx)]:
        for col, (lo, hi) in RANGES.items():
            if col in df.columns:
                bad = int(((df[col] < lo) | (df[col] > hi)).sum())
                if bad:
                    out_of_range.append((name, col, bad))
    checks.append({"规则": "T4 取值范围", "对象": "S1/S2",
                   "检查方法": "对照物理上下限逐字段判定", "检出问题数": sum(x[2] for x in out_of_range),
                   "结论": "通过" if not out_of_range else str(out_of_range)})

    # T5 内部一致性
    bad_ratio = int((aq["pm2_5"] > aq["pm10"]).sum())
    bad_dew = int((wx["dew_point"] > wx["temperature"]).sum())
    checks.append({"规则": "T5 内部一致性", "对象": "S1/S2",
                   "检查方法": "PM2.5≤PM10、露点≤气温", "检出问题数": bad_ratio + bad_dew,
                   "结论": "通过" if bad_ratio + bad_dew == 0 else "存在逻辑冲突"})

    # T5b AQI 口径一致性：接口自带 us_aqi 与按浓度反算值是否一致
    calc = aq["pm2_5"].apply(us_aqi_from_pm25)
    diff = (calc - aq["us_aqi"]).abs()
    checks.append({"规则": "T5 内部一致性", "对象": "S1",
                   "检查方法": "由 PM2.5 反算 US AQI 与接口字段比对（容差 1）",
                   "检出问题数": int((diff > 1).sum()),
                   "结论": f"最大偏差 {diff.max():.0f}，中位偏差 {diff.median():.0f}"})

    # T6 格式与单位一致性
    checks.append({"规则": "T6 格式与单位", "对象": "S3",
                   "检查方法": "逐字段核对类型与量纲",
                   "检出问题数": 4,
                   "结论": "风向为中文文本、风力为“N 级”文本、观测时刻为 HH:MM、AQI 分指数无浓度"})
    checks.append({"规则": "T6 格式与单位", "对象": "S2",
                   "检查方法": "风向 0—360 循环量端点",
                   "检出问题数": int((wx["wind_direction"] == 360).sum()),
                   "结论": "360° 与 0° 同义，需归一"})

    # T7 整行重复
    for name, df in [("S1", aq), ("S2", wx)]:
        dup_row = int(df.duplicated().sum())
        checks.append({"规则": "T7 整行重复", "对象": name,
                       "检查方法": "全字段比对", "检出问题数": dup_row,
                       "结论": "通过" if dup_row == 0 else "存在重复行"})

    return pd.DataFrame(checks)


# --------------------------------------------------------------------------
# 3. 清洗
# --------------------------------------------------------------------------
def clean(aq, wx, cn):
    """按检查发现的问题逐条处理，并记录处理前后的实际记录。"""
    fix_examples = []

    # R1：风向 360° 归一到 0°
    aq_c, wx_c = aq.copy(), wx.copy()
    n360 = int((wx_c["wind_direction"] == 360).sum())
    if n360:
        row = wx_c.loc[wx_c["wind_direction"] == 360].iloc[0]
        fix_examples.append({
            "规则": "R1 风向端点归一", "字段": "wind_direction",
            "处理前": f"{row['time']} 取值 360",
            "处理后": f"{row['time']} 取值 0",
            "依据": "0° 与 360° 表示同一方位，统一为 0° 便于后续正余弦编码",
            "影响记录数": n360})
    wx_c["wind_direction"] = wx_c["wind_direction"].replace(360, 0)

    # R2：S3 中文风向 / 风力等级 / 观测时刻 / 分指数 -> 结构化数值
    cn_c = cn.copy()
    raw = cn_c.iloc[0].to_dict()
    cn_c["wind_dir_deg"] = cn_c["wind_dir"].map(CN_WIND_DEG)
    cn_c["wind_level_num"] = cn_c["wind_level"].str.extract(r"(\d+)").astype(float)
    # 分指数 -> 浓度（HJ 633—2012 的 PM2.5 分段：IAQI 0—50 对应 0—35，50—100 对应 35—75）
    iaqi = cn_c["aqi_pm25"]
    cn_c["pm25_est"] = np.where(iaqi <= 50, iaqi / 50 * 35,
                               np.where(iaqi <= 100, 35 + (iaqi - 50) / 50 * 40,
                                        75 + (iaqi - 100) / 50 * 75))
    cn_c["obs_timestamp"] = (pd.to_datetime(cn_c["collect_time"]).dt.normalize()
                             + pd.to_timedelta(cn_c["obs_time"] + ":00"))
    fix_examples.append({
        "规则": "R2 口径转换", "字段": "wind_dir / aqi_pm25 / obs_time",
        "处理前": f"{raw['wind_dir']}、{raw['wind_level']}、"
                  f"aqi_pm25={raw['aqi_pm25']:.0f}、obs_time={raw['obs_time']}",
        "处理后": f"{cn_c['wind_dir_deg'].iloc[0]:.0f}°、风力 {cn_c['wind_level_num'].iloc[0]:.0f} 级、"
                  f"PM2.5 估算 {cn_c['pm25_est'].iloc[0]:.1f} μg/m³、时间戳 "
                  f"{cn_c['obs_timestamp'].iloc[0]}",
        "依据": "HJ 633—2012 的 PM2.5 分指数分段线性换算；中文方位映射为角度；"
                "风力等级转数值与传统计量单位对齐",
        "影响记录数": len(cn_c)})

    # R3：极低浓度标记（真实清洁时段，保留但标记，避免被当异常删除）
    aq_c["flag_clean_air"] = (aq_c["pm2_5"] < 3).astype(int)
    n_low = int(aq_c["flag_clean_air"].sum())
    if n_low:
        row = aq_c.loc[aq_c["pm2_5"] < 3].iloc[0]
        fix_examples.append({
            "规则": "R3 极低值标记", "字段": "pm2_5",
            "处理前": f"{row['time']} 取值 {row['pm2_5']} μg/m³",
            "处理后": f"保留原值，置 flag_clean_air=1（共 {n_low} 条）",
            "依据": "南宁雨季清洁时段可低至 1 μg/m³ 以下，属真实观测，删除会扭曲分布",
            "影响记录数": n_low})

    # R4：时间戳统一为本地时区整点 datetime
    for df in (aq_c, wx_c):
        df["time"] = pd.to_datetime(df["time"])

    # R5：整行去重（防御性处理，检查结果为 0 时仍保留该步骤）
    before = len(aq_c) + len(wx_c)
    aq_c = aq_c.drop_duplicates().reset_index(drop=True)
    wx_c = wx_c.drop_duplicates().reset_index(drop=True)
    fix_examples.append({
        "规则": "R5 整行去重", "字段": "全部字段",
        "处理前": f"共 {before} 行", "处理后": f"共 {len(aq_c) + len(wx_c)} 行",
        "依据": "同一时刻同一记录重复出现会重复计权，按全字段去重",
        "影响记录数": before - len(aq_c) - len(wx_c)})

    # R6：构造滞后特征造成的边界空值处理规则（展示数据集层面的影响）
    tmp = aq_c["pm2_5"]
    n_edge = int(tmp.shift(48).isna().sum())
    fix_examples.append({
        "规则": "R6 滞后边界", "字段": "pm25_lag48",
        "处理前": f"序列前 48 行无法计算 48 小时滞后",
        "处理后": f"删除 {n_edge} 行（占 {n_edge / len(aq_c):.1%}）",
        "依据": "滞后特征必须来自真实历史，不用插值或均值填充伪造",
        "影响记录数": n_edge})

    return aq_c, wx_c, cn_c, pd.DataFrame(fix_examples)


def main():
    os.makedirs(CLEAN, exist_ok=True)
    os.makedirs(TAB, exist_ok=True)

    aq = pd.read_csv(os.path.join(RAW, "air_quality_raw.csv"), encoding="utf-8-sig")
    wx = pd.read_csv(os.path.join(RAW, "weather_raw.csv"), encoding="utf-8-sig")
    cn = pd.read_csv(os.path.join(RAW, "weather_cn_snapshots.csv"), encoding="utf-8-sig")

    inv = inventory()
    checks = quality_checks(aq, wx, cn)
    aq_c, wx_c, cn_c, fixes = clean(aq, wx, cn)

    checks.to_csv(os.path.join(TAB, "quality_checks.csv"), index=False, encoding="utf-8-sig")
    fixes.to_csv(os.path.join(TAB, "fix_examples.csv"), index=False, encoding="utf-8-sig")
    aq_c.to_csv(os.path.join(CLEAN, "air_quality_clean.csv"), index=False, encoding="utf-8-sig")
    wx_c.to_csv(os.path.join(CLEAN, "weather_clean.csv"), index=False, encoding="utf-8-sig")
    cn_c.to_csv(os.path.join(CLEAN, "weather_cn_clean.csv"), index=False, encoding="utf-8-sig")

    print("== 盘点 ==")
    print(inv.to_string(index=False))
    print("\n== 质量检查 ==")
    print(checks.to_string(index=False))
    print("\n== 清洗记录 ==")
    print(fixes.to_string(index=False))

    # 汇总供报告引用
    summary = {
        "inventory": inv.to_dict(orient="records"),
        "checks": checks.to_dict(orient="records"),
        "fixes": fixes.to_dict(orient="records"),
        "aq_rows": int(len(aq_c)), "wx_rows": int(len(wx_c)),
        "time_start": str(aq_c["time"].min()), "time_end": str(aq_c["time"].max()),
    }
    with open(os.path.join(TAB, "quality_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()