# -*- coding: utf-8 -*-
"""
应用核心逻辑：模型推理、特征派生、数据读取与校验、在线获取。

这一层不依赖 Tkinter，便于单独测试（命令行里也能跑）。
依赖只有 numpy / pandas；模型是多阶段导出的 npz，不需要 scikit-learn。
"""

from __future__ import annotations

import json
import math
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

import numpy as np
import pandas as pd

# 目标站点：南宁市中心（与数据采集脚本一致）
SITE = {"name": "南宁市中心", "lat": 22.8170, "lon": 108.3665}

# 单次预测需要用户/文件提供的原始观测量（18 项，其余为派生特征）
RAW_COLS = [
    "pm2_5", "pm10", "co", "no2", "so2", "o3", "us_aqi", "flag_clean_air",
    "temperature", "humidity", "dew_point", "precipitation", "pressure",
    "wind_speed", "wind_direction", "cloud_cover",
]
# 允许的物理范围，用于导入校验与手动录入提示
RANGES = {
    "pm2_5": (0, 1000), "pm10": (0, 2000), "co": (0, 20000), "no2": (0, 1000),
    "so2": (0, 1000), "o3": (0, 1000), "us_aqi": (0, 500),
    "flag_clean_air": (0, 1), "temperature": (-30, 50), "humidity": (0, 100),
    "dew_point": (-40, 40), "precipitation": (0, 200), "pressure": (800, 1100),
    "wind_speed": (0, 200), "wind_direction": (0, 360), "cloud_cover": (0, 100),
}
CN_NAME = {
    "pm2_5": "PM2.5 浓度", "pm10": "PM10 浓度", "co": "CO 浓度", "no2": "NO2 浓度",
    "so2": "SO2 浓度", "o3": "O3 浓度", "us_aqi": "US AQI", "flag_clean_air": "极清洁标记",
    "temperature": "气温", "humidity": "相对湿度", "dew_point": "露点温度",
    "precipitation": "降水量", "pressure": "气压", "wind_speed": "风速",
    "wind_direction": "风向", "cloud_cover": "云量",
    # 派生特征（图表标注用）
    "hour": "小时", "dow": "星期几", "month": "月份",
    "hour_sin": "小时正弦", "hour_cos": "小时余弦",
    "dow_sin": "星期正弦", "dow_cos": "星期余弦", "is_weekend": "是否周末",
    "wind_dir_sin": "风向正弦", "wind_dir_cos": "风向余弦",
    "wind_u": "风东西分量", "wind_v": "风南北分量",
    "temp_dew_gap": "温度露点差", "is_raining": "是否降水",
    "pm25_lag1": "前 1 小时 PM2.5", "pm25_lag2": "前 2 小时 PM2.5",
    "pm25_lag3": "前 3 小时 PM2.5", "pm25_diff1": "1 小时变化量",
    "pm25_diff3": "3 小时变化量", "pm25_roll3": "3 小时滑动均值",
}
UNIT = {
    "pm2_5": "μg/m³", "pm10": "μg/m³", "co": "μg/m³", "no2": "μg/m³", "so2": "μg/m³",
    "o3": "μg/m³", "us_aqi": "", "flag_clean_air": "", "temperature": "℃",
    "humidity": "%", "dew_point": "℃", "precipitation": "mm", "pressure": "hPa",
    "wind_speed": "km/h", "wind_direction": "°", "cloud_cover": "%",
    "hour": " 时", "dow": "", "month": " 月",
}


class AppError(Exception):
    """带用户可读说明的业务异常。"""


def resource_path(*parts: str) -> str:
    """定位随程序分发的资源：打包后位于 _internal，源码运行时位于上级目录。"""
    base = getattr(sys, "_MEIPASS", None)
    candidates = []
    if base:
        candidates.append(os.path.join(base, *parts))
    here = os.path.dirname(os.path.abspath(__file__))
    candidates.append(os.path.join(here, *parts))
    candidates.append(os.path.join(os.path.dirname(here), *parts))
    for c in candidates:
        if os.path.exists(c):
            return c
    return candidates[0]


def us_aqi_from_pm25(pm: float) -> int:
    """由 PM2.5 浓度估算美国 EPA 口径 AQI（仅取 PM2.5 分指数，作缺省值）。"""
    bp = [(0.0, 9.0, 0, 50), (9.1, 35.4, 51, 100), (35.5, 55.4, 101, 150),
          (55.5, 125.4, 151, 200), (125.5, 225.4, 201, 300), (225.5, 325.4, 301, 500)]
    for lo, hi, ilo, ihi in bp:
        if lo <= pm <= hi:
            return int(round((ihi - ilo) / (hi - lo) * (pm - lo) + ilo))
    return 500


