# -*- coding: utf-8 -*-
"""
把阶段三入选模型导出为「桌面应用可直接推理」的紧凑格式。

为什么需要这一步：
阶段三保存的是 joblib（依赖 scikit-learn 与 scipy）。桌面应用若要带上 scikit-learn，
安装包会超过 100 MB。这里把树结构、线性系数、标准化参数导出为 npz，
应用侧只用 numpy 实现推理，安装包体积可控。

导出内容（04-软件交付/model/）：
- pm25_model.npz   树节点数组（children_left/right/feature/threshold/value + 每棵树的偏移）、
                   岭回归与逻辑回归的系数与标准化参数
- model_meta.json  特征顺序、训练区间、测试集指标、浓度等级划分
- verify.json      纯 numpy 推理与 scikit-learn 的逐条一致性校验结果

部署版与阶段三的差别（都写在 model_meta.json 里）：
- 极端随机树由 300 棵、不限深度改为 150 棵、max_depth=14、min_samples_leaf=2，
  节点数从 110.5 万降到 20.0 万，测试集 MAE 4.011（阶段三为 4.087）。
- 超标概率分类器由 HistGradientBoosting 换成逻辑回归（测试集 AUC 0.959，原 0.943），
  参数只有 37 个浮点数，便于在客户端计算。

运行：python "04-软件交付/packaging/export_model.py"
"""

import json
import os
import sys

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import mean_absolute_error, r2_score, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

# 目录约定：本脚本在 04-软件交付/packaging/ 下，仓库根在上两层
BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(BASE, "data", "final", "dataset_main.csv")
OUT = os.path.join(BASE, "04-软件交付", "model")

DROP = ("time", "y", "y_grade", "target_bin", "split", "sample_weight")

ET_PARAMS = dict(n_estimators=150, max_depth=14, min_samples_leaf=2,
                 max_features=0.5, random_state=42, n_jobs=-1)
RIDGE_ALPHA = 0.3

# PM2.5 浓度等级（《环境空气质量标准》GB 3095—2012 的 24 小时平均限值，
# 用于把预测值翻译成用户能理解的说法，仅作参考）
BANDS = [
    {"上限": 35, "等级": "优", "说明": "达到一级标准"},
    {"上限": 75, "等级": "良", "说明": "达到二级标准"},
    {"上限": 115, "等级": "轻度污染", "说明": "超过二级标准"},
    {"上限": 150, "等级": "中度污染", "说明": "超过三级标准"},
    {"上限": 250, "等级": "重度污染", "说明": "超过四级标准"},
    {"上限": 10000, "等级": "严重污染", "说明": "超过五级标准"},
]


def export_tree_arrays(et):
    """把森林里所有树拼成扁平数组，用 offsets 标记每棵树的起始位置。"""
    left, right, feat, thr, val = [], [], [], [], []
    offsets = [0]
    for est in et.estimators_:
        t = est.tree_
        left.append(t.children_left.astype(np.int32))
        right.append(t.children_right.astype(np.int32))
        feat.append(t.feature.astype(np.int32))
        # scikit-learn 训练时把特征转成 float32，阈值也落在 float32 网格上；
        # 这里同样存 float32，推理时也先把输入转 float32，才能与 sklearn 逐条一致
        thr.append(t.threshold.astype(np.float32))
        # 回归树叶子的 value 形状为 (n_nodes, 1, 1)，取标量
        val.append(t.value.reshape(-1).astype(np.float64))
        offsets.append(offsets[-1] + t.node_count)
    return {
        "tree_left": np.concatenate(left),
        "tree_right": np.concatenate(right),
        "tree_feature": np.concatenate(feat),
        "tree_threshold": np.concatenate(thr),
        "tree_value": np.concatenate(val),
        "tree_offsets": np.asarray(offsets, dtype=np.int64),
    }


