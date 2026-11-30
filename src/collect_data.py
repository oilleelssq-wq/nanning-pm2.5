# -*- coding: utf-8 -*-
"""
数据采集脚本：为「南宁市 PM2.5 小时浓度预测」项目采集三类真实数据源。

数据源
  S1  Open-Meteo 空气质量 API (CAMS 模式场)  -> data/raw/air_quality_raw.csv
  S2  Open-Meteo 历史气象 API (ERA5 再分析)   -> data/raw/weather_raw.csv
  S3  中国天气网实况接口 (中国气象局站点观测) -> data/raw/weather_cn_snapshots.csv（逐次追加）

运行：python src/collect_data.py --days 90
"""

import argparse
import csv
import json
import os
import sys
import time
from datetime import datetime, timedelta

import requests

# ---------------------------------------------------------------------------
# 全局配置
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(BASE_DIR, "data", "raw")

# 南宁市中心（青秀区）经纬度，所有空间数据都取该点
LAT, LON = 22.8170, 108.3665
TZ = "Asia/Shanghai"

# 中国天气网城市编码：南宁 = 101300101
WEATHER_CN_CITY = "101300101"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Referer": "http://www.weather.com.cn/",
}


def _get_json(url, params=None, retries=3, timeout=40):
    """带重试的 GET-JSON 请求，返回解析后的 dict。"""
    last_err = None
    for i in range(retries):
        try:
            resp = requests.get(url, params=params, headers=HEADERS, timeout=timeout)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:  # 网络抖动时退避重试
            last_err = e
            print(f"  [重试 {i + 1}/{retries}] {e}", file=sys.stderr)
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"请求失败: {url} -> {last_err}")


# ---------------------------------------------------------------------------
# S1: Open-Meteo 空气质量 API
# ---------------------------------------------------------------------------
def collect_air_quality(past_days=90, out_path=None):
    """采集逐小时污染物浓度。字段均为 μg/m³（CO 为 μg/m³）。"""
    url = "https://air-quality-api.open-meteo.com/v1/air-quality"
    params = {
        "latitude": LAT,
        "longitude": LON,
        # 六项常规污染物 + 美式 AQI 折算值（用于与官方 AQI 交叉核验）
        "hourly": "pm2_5,pm10,carbon_monoxide,nitrogen_dioxide,"
                  "sulphur_dioxide,ozone,us_aqi",
        "past_days": past_days,
        "forecast_days": 1,
        "timezone": TZ,
    }
    data = _get_json(url, params)
    hourly = data["hourly"]
    rows = []
    for i in range(len(hourly["time"])):
        rows.append({
            "time": hourly["time"][i],
            "pm2_5": hourly["pm2_5"][i],
            "pm10": hourly["pm10"][i],
            "co": hourly["carbon_monoxide"][i],
            "no2": hourly["nitrogen_dioxide"][i],
            "so2": hourly["sulphur_dioxide"][i],
            "o3": hourly["ozone"][i],
            "us_aqi": hourly["us_aqi"][i],
        })
    out_path = out_path or os.path.join(RAW_DIR, "air_quality_raw.csv")
    _write_csv(out_path, rows)
    print(f"[S1] Open-Meteo 空气质量: {len(rows)} 条 -> {out_path}")
    return rows


# ---------------------------------------------------------------------------
# S2: Open-Meteo 历史气象 API（ERA5 再分析）
# ---------------------------------------------------------------------------
def collect_weather(past_days=90, out_path=None):
    """采集逐小时气象要素，用作污染物扩散条件特征。"""
    end = datetime.now()
    start = end - timedelta(days=past_days)
    url = "https://archive-api.open-meteo.com/v1/archive"
    params = {
        "latitude": LAT,
        "longitude": LON,
        "start_date": start.strftime("%Y-%m-%d"),
        "end_date": end.strftime("%Y-%m-%d"),
        "hourly": "temperature_2m,relative_humidity_2m,dew_point_2m,"
                  "precipitation,surface_pressure,wind_speed_10m,"
                  "wind_direction_10m,cloud_cover",
        "timezone": TZ,
    }
    data = _get_json(url, params)
    hourly = data["hourly"]
    rows = []
    for i in range(len(hourly["time"])):
        rows.append({
            "time": hourly["time"][i],
            "temperature": hourly["temperature_2m"][i],
            "humidity": hourly["relative_humidity_2m"][i],
            "dew_point": hourly["dew_point_2m"][i],
            "precipitation": hourly["precipitation"][i],
            "pressure": hourly["surface_pressure"][i],
            "wind_speed": hourly["wind_speed_10m"][i],
            "wind_direction": hourly["wind_direction_10m"][i],
            "cloud_cover": hourly["cloud_cover"][i],
        })
    out_path = out_path or os.path.join(RAW_DIR, "weather_raw.csv")
    _write_csv(out_path, rows)
    print(f"[S2] Open-Meteo 气象: {len(rows)} 条 -> {out_path}")
    return rows


# ---------------------------------------------------------------------------
# S3: 中国天气网实况接口（中国气象局观测，含官方 PM2.5/AQI）
# ---------------------------------------------------------------------------
def collect_weather_cn(out_path=None):
    """抓取南宁实况观测快照并追加写入。

    该接口返回的是"当前实况"，只能通过定时运行逐步积累序列，
    因此按采集时间追加，作为独立第三方观测与核验源。
    """
    url = f"http://d1.weather.com.cn/sk_2d/{WEATHER_CN_CITY}.html"
    resp = requests.get(url, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    resp.encoding = "utf-8"  # 站点未声明编码，强制按 UTF-8 解码，避免中文乱码
    text = resp.text
    payload = text[text.index("{"): text.rindex("}") + 1]
    d = json.loads(payload)

    row = {
        "collect_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "obs_time": d.get("time", ""),
        "city": d.get("cityname", ""),
        "temp": _num(d.get("temp")),
        "humidity": _num(str(d.get("SD", "")).replace("%", "")),
        "wind_dir": d.get("WD", ""),
        "wind_level": d.get("WS", ""),
        "wind_speed": _num(str(d.get("wse", "")).replace("km/h", "")),
        "pressure": _num(d.get("qy")),
        "visibility": _num(str(d.get("njd", "")).replace("km", "")),
        "rain": _num(d.get("rain")),
        "weather": d.get("weather", ""),
        "aqi": _num(d.get("aqi")),
        # 注意：aqi_pm25 是 PM2.5 的 AQI 分指数（国标 HJ 633-2012），不是浓度值
        "aqi_pm25": _num(d.get("aqi_pm25")),
    }

    out_path = out_path or os.path.join(RAW_DIR, "weather_cn_snapshots.csv")
    exists = os.path.exists(out_path)
    with open(out_path, "a", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(row.keys()))
        if not exists:
            writer.writeheader()
        writer.writerow(row)
    print(f"[S3] 中国天气网实况: 已追加 1 条 -> {out_path}")
    return row


def _num(v):
    """把字符串转成 float，失败返回 None。"""
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _write_csv(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description="采集南宁 PM2.5 预测项目所需的多源数据")
    parser.add_argument("--days", type=int, default=90, help="历史回溯天数（默认 90）")
    parser.add_argument("--skip-s3", action="store_true", help="跳过中国天气网实时快照采集")
    args = parser.parse_args()

    os.makedirs(RAW_DIR, exist_ok=True)
    collect_air_quality(args.days)
    collect_weather(args.days)
    if not args.skip_s3:
        collect_weather_cn()


if __name__ == "__main__":
    main()