class PM25Model:
    """导出的组合模型：0.5×极端随机树 + 0.5×岭回归，另有超标概率与特征使用频次。"""

    def __init__(self, model_dir: str):
        self.dir = model_dir
        with open(os.path.join(model_dir, "model_meta.json"), encoding="utf-8") as f:
            self.meta = json.load(f)
        z = np.load(os.path.join(model_dir, "pm25_model.npz"))
        self.a = {k: z[k] for k in z.files}
        self.features = list(self.meta["features"])
        self.bands = self.meta["bands"]
        self.peak_thr = self.meta.get("peak_threshold", 35)
        self._importance = self._feature_usage()

    # ---- 树集成推理 -------------------------------------------------
    def _et(self, X: np.ndarray) -> np.ndarray:
        X = np.asarray(X, dtype=np.float64)
        n = X.shape[0]
        total = np.zeros(n)
        offs = self.a["tree_offsets"]
        thr = self.a["tree_threshold"]
        left, right, feat = self.a["tree_left"], self.a["tree_right"], self.a["tree_feature"]
        for k in range(len(offs) - 1):
            base = int(offs[k])
            idx = np.full(n, base, dtype=np.int64)
            while True:
                nl = left[idx]
                leaf = nl < 0
                if leaf.all():
                    break
                rows = np.where(~leaf)[0]
                f = feat[idx[rows]]
                go_left = X[rows, f].astype(np.float32) <= thr[idx[rows]]
                idx[rows] = np.where(go_left, nl[rows], right[idx[rows]]) + base
            total += self.a["tree_value"][idx]
        return total / (len(offs) - 1)

    def _linear(self, X, prefix):
        z = (X - self.a[f"{prefix}_mean"]) / self.a[f"{prefix}_scale"]
        return z @ self.a[f"{prefix}_coef"] + self.a[f"{prefix}_intercept"][0]

    def _feature_usage(self):
        """特征在全部树节点里被用作分裂条件的次数占比，用作重要性近似。"""
        f = self.a["tree_feature"]
        f = f[f >= 0]
        cnt = np.bincount(f, minlength=len(self.features)).astype(float)
        total = cnt.sum() or 1.0
        return dict(zip(self.features, cnt / total))

    @property
    def feature_usage(self) -> dict:
        return self._importance

    # ---- 对外接口 ---------------------------------------------------
    def predict_df(self, df: pd.DataFrame) -> pd.DataFrame:
        """输入含全部特征列的表，返回逐条预测结果。"""
        missing = [c for c in self.features if c not in df.columns]
        if missing:
            raise AppError("缺少模型需要的特征列：" + "、".join(missing))
        X = df[self.features].to_numpy(dtype=np.float64)
        p_et = self._et(X)
        p_ridge = self._linear(X, "ridge")
        z = (X - self.a["logit_mean"]) / self.a["logit_scale"]
        p_peak = 1.0 / (1.0 + np.exp(-(z @ self.a["logit_coef"] + self.a["logit_intercept"][0])))
        blend = 0.5 * p_et + 0.5 * p_ridge
        prob_mix = p_peak * p_et + (1 - p_peak) * blend
        out = pd.DataFrame({
            "ET预测": np.round(p_et, 2),
            "岭回归预测": np.round(p_ridge, 2),
            "组合预测": np.round(blend, 2),
            "概率加权预测": np.round(prob_mix, 2),
            "超标概率": np.round(p_peak, 3),
        })
        out["等级"] = [self.grade(v) for v in out["组合预测"]]
        return out

    def predict_one(self, features: dict) -> dict:
        row = pd.DataFrame([{k: features.get(k, np.nan) for k in self.features}])
        r = self.predict_df(row).iloc[0]
        return {
            "value": float(r["组合预测"]), "et": float(r["ET预测"]),
            "ridge": float(r["岭回归预测"]), "prob_mix": float(r["概率加权预测"]),
            "peak_prob": float(r["超标概率"]), "grade": r["等级"],
        }

    def grade(self, v: float) -> str:
        for b in self.bands:
            if v < b["上限"]:
                return b["等级"]
        return self.bands[-1]["等级"]

    def describe(self, v: float) -> str:
        for b in self.bands:
            if v < b["上限"]:
                return b["说明"]
        return self.bands[-1]["说明"]


