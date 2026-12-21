# -*- coding: utf-8 -*-
"""
阶段三公共模块：数据加载、时间切分、评价指标、模型工厂。

数据约定（来自指南二）：
- data/final/dataset_main.csv          主用数据集，split 列已给出 train/test
- data/final/dataset_coldstart.csv     冷启动集（无滞后特征）
- data/final/dataset_peakweighted.csv  峰值加权集（多一列 sample_weight）
- data/final/dataset_daytime.csv       日间集（仅 06:00—22:00）

切分约定：
- 预留测试集 = split == 'test'，只在第 8 步最终评价时使用；
- 训练集内部再按时间顺序取前 80% 为 dev、后 20% 为 val，用于选模型、调参、比较方案。
"""

import os

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FINAL = os.path.join(BASE, "data", "final")
TAB = os.path.join(BASE, "outputs", "tables3")
FIG = os.path.join(BASE, "outputs", "figures3")
MODEL_DIR = os.path.join(BASE, "models")

DROP = ("time", "y", "y_grade", "target_bin", "split", "sample_weight")

for _d in (TAB, FIG, MODEL_DIR):
    os.makedirs(_d, exist_ok=True)


def load(name="main"):
    """读取最终数据集，返回按时间升序的 DataFrame。"""
    path = os.path.join(FINAL, f"dataset_{name}.csv")
    df = pd.read_csv(path, encoding="utf-8-sig", parse_dates=["time"])
    return df.sort_values("time").reset_index(drop=True)


def feature_cols(df):
    return [c for c in df.columns if c not in DROP]


def split_dev_val(df, val_ratio=0.2):
    """训练集内部按时间顺序再切 dev/val，测试集不动。"""
    tr = df[df["split"] == "train"].reset_index(drop=True)
    n = int(len(tr) * (1 - val_ratio))
    return tr.iloc[:n].copy(), tr.iloc[n:].copy()


def metrics(y_true, y_pred, name=""):
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    m = y_true >= 35
    out = {
        "MAE": round(mean_absolute_error(y_true, y_pred), 3),
        "RMSE": round(np.sqrt(mean_squared_error(y_true, y_pred)), 3),
        "R2": round(r2_score(y_true, y_pred), 3),
        "偏差": round(float(np.mean(y_pred - y_true)), 3),
        "峰值段MAE": round(mean_absolute_error(y_true[m], y_pred[m]), 3) if m.any() else np.nan,
        "峰值段样本": int(m.sum()),
    }
    if name:
        out = {"方案": name, **out}
    return out


def peak_recall(y_true, y_pred, thr=35):
    """把预测值 ≥ thr 视为预警，统计对真实峰值样本的召回率与误报率。"""
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    hit = (y_true >= thr)
    flag = (y_pred >= thr)
    tp = int((hit & flag).sum())
    fn = int((hit & ~flag).sum())
    fp = int((~hit & flag).sum())
    tn = int((~hit & ~flag).sum())
    return {
        "峰值召回": round(tp / (tp + fn), 3) if tp + fn else np.nan,
        "误报率": round(fp / (fp + tn), 3) if fp + tn else np.nan,
        "命中/漏报/误报": f"{tp}/{fn}/{fp}",
    }


def build_model(key, seed=42):
    """按名称构造模型；默认参数优先，标准化只对尺度敏感模型生效。"""
    from sklearn.ensemble import (ExtraTreesRegressor, GradientBoostingRegressor,
                                  HistGradientBoostingRegressor, RandomForestRegressor)
    from sklearn.linear_model import Ridge
    from sklearn.neighbors import KNeighborsRegressor
    from sklearn.neural_network import MLPRegressor
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.svm import SVR

    if key == "Ridge":
        return Pipeline([("sc", StandardScaler()), ("m", Ridge(alpha=1.0))])
    if key == "KNN":
        return Pipeline([("sc", StandardScaler()), ("m", KNeighborsRegressor(n_neighbors=5))])
    if key == "SVR":
        return Pipeline([("sc", StandardScaler()), ("m", SVR(kernel="rbf", C=1.0, epsilon=0.1))])
    if key == "MLP":
        return Pipeline([("sc", StandardScaler()),
                         ("m", MLPRegressor(hidden_layer_sizes=(64, 32), max_iter=800,
                                            random_state=seed))])
    if key == "RandomForest":
        return RandomForestRegressor(n_estimators=100, random_state=seed, n_jobs=-1)
    if key == "ExtraTrees":
        return ExtraTreesRegressor(n_estimators=100, random_state=seed, n_jobs=-1)
    if key == "GradientBoosting":
        return GradientBoostingRegressor(random_state=seed)
    if key == "HistGradientBoosting":
        return HistGradientBoostingRegressor(random_state=seed)
    raise ValueError(key)


def fit_predict(model, tr, va, feats, use_weight=False):
    if use_weight and "sample_weight" in tr.columns:
        model.fit(tr[feats], tr["y"], **{"m__sample_weight" if hasattr(model, "named_steps") else "sample_weight": tr["sample_weight"]})
    else:
        model.fit(tr[feats], tr["y"])
    return model.predict(va[feats])