# -*- coding: utf-8 -*-
"""
应用内图表：全部由应用读到的数据或刚跑出的预测结果绘制。

统一约定
- 纵轴单位与图例都写在图上，峰值阈值 35 / 75 μg/m³ 用虚线标出并注明含义。
- 配色固定：实测深灰、预测蓝、阈值紫、超标红，避免同一张图里颜色语义漂移。
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from matplotlib import font_manager
from matplotlib.figure import Figure

C_ACTUAL = "#333333"
C_PRED = "#2C6E9B"
C_THR = "#8E44AD"
C_WARN = "#C0392B"
C_OK = "#27AE60"


def setup_fonts():
    """优先使用系统中文字体，找不到时退化为默认字体（仍可出图，只是中文为方框）。"""
    names = {f.name for f in font_manager.fontManager.ttflist}
    for cand in ("Microsoft YaHei", "SimHei", "Noto Sans CJK SC", "Arial Unicode MS"):
        if cand in names:
            import matplotlib
            matplotlib.rcParams["font.sans-serif"] = [cand, "DejaVu Sans"]
            matplotlib.rcParams["axes.unicode_minus"] = False
            return cand
    return None


def _clean(ax):
    ax.grid(alpha=0.25, linestyle="-", linewidth=0.6)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)


def plot_history(fig: Figure, hist: pd.DataFrame | None, pred_time, pred_value,
                 current_value: float | None, thr=(35, 75)):
    """近 24 小时实测曲线 + t+3 小时预测点。"""
    fig.clear()
    ax = fig.add_subplot(111)
    if hist is not None and len(hist) > 0:
        hist = hist.copy()
        hist["time"] = pd.to_datetime(hist["time"])
        # 统一时间类型，避免混合 string 与 Timestamp 触发分类轴
        pred_time = pd.Timestamp(pred_time)
        ax.plot(hist["time"], hist["pm2_5"], color=C_ACTUAL, lw=1.4,
                marker="o", ms=2.6, label="实测 PM2.5（逐小时）")
        ax.fill_between(hist["time"], 0, hist["pm2_5"], color=C_ACTUAL, alpha=0.06)
        anchor_t, anchor_v = hist["time"].iloc[-1], hist["pm2_5"].iloc[-1]
        ax.plot([anchor_t, pred_time], [anchor_v, pred_value], color=C_PRED, lw=1.2,
                ls="--", label="外推路径")
    else:
        anchor_t, anchor_v = pred_time - pd.Timedelta(hours=3), current_value
        if current_value is not None:
            ax.plot([anchor_t], [current_value], "o", color=C_ACTUAL, ms=7,
                    label="当前实测 PM2.5")
            ax.plot([anchor_t, pred_time], [current_value, pred_value], color=C_PRED,
                    lw=1.2, ls="--", label="外推路径")
    ax.plot([pred_time], [pred_value], "o", ms=9, color=C_PRED,
            label=f"预测 PM2.5（{pred_time:%m-%d %H:%M}）")
    ax.annotate(f"{pred_value:.1f} μg/m³", (pred_time, pred_value),
                textcoords="offset points", xytext=(8, 8), color=C_PRED, fontsize=9)
    for v in thr:
        ax.axhline(v, color=C_THR, lw=0.9, ls=":")
        ax.text(0.995, v + 1.2, f"{v} μg/m³（{'二级' if v == 75 else '一级'}标准限值）",
                transform=ax.get_yaxis_transform(), fontsize=7.5, color=C_THR, ha="right")
    ax.set_xlabel("时间（北京时间）")
    ax.set_ylabel("PM2.5 浓度（μg/m³）")
    ax.set_title("未来 3 小时 PM2.5 预测与近 24 小时实测", fontsize=10.5)
    ax.legend(fontsize=7.6, frameon=False, loc="upper left", ncol=3,
              handlelength=1.8, columnspacing=1.2)
    vals = [80.0, pred_value] + list(thr)
    if hist is not None and len(hist):
        vals += [float(np.nanmax(hist["pm2_5"]))]
    ax.set_ylim(0, max(vals) * 1.22)
    ax.margins(x=0.05)
    from matplotlib.dates import AutoDateLocator, ConciseDateFormatter
    ax.xaxis.set_major_locator(AutoDateLocator(minticks=4, maxticks=6))
    ax.xaxis.set_major_formatter(ConciseDateFormatter(ax.xaxis.get_major_locator()))
    _clean(ax)
    fig.tight_layout()


def plot_bars(fig: Figure, current_value: float | None, pred_value: float,
              thr=(35, 75)):
    """没有历史序列时的替代图：当前值与预测值对比，并标出标准限值。"""
    fig.clear()
    ax = fig.add_subplot(111)
    labels, vals, colors = [], [], []
    if current_value is not None:
        labels.append("当前实测"); vals.append(current_value); colors.append(C_ACTUAL)
    labels.append("t+3 小时预测"); vals.append(pred_value); colors.append(C_PRED)
    bars = ax.bar(labels, vals, color=colors, width=0.45)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 1.0, f"{v:.1f}", ha="center", fontsize=9)
    for v, name in zip(thr, ("一级标准", "二级标准")):
        ax.axhline(v, color=C_THR, lw=0.9, ls=":")
        ax.text(0.99, v + 1.2, f"{v} μg/m³（{name}限值）", ha="right", fontsize=7.5,
                color=C_THR, transform=ax.get_yaxis_transform())
    ax.set_ylabel("PM2.5 浓度（μg/m³）")
    ax.set_title("预测值与当前值对比", fontsize=10.5)
    ax.set_ylim(0, max(vals + [80]) * 1.18)
    _clean(ax)
    fig.tight_layout()


def plot_profile(fig: Figure, feats: dict, names: dict, units: dict,
                 mean: np.ndarray, std: np.ndarray, feature_order: list, top: int = 12,
                 exclude: set | None = None):
    """输入特征相对训练集分布的偏离（z 分数），用于发现异常录入。"""
    fig.clear()
    ax = fig.add_subplot(111)
    rows = []
    skip = exclude or set()
    for i, c in enumerate(feature_order):
        if c not in feats or c in skip:
            continue
        s = std[i] if std[i] > 1e-9 else 1.0
        z = (float(feats[c]) - float(mean[i])) / s
        rows.append((c, z))
    rows.sort(key=lambda t: -abs(t[1]))
    rows = rows[:top]
    rows.reverse()
    labels = [f"{names.get(c, c)}" for c, _ in rows]
    zs = [z for _, z in rows]
    colors = [C_WARN if abs(z) > 2 else C_PRED for z in zs]
    ax.barh(labels, zs, color=colors, height=0.62)
    ax.axvspan(-1, 1, color=C_OK, alpha=0.10)
    ax.axvline(0, color="#666", lw=0.8)
    for y, (c, z) in enumerate(rows):
        v = feats[c]
        ax.text(z + (0.06 if z >= 0 else -0.06), y, f"{v:g}{units.get(c, '')}",
                va="center", ha="left" if z >= 0 else "right", fontsize=7.5)
    ax.set_xlabel("相对训练集平均水平的偏离（以标准差为单位，绿色带为 ±1 倍）")
    ax.set_title("输入数据分布：偏离最大的 12 个特征", fontsize=10.5)
    lo = min(zs + [-1.0])
    hi = max(zs + [1.0])
    span = max(hi - lo, 1e-6)
    ax.set_xlim(lo - span * 0.35, hi + span * 0.30)
    _clean(ax)
    fig.tight_layout()


def plot_usage(fig: Figure, usage: dict, names: dict, top: int = 12):
    """模型在分裂节点里最常使用的特征（重要性近似）。"""
    fig.clear()
    ax = fig.add_subplot(111)
    rows = sorted(usage.items(), key=lambda t: -t[1])[:top][::-1]
    labels = [names.get(c, c) for c, _ in rows]
    vals = [v * 100 for _, v in rows]
    ax.barh(labels, vals, color=C_PRED, height=0.62)
    for y, v in enumerate(vals):
        ax.text(v + 0.2, y, f"{v:.1f}%", va="center", fontsize=7.5)
    ax.set_xlabel("被用作分裂条件的节点占比（%）")
    ax.set_title("模型依赖的特征", fontsize=10.5)
    _clean(ax)
    fig.tight_layout()


def plot_backtest(fig: Figure, y_true: np.ndarray, y_pred: np.ndarray, thr: float = 35):
    """内置回测集上的预测—实测散点。"""
    fig.clear()
    ax = fig.add_subplot(111)
    mae = float(np.mean(np.abs(y_pred - y_true)))
    r2 = 1 - float(np.sum((y_pred - y_true) ** 2)) / float(np.sum((y_true - y_true.mean()) ** 2))
    peak = y_true >= thr
    ax.scatter(y_true[~peak], y_pred[~peak], s=11, alpha=0.6, color=C_PRED,
               edgecolor="none", label="浓度 <35")
    ax.scatter(y_true[peak], y_pred[peak], s=16, alpha=0.85, color=C_WARN,
               edgecolor="none", label="浓度 ≥35（峰值段）")
    lim = [0, max(float(y_true.max()), float(y_pred.max())) + 4]
    ax.plot(lim, lim, "k--", lw=1, label="预测 = 实测")
    ax.set_xlim(lim)
    ax.set_ylim(lim)
    ax.set_xlabel("实测 PM2.5（μg/m³）")
    ax.set_ylabel("预测 PM2.5（μg/m³）")
    ax.set_title(f"回测集预测—实测对比（n={len(y_true)}，MAE {mae:.2f}，R² {r2:.3f}）",
                 fontsize=10.5)
    ax.legend(fontsize=8, frameon=False, loc="upper left")
    _clean(ax)
    fig.tight_layout()
    return mae, r2


def plot_grade_dist(fig: Figure, grades: list[str], order: list[str]):
    """批量预测结果的等级分布。"""
    fig.clear()
    ax = fig.add_subplot(111)
    counts = [grades.count(g) for g in order]
    colors = ["#27AE60", "#F1C40F", "#E67E22", "#C0392B", "#8E44AD", "#6C3483"]
    bars = ax.bar(order, counts, color=colors[:len(order)], width=0.55)
    for b, c in zip(bars, counts):
        if c:
            ax.text(b.get_x() + b.get_width() / 2, c + 0.3, str(c), ha="center", fontsize=9)
    ax.set_ylabel("样本数（条）")
    ax.set_xlabel("按预测浓度划分的等级")
    ax.set_title("批量预测结果的等级分布", fontsize=10.5)
    _clean(ax)
    fig.tight_layout()