# ---------------------------------------------------------------------
# 特征派生
# ---------------------------------------------------------------------
def derive_features(raw: dict, lags: list[float], when: datetime) -> dict:
    """把 18 项原始观测 + 近 3 小时 PM2.5 历史，展开为模型的 36 个特征。"""
    lag1, lag2, lag3 = lags
    h, dow, month = when.hour, when.weekday(), when.month
    ws = float(raw["wind_speed"])
    wd = math.radians(float(raw["wind_direction"]) % 360)
    pm = float(raw["pm2_5"])
    f = {}
    for c in RAW_COLS:
        v = raw.get(c, float("nan"))
        f[c] = float("nan") if v is None or v == "" else float(v)
    f.update({
        "hour": h, "dow": dow, "month": month,
        "hour_sin": math.sin(2 * math.pi * h / 24), "hour_cos": math.cos(2 * math.pi * h / 24),
        "dow_sin": math.sin(2 * math.pi * dow / 7), "dow_cos": math.cos(2 * math.pi * dow / 7),
        "is_weekend": int(dow >= 5),
        "wind_dir_sin": math.sin(wd), "wind_dir_cos": math.cos(wd),
        # 气象学约定：u 为向东分量、v 为向北分量
        "wind_u": -ws * math.sin(wd), "wind_v": -ws * math.cos(wd),
        "temp_dew_gap": float(raw["temperature"]) - float(raw["dew_point"]),
        "is_raining": int(float(raw["precipitation"]) > 0),
        "pm25_lag1": lag1, "pm25_lag2": lag2, "pm25_lag3": lag3,
        "pm25_diff1": pm - lag1, "pm25_diff3": pm - lag3,
        "pm25_roll3": (pm + lag1 + lag2) / 3.0,
    })
    # 极清洁标记与 AQI 缺省值由 PM2.5 推导
    f["flag_clean_air"] = int(pm < 3)
    aqi = raw.get("us_aqi")
    if aqi is None or (isinstance(aqi, float) and math.isnan(aqi)) or aqi == "":
        f["us_aqi"] = us_aqi_from_pm25(pm)
    return f


def check_raw(rec: dict) -> list[str]:
    """检查原始观测是否齐全、是否在合理范围内，返回问题列表。"""
    problems = []
    for c in RAW_COLS:
        v = rec.get(c, None)
        if v is None or (isinstance(v, float) and math.isnan(v)):
            if c in ("us_aqi", "flag_clean_air"):
                continue  # 允许缺省，后续自动推导
            problems.append(f"{CN_NAME[c]}（{c}）未填写")
            continue
        try:
            v = float(v)
        except (TypeError, ValueError):
            problems.append(f"{CN_NAME[c]}（{c}）不是数字：{v}")
            continue
        lo, hi = RANGES[c]
        if not (lo <= v <= hi):
            problems.append(f"{CN_NAME[c]}（{c}）超出合理范围 {lo}—{hi}{UNIT[c]}：{v}")
    return problems


# ---------------------------------------------------------------------
# 数据读取
# ---------------------------------------------------------------------
def read_table(path: str) -> pd.DataFrame:
    """读取本地 CSV，自动尝试常见编码，并给出明确的格式错误提示。"""
    last = None
    for enc in ("utf-8-sig", "utf-8", "gbk", "gb18030"):
        try:
            df = pd.read_csv(path, encoding=enc)
            break
        except UnicodeDecodeError as e:
            last = e
            continue
        except pd.errors.EmptyDataError:
            raise AppError("文件是空的，没有可读取的数据。")
        except pd.errors.ParserError as e:
            raise AppError(f"文件格式无法解析（第 {getattr(e, 'line', '?')} 行附近）。请确认是标准 CSV，逗号分隔、无合并单元格。")
    else:
        raise AppError(f"文件编码无法识别（尝试了 UTF-8 与 GBK）：{last}")
    if df.empty:
        raise AppError("文件没有数据行，至少需要 1 行观测记录。")
    df.columns = [str(c).strip() for c in df.columns]
    return df