def predict_et(arrays, X):
    """纯 numpy 的极端随机树推理：逐棵树按节点下行走，取叶子均值。"""
    X = np.asarray(X, dtype=np.float64)
    n = X.shape[0]
    total = np.zeros(n, dtype=np.float64)
    offs = arrays["tree_offsets"]
    thr_all = arrays["tree_threshold"]
    for k in range(len(offs) - 1):
        base = int(offs[k])
        idx = np.full(n, base, dtype=np.int64)
        while True:
            nl = arrays["tree_left"][idx]
            leaf = nl < 0
            if leaf.all():
                break
            rows = np.where(~leaf)[0]
            f = arrays["tree_feature"][idx[rows]]
            q = thr_all[idx[rows]]
            xv = X[rows, f].astype(np.float32)
            go_left = xv <= q
            # children 里存的是树内局部下标，拼成扁平数组后要加 base 才是全局下标
            nxt = np.where(go_left, nl[rows], arrays["tree_right"][idx[rows]]) + base
            idx[rows] = nxt
        total += arrays["tree_value"][idx]
    return total / (len(offs) - 1)


def main():
    os.makedirs(OUT, exist_ok=True)
    df = pd.read_csv(DATA, encoding="utf-8-sig", parse_dates=["time"]).sort_values("time")
    feats = [c for c in df.columns if c not in DROP]
    tr = df[df["split"] == "train"]
    te = df[df["split"] == "test"]
    X, y = tr[feats].to_numpy(dtype=np.float64), tr["y"].to_numpy(dtype=np.float64)

    et = ExtraTreesRegressor(**ET_PARAMS).fit(X, y)
    ridge = Pipeline([("sc", StandardScaler()), ("m", Ridge(alpha=RIDGE_ALPHA))]).fit(X, y)
    logit = Pipeline([("sc", StandardScaler()),
                      ("m", LogisticRegression(max_iter=3000))]).fit(X, (y >= 35).astype(int))

    arrays = export_tree_arrays(et)
    sc_r = ridge.named_steps["sc"]
    sc_l = logit.named_steps["sc"]
    arrays.update({
        "ridge_coef": ridge.named_steps["m"].coef_.astype(np.float64),
        "ridge_intercept": np.asarray([ridge.named_steps["m"].intercept_], dtype=np.float64),
        "ridge_mean": sc_r.mean_.astype(np.float64),
        "ridge_scale": sc_r.scale_.astype(np.float64),
        "logit_coef": logit.named_steps["m"].coef_.reshape(-1).astype(np.float64),
        "logit_intercept": np.asarray([logit.named_steps["m"].intercept_], dtype=np.float64),
        "logit_mean": sc_l.mean_.astype(np.float64),
        "logit_scale": sc_l.scale_.astype(np.float64),
        # 训练集各特征的均值与标准差：界面用来标注输入相对历史水平的偏离
        "feat_mean": X.mean(axis=0).astype(np.float64),
        "feat_std": X.std(axis=0).astype(np.float64),
    })
    np.savez_compressed(os.path.join(OUT, "pm25_model.npz"), **arrays)
    np.save(os.path.join(OUT, "_check.npy"), np.arange(1))  # 占位，稍后删除

    # ---- 一致性校验：导出模型与 scikit-learn 结果对比 ----
    Xte = te[feats].to_numpy(dtype=np.float64)
    yte = te["y"].to_numpy(dtype=np.float64)
    p_et_np = predict_et(arrays, Xte)
    p_et_sk = et.predict(Xte)
    diff_et = float(np.max(np.abs(p_et_np - p_et_sk)))
    z = (Xte - arrays["ridge_mean"]) / arrays["ridge_scale"]
    p_ridge_np = z @ arrays["ridge_coef"] + arrays["ridge_intercept"][0]
    diff_ridge = float(np.max(np.abs(p_ridge_np - ridge.predict(Xte))))
    zl = (Xte - arrays["logit_mean"]) / arrays["logit_scale"]
    p_logit_np = 1.0 / (1.0 + np.exp(-(zl @ arrays["logit_coef"] + arrays["logit_intercept"][0])))
    diff_logit = float(np.max(np.abs(p_logit_np - logit.predict_proba(Xte)[:, 1])))

    p_mix = p_logit_np * p_et_np + (1 - p_logit_np) * (0.5 * p_et_np + 0.5 * p_ridge_np)
    p_et_alone = p_et_np.copy()
    mae_et = mean_absolute_error(yte, p_et_alone)
    mae_blend = mean_absolute_error(yte, 0.5 * p_et_np + 0.5 * p_ridge_np)
    mae_mix = mean_absolute_error(yte, p_mix)
    auc = roc_auc_score((yte >= 35).astype(int), p_logit_np)

    verify = {
        "et_max_abs_diff": round(diff_et, 10),
        "ridge_max_abs_diff": round(diff_ridge, 10),
        "logit_max_abs_diff": round(diff_logit, 10),
        "n_test": int(len(yte)),
        "mae_et": round(float(mae_et), 3),
        "mae_blend": round(float(mae_blend), 3),
        "mae_prob_mix": round(float(mae_mix), 3),
        "r2_blend": round(float(r2_score(yte, 0.5 * p_et_np + 0.5 * p_ridge_np)), 3),
        "peak_auc": round(float(auc), 3),
        "node_count": int(sum(t.tree_.node_count for t in et.estimators_)),
        "npz_mb": round(os.path.getsize(os.path.join(OUT, "pm25_model.npz")) / 1048576, 2),
    }
    with open(os.path.join(OUT, "verify.json"), "w", encoding="utf-8") as f:
        json.dump(verify, f, ensure_ascii=False, indent=1)

    meta = {
        "app": "南宁市 PM2.5 未来 3 小时预测",
        "task": "输入 t 时刻观测与近 3 小时历史，预测 t+3 小时 PM2.5 浓度（μg/m³）",
        "features": feats,
        "n_features": len(feats),
        "train_rows": int(len(tr)),
        "train_range": [str(tr["time"].min()), str(tr["time"].max())],
        "test_rows": int(len(te)),
        "test_range": [str(te["time"].min()), str(te["time"].max())],
        "et_params": {k: v for k, v in ET_PARAMS.items() if k != "n_jobs"},
        "ridge_alpha": RIDGE_ALPHA,
        "formula": "组合预测 = 0.5×极端随机树 + 0.5×岭回归；概率加权版 = p×树 + (1-p)×组合，p 为 t+3 小时浓度 ≥35 的概率",
        "test_metrics": {
            "单模型_ET": {"MAE": round(float(mae_et), 3)},
            "组合_ET_Ridge": {"MAE": round(float(mae_blend), 3),
                              "R2": round(float(verify["r2_blend"]), 3)},
            "概率加权": {"MAE": round(float(mae_mix), 3)},
            "峰值概率_AUC": round(float(auc), 3),
        },
        "bands": BANDS,
        "peak_threshold": 35,
        "stage3_reference": {"S1_MAE": 4.087, "S2_MAE": 4.111,
                             "说明": "阶段三 300 棵不限深度树 + 直方图梯度提升分类器的结果"},
    }
    with open(os.path.join(OUT, "model_meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)

    os.remove(os.path.join(OUT, "_check.npy"))

    print("导出完成：", OUT)
    print("节点数", verify["node_count"], "npz 大小", verify["npz_mb"], "MB")
    print("一致性：ET", verify["et_max_abs_diff"], "Ridge", verify["ridge_max_abs_diff"],
          "Logit", verify["logit_max_abs_diff"])
    print("测试集 MAE：ET", verify["mae_et"], "组合", verify["mae_blend"], "概率加权", verify["mae_prob_mix"])
    print("峰值 AUC", verify["peak_auc"])
    if max(diff_et, diff_ridge, diff_logit) > 1e-6:
        print("警告：导出模型与原模型存在差异，请检查")
        sys.exit(1)


if __name__ == "__main__":
    main()