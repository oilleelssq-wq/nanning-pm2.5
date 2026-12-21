# -*- coding: utf-8 -*-
"""
生成随程序分发的两个素材文件与图标。

- app/sample/样例输入.csv：预留测试集最后 24 小时的原始观测，给用户做「完整案例」演示
- app/assets/backtest.csv：预留测试集 474 条的 36 个特征与实测标签，供程序内置回测
- app/assets/app.ico：程序与安装程序使用的图标

运行：python "04-软件交付/packaging/make_assets.py"
"""

import os

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
APP = os.path.join(BASE, "04-软件交付", "app")
DATA = os.path.join(BASE, "data", "final", "dataset_main.csv")

RAW = ["pm2_5", "pm10", "co", "no2", "so2", "o3", "us_aqi", "temperature", "humidity",
       "dew_point", "precipitation", "pressure", "wind_speed", "wind_direction", "cloud_cover"]
DROP = ("time", "y", "y_grade", "target_bin", "split", "sample_weight")


def main():
    os.makedirs(os.path.join(APP, "sample"), exist_ok=True)
    os.makedirs(os.path.join(APP, "assets"), exist_ok=True)
    df = pd.read_csv(DATA, encoding="utf-8-sig", parse_dates=["time"]).sort_values("time")
    te = df[df["split"] == "test"].reset_index(drop=True)

    # 样例：2026-12-02 05:00 至 12-04 04:00 的 48 小时原始观测。
    # 这一段含 12-03 夜间到 12-04 凌晨的浓度抬升（实测 30—70 μg/m³），
    # 能同时演示历史曲线、等级换算与超标预警。
    sample = te[(te["time"] >= "2026-12-02 05:00") & (te["time"] <= "2026-12-04 04:00")][["time"] + RAW].copy()
    if sample.empty:
        sample = te.tail(24)[["time"] + RAW].copy()
    sample["time"] = sample["time"].dt.strftime("%Y-%m-%d %H:%M")
    for c in RAW:
        sample[c] = sample[c].round(2)
    out_sample = os.path.join(APP, "sample", "样例输入.csv")
    sample.to_csv(out_sample, index=False, encoding="utf-8-sig")

    # 回测：完整特征 + 实测值
    feats = [c for c in df.columns if c not in DROP]
    bt = te[["time"] + feats + ["y"]].copy()
    bt["time"] = bt["time"].dt.strftime("%Y-%m-%d %H:%M")
    out_bt = os.path.join(APP, "assets", "backtest.csv")
    bt.to_csv(out_bt, index=False, encoding="utf-8-sig")

    # 图标：深蓝底 + 折线 + 数值点
    size = 256
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([8, 8, size - 8, size - 8], radius=44, fill=(20, 62, 92, 255))
    d.rounded_rectangle([8, 8, size - 8, size - 8], radius=44, outline=(255, 255, 255, 60), width=3)
    pts = [(40, 176), (78, 150), (112, 168), (148, 108), (186, 122), (216, 74)]
    d.line(pts, fill=(122, 200, 240, 255), width=9, joint="curve")
    for p in pts:
        d.ellipse([p[0] - 7, p[1] - 7, p[0] + 7, p[1] + 7], fill=(255, 210, 90, 255))
    try:
        font = ImageFont.truetype("msyhbd.ttc", 54)
    except Exception:
        font = ImageFont.load_default()
    d.text((36, 30), "PM2.5", font=font, fill=(255, 255, 255, 235))
    img.save(os.path.join(APP, "assets", "app.ico"),
             sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])

    print("样例", len(sample), "行 ->", out_sample)
    print("回测", len(bt), "行 ->", out_bt)
    print("图标 ->", os.path.join(APP, "assets", "app.ico"))


if __name__ == "__main__":
    main()