def prepare_from_table(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """
    把导入的表整理成可预测的特征表。

    支持两种写法：
    1) 已包含模型 36 个特征列 —— 直接使用；
    2) 只包含原始观测（+ time）—— 自动派生特征，滞后项取同表内前几行。
    返回（特征表, 提示信息列表）。
    """
    notes = []
    need_raw = [c for c in RAW_COLS if c not in ("us_aqi", "flag_clean_air")]
    missing_raw = [c for c in need_raw if c not in df.columns]
    if missing_raw:
        raise AppError("表中缺少必需的列：" + "、".join(f"{c}（{CN_NAME[c]}）" for c in missing_raw)
                       + "。\n可参考安装目录 sample 文件夹里的样例文件。")
    for c in RAW_COLS:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    if df[need_raw].isna().any().any():
        bad = df[need_raw].isna().sum()
        bad = bad[bad > 0]
        raise AppError("以下列存在空值或非数字内容：" +
                       "、".join(f"{c}（{int(n)} 行）" for c, n in bad.items()))
    # 范围校验，逐行给出第一条问题即可，避免刷屏
    for i, row in df.iterrows():
        probs = check_raw(row.to_dict())
        if probs:
            raise AppError(f"第 {i + 2} 行数据有问题：\n" + "\n".join(probs[:4]))

    if "time" in df.columns:
        df["time"] = pd.to_datetime(df["time"], errors="coerce")
        if df["time"].isna().any():
            raise AppError("time 列存在无法解析的时间，示例格式：2026-12-07 20:00")
        df = df.sort_values("time").reset_index(drop=True)
    else:
        notes.append("未提供 time 列，按当前时间与行序号推断小时信息。")
        now = datetime.now()
        df["time"] = pd.to_datetime([now] * len(df))

    feats = []
    for i in range(len(df)):
        row = df.iloc[i].to_dict()
        when = row["time"].to_pydatetime()
        lags = []
        for k in (1, 2, 3):
            col = f"pm25_lag{k}"
            if col in df.columns and not pd.isna(row.get(col)):
                lags.append(float(row[col]))
            elif i - k >= 0:
                lags.append(float(df.iloc[i - k]["pm2_5"]))
            else:
                lags.append(float(row["pm2_5"]))
                notes.append(f"第 {i + 1} 行缺少 {k} 小时前的 PM2.5，已用当前值代替。")
        feats.append(derive_features(row, lags, when))
    return pd.DataFrame(feats), notes


# ---------------------------------------------------------------------
# 在线获取（Open-Meteo 公开接口，无需密钥）
# ---------------------------------------------------------------------
AIR_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
WX_URL = "https://api.open-meteo.com/v1/forecast"


def _get_json(url: str, params: dict, timeout=15) -> dict:
    full = url + "?" + urllib.parse.urlencode(params, safe=",/:")
    req = urllib.request.Request(full, headers={"User-Agent": "PM25Forecast/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise AppError(f"接口返回错误状态 {e.code}。可能是参数或频次限制，请稍后再试。")
    except urllib.error.URLError as e:
        raise AppError(f"无法连接网络：{e.reason}。\n可改用「导入本地数据」或「手动录入」。")
    except json.JSONDecodeError:
        raise AppError("接口返回的内容不是有效 JSON，请稍后再试。")


def fetch_online(days: int = 2) -> tuple[pd.DataFrame, list[str]]:
    """从 Open-Meteo 拉取空气质量与气象的逐小时序列，返回原始观测表。"""
    common = {"latitude": SITE["lat"], "longitude": SITE["lon"],
              "timezone": "Asia/Shanghai", "past_days": days, "forecast_days": 1}
    air = _get_json(AIR_URL, {**common, "hourly": "pm2_5,pm10,carbon_monoxide,nitrogen_dioxide,"
                                                     "sulphur_dioxide,ozone,us_aqi"})
    wx = _get_json(WX_URL, {**common, "hourly": "temperature_2m,relative_humidity_2m,dew_point_2m,"
                                                "precipitation,surface_pressure,wind_speed_10m,"
                                                "wind_direction_10m,cloud_cover"})
    if "hourly" not in air or "hourly" not in wx:
        raise AppError("接口返回缺少 hourly 字段，可能站点参数无效。")
    fa = pd.DataFrame(air["hourly"]).rename(columns={
        "pm2_5": "pm2_5", "pm10": "pm10", "carbon_monoxide": "co",
        "nitrogen_dioxide": "no2", "sulphur_dioxide": "so2", "ozone": "o3", "us_aqi": "us_aqi"})
    fw = pd.DataFrame(wx["hourly"]).rename(columns={
        "temperature_2m": "temperature", "relative_humidity_2m": "humidity",
        "dew_point_2m": "dew_point", "precipitation": "precipitation",
        "surface_pressure": "pressure", "wind_speed_10m": "wind_speed",
        "wind_direction_10m": "wind_direction", "cloud_cover": "cloud_cover"})
    df = fa.merge(fw, on="time", how="inner")
    df["time"] = pd.to_datetime(df["time"])
    keep = ["time"] + [c for c in RAW_COLS if c in df.columns]
    df = df[keep].dropna(subset=["pm2_5", "temperature"]).reset_index(drop=True)
    now = pd.Timestamp.now().floor("h")
    df = df[df["time"] <= now].reset_index(drop=True)
    if len(df) < 4:
        raise AppError("接口返回的有效小时数不足（少于 4 小时），无法构造滞后特征。")
    # 风向风速单位：接口为 km/h，与采集脚本一致；缺失值按前值补齐
    df = df.ffill().bfill()
    notes = [f"已从 Open-Meteo 获取 {len(df)} 小时数据，最新一条为 {df['time'].iloc[-1]:%Y-%m-%d %H:%M}。"]
    return df, notes
