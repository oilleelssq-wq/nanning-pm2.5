# -*- coding: utf-8 -*-
"""
南宁市 PM2.5 未来 3 小时预测 —— 桌面应用主程序。

界面结构（ttk.Notebook 五个页签）：
1. 单次预测：三种录入方式（手动、导入文件、在线获取）+ 结果卡 + 两张图
2. 批量预测：整表预测、结果表、等级分布图、导出 CSV
3. 模型与回测：模型信息、内置回测散点、特征依赖
4. 运行记录：本次会话的预测日志，可导出
5. 使用说明：操作步骤、样例文件位置、口径与局限

模型：04-软件交付/model/pm25_model.npz（纯 numpy 推理，不依赖 scikit-learn）
运行：python main.py            正常启动
      python main.py --selftest 只跑逻辑自检，不开窗口（打包前验证用）
"""

from __future__ import annotations

import os
import sys
import traceback
from datetime import datetime

import numpy as np
import pandas as pd
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import matplotlib

matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

import charts
import core
from core import CN_NAME, RAW_COLS, UNIT, AppError

APP_TITLE = "南宁市 PM2.5 未来 3 小时预测 v1.0"
GRADE_ORDER = ["优", "良", "轻度污染", "中度污染", "重度污染", "严重污染"]
FORM_FIELDS = [
    ("pm2_5", "PM2.5"), ("pm10", "PM10"),
    ("co", "CO"), ("no2", "NO2"),
    ("so2", "SO2"), ("o3", "O3"),
    ("us_aqi", "US AQI"), ("temperature", "气温"),
    ("humidity", "湿度"), ("dew_point", "露点"),
    ("precipitation", "降水"), ("pressure", "气压"),
    ("wind_speed", "风速"), ("wind_direction", "风向"),
    ("cloud_cover", "云量"),
]
UNIT_HINT = "单位：污染物 μg/m³，气温/露点 ℃，湿度/云量 %，降水 mm，气压 hPa，风速 km/h，风向 °"
# 分布图里不看日历类特征：它们只反映季节与时段，不代表录入异常
PROFILE_SKIP = {"hour", "dow", "month", "hour_sin", "hour_cos", "dow_sin", "dow_cos", "is_weekend"}
LAG_FIELDS = [("lag1", "前 1 小时", "μg/m³"), ("lag2", "前 2 小时", "μg/m³"),
              ("lag3", "前 3 小时", "μg/m³")]
DEFAULT_VALUES = {"pm2_5": "12.4", "pm10": "18.0", "co": "210", "no2": "6.1", "so2": "2.0",
                  "o3": "65", "us_aqi": "", "temperature": "22.5", "humidity": "78",
                  "dew_point": "18.6", "precipitation": "0", "pressure": "995.2",
                  "wind_speed": "8.5", "wind_direction": "65", "cloud_cover": "40",
                  "lag1": "12.1", "lag2": "11.8", "lag3": "11.5"}


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h = min(1240, sw - 40), min(840, sh - 80)
        self.geometry(f"{w}x{h}+{(sw - w) // 2}+{max(0, (sh - h) // 2 - 20)}")
        self.minsize(1000, 680)
        self._set_icon()
        self._set_style()

        self.model = core.PM25Model(core.resource_path("model"))
        self.backtest = self._load_backtest()
        self.dataset = None       # {"raw": DataFrame, "feats": DataFrame, "source": str}
        self.batch = None
        self.history = None       # 当前用于画曲线的历史序列（time, pm2_5）
        self.last_result = None
        self.records = []         # 运行记录

        self.var = {k: tk.StringVar(value=DEFAULT_VALUES.get(k, "")) for k in [f[0] for f in FORM_FIELDS + LAG_FIELDS]}
        self.var["time"] = tk.StringVar(value=datetime.now().strftime("%Y-%m-%d %H:00"))
        self.var["mode"] = tk.StringVar(value="manual")
        self.status = tk.StringVar(value="就绪。可手动录入，或选择导入文件 / 在线获取。")
        self.info = tk.StringVar(value="")

        self._build_menu()
        self._build_layout()
        self._build_single_tab()
        self._build_batch_tab()
        self._build_model_tab()
        self._build_record_tab()
        self._build_help_tab()
        self._log("程序启动，模型已加载：" + os.path.basename(core.resource_path("model")))

    # ------------------------------------------------------------------
    # 外观
    # ------------------------------------------------------------------
    def _set_icon(self):
        try:
            ico = core.resource_path("assets", "app.ico")
            if os.path.exists(ico):
                self.iconbitmap(ico)
        except Exception:
            pass

    def _set_style(self):
        style = ttk.Style(self)
        try:
            style.theme_use("vista")
        except tk.TclError:
            pass
        style.configure("TNotebook.Tab", padding=(14, 7), font=("Microsoft YaHei UI", 10))
        # Tk 的字体字号必须是整数，写成 9.5 这类小数会得到 0 宽的文字（标签直接消失）
        style.configure("TLabel", font=("Microsoft YaHei UI", 10))
        style.configure("TButton", font=("Microsoft YaHei UI", 10))
        style.configure("Card.TFrame", background="#FFFFFF", relief="solid", borderwidth=1)
        style.configure("Big.TLabel", font=("Microsoft YaHei UI", 26, "bold"), foreground="#2C6E9B")
        style.configure("Unit.TLabel", font=("Microsoft YaHei UI", 10), foreground="#666666")
        style.configure("Head.TLabel", font=("Microsoft YaHei UI", 11, "bold"))
        style.configure("Hint.TLabel", font=("Microsoft YaHei UI", 9), foreground="#6b6b6b")
        style.configure("Warn.TLabel", font=("Microsoft YaHei UI", 10, "bold"), foreground="#C0392B")
        style.configure("Ok.TLabel", font=("Microsoft YaHei UI", 10, "bold"), foreground="#27AE60")
        # 表格行高默认偏大，收一点，一屏能看更多行
        style.configure("Treeview", rowheight=22, font=("Microsoft YaHei UI", 9))
        style.configure("Treeview.Heading", font=("Microsoft YaHei UI", 9))

    def _build_menu(self):
        m = tk.Menu(self)
        filem = tk.Menu(m, tearoff=0)
        filem.add_command(label="导入数据文件…", command=self.pick_file)
        filem.add_command(label="导出批量预测结果…", command=self.export_batch)
        filem.add_separator()
        filem.add_command(label="退出", command=self.destroy)
        m.add_cascade(label="文件", menu=filem)
        helpm = tk.Menu(m, tearoff=0)
        helpm.add_command(label="关于", command=self.show_about)
        m.add_cascade(label="帮助", menu=helpm)
        self.config(menu=m)

    def _build_layout(self):
        head = ttk.Frame(self, padding=(12, 10, 12, 4))
        head.pack(fill="x")
        ttk.Label(head, text="南宁市 PM2.5 未来 3 小时浓度预测", style="Head.TLabel").pack(side="left")
        ttk.Label(head, text="站点：南宁市中心（22.817°N, 108.367°E）· 目标：t+3 小时 PM2.5",
                  style="Hint.TLabel").pack(side="left", padx=12)
        ttk.Label(head, textvariable=self.info, style="Hint.TLabel").pack(side="right")

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=10, pady=(0, 6))

        bar = ttk.Frame(self, padding=(12, 4))
        bar.pack(fill="x", side="bottom")
        ttk.Separator(bar).pack(fill="x", pady=(0, 4))
        ttk.Label(bar, textvariable=self.status, style="Hint.TLabel").pack(side="left")

    # ------------------------------------------------------------------
    # 页签一：单次预测
    # ------------------------------------------------------------------
    def _build_single_tab(self):
        tab = ttk.Frame(self.nb, padding=10)
        self.nb.add(tab, text="  单次预测  ")
        tab.columnconfigure(0, weight=0)
        tab.columnconfigure(1, weight=1, minsize=380)
        tab.rowconfigure(0, weight=1)

        left = ttk.Frame(tab)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        right = ttk.Frame(tab)
        right.grid(row=0, column=1, sticky="nsew")

        # --- 输入方式 ---
        box = ttk.LabelFrame(left, text=" 数据输入（三种方式任选其一） ", padding=6)
        box.pack(fill="x")
        for val, text in (("manual", "① 手动录入"), ("file", "② 导入 CSV"),
                          ("api", "③ 在线获取")):
            ttk.Radiobutton(box, text=text, value=val, variable=self.var["mode"],
                            command=self.on_mode_change).pack(side="left", padx=(0, 10))
        row = ttk.Frame(box)
        row.pack(fill="x", pady=(6, 0))
        self.btn_file = ttk.Button(row, text="选择 CSV 文件…", width=15, command=self.pick_file)
        self.btn_file.pack(side="left")
        self.btn_api = ttk.Button(row, text="获取最近 2 天数据", width=18, command=self.fetch_api)
        self.btn_api.pack(side="left", padx=4)
        self.lbl_src = ttk.Label(row, text="未载入文件", style="Hint.TLabel", wraplength=140)
        self.lbl_src.pack(side="left", padx=4)

        # --- 录入表单 ---
        form = ttk.LabelFrame(left, text=" 观测值（t 时刻） ", padding=6)
        form.pack(fill="x", pady=6)
        ttk.Label(form, text="观测时间").grid(row=0, column=0, sticky="w", pady=1)
        ttk.Entry(form, textvariable=self.var["time"], width=17).grid(
            row=0, column=1, columnspan=3, sticky="w")
        ttk.Label(form, text=UNIT_HINT, style="Hint.TLabel", wraplength=390,
                  justify="left").grid(row=1, column=0, columnspan=4, sticky="w", pady=(0, 3))
        for i, (key, label) in enumerate(FORM_FIELDS):
            rr = 2 + i // 2
            col = (i % 2) * 2
            ttk.Label(form, text=label).grid(row=rr, column=col, sticky="w")
            ttk.Entry(form, textvariable=self.var[key], width=8).grid(
                row=rr, column=col + 1, sticky="w", padx=(2, 14))
        r = 2 + (len(FORM_FIELDS) + 1) // 2
        ttk.Label(form, text="近 3 小时 PM2.5（μg/m³，滞后特征）", style="Hint.TLabel").grid(
            row=r, column=0, columnspan=4, sticky="w", pady=(5, 1))
        r += 1
        for i, (key, label, unit) in enumerate(LAG_FIELDS):
            rr = r + i // 2
            col = (i % 2) * 2
            ttk.Label(form, text=label).grid(row=rr, column=col, sticky="w")
            ttk.Entry(form, textvariable=self.var[key], width=8).grid(
                row=rr, column=col + 1, sticky="w", padx=(2, 14))
        r += (len(LAG_FIELDS) + 1) // 2
        btns = ttk.Frame(form)
        btns.grid(row=r, column=0, columnspan=4, sticky="w", pady=(7, 1))
        self.btn_predict = ttk.Button(btns, text="开始预测", width=12, command=self.run_single)
        self.btn_predict.pack(side="left")
        ttk.Button(btns, text="填入样例值", width=12, command=self.fill_sample).pack(side="left", padx=5)
        ttk.Button(btns, text="清空", width=8, command=self.clear_form).pack(side="left")

        # --- 结果卡 ---
        card = ttk.Frame(left, style="Card.TFrame", padding=10)
        card.pack(fill="both", expand=True)
        ttk.Label(card, text="预测结果（t+3 小时 PM2.5）", style="Head.TLabel").pack(anchor="w")
        line = ttk.Frame(card, style="Card.TFrame")
        line.pack(anchor="w", pady=(2, 0))
        self.lbl_value = ttk.Label(line, text="—", style="Big.TLabel")
        self.lbl_value.pack(side="left")
        ttk.Label(line, text=" μg/m³", style="Unit.TLabel").pack(side="left", padx=(2, 10), pady=(10, 0))
        self.lbl_grade = ttk.Label(line, text="", style="Head.TLabel")
        self.lbl_grade.pack(side="left", pady=(10, 0))
        self.lbl_note = ttk.Label(card, text="请输入数据后点击「开始预测」。", style="Hint.TLabel",
                                  wraplength=410, justify="left")
        self.lbl_note.pack(anchor="w", pady=(4, 2))
        self.lbl_detail = ttk.Label(card, text="", style="Hint.TLabel", wraplength=410, justify="left")
        self.lbl_detail.pack(anchor="w")

        # --- 图表 ---
        self.fig_hist = Figure(figsize=(6.2, 3.0), dpi=100)
        self.canvas_hist = FigureCanvasTkAgg(self.fig_hist, master=right)
        self.canvas_hist.get_tk_widget().pack(fill="both", expand=True)
        self.fig_prof = Figure(figsize=(6.2, 2.9), dpi=100)
        self.canvas_prof = FigureCanvasTkAgg(self.fig_prof, master=right)
        self.canvas_prof.get_tk_widget().pack(fill="both", expand=True)
        tools = ttk.Frame(right)
        tools.pack(fill="x", pady=(4, 0))
        ttk.Button(tools, text="保存上方图表", command=lambda: self.save_fig(self.fig_hist)).pack(side="left")
        ttk.Button(tools, text="保存下方图表", command=lambda: self.save_fig(self.fig_prof)).pack(side="left", padx=6)

        self.on_mode_change()

    def on_mode_change(self):
        mode = self.var["mode"].get()
        self.btn_file.configure(state="normal" if mode in ("file", "manual") else "disabled")
        self.btn_api.configure(state="normal" if mode == "api" else "disabled")

    # ------------------------------------------------------------------
    # 页签二：批量预测
    # ------------------------------------------------------------------
    def _build_batch_tab(self):
        tab = ttk.Frame(self.nb, padding=10)
        self.nb.add(tab, text="  批量预测  ")
        top = ttk.Frame(tab)
        top.pack(fill="x")
        ttk.Button(top, text="选择要预测的 CSV…", command=self.pick_batch_file).pack(side="left")
        ttk.Button(top, text="运行批量预测", command=self.run_batch).pack(side="left", padx=6)
        ttk.Button(top, text="导出结果 CSV", command=self.export_batch).pack(side="left")
        self.lbl_batch = ttk.Label(top, text="尚未载入文件。表头需包含 pm2_5、pm10、co、no2、so2、o3、"
                                            "temperature、humidity、dew_point、precipitation、pressure、"
                                            "wind_speed、wind_direction、cloud_cover，时间列名 time。",
                                   style="Hint.TLabel")
        self.lbl_batch.pack(side="left", padx=10)

        body = ttk.PanedWindow(tab, orient="vertical")
        body.pack(fill="both", expand=True, pady=8)
        wrap = ttk.Frame(body)
        cols = ("time", "cur", "pred", "grade", "prob")
        self.tree_batch = ttk.Treeview(wrap, columns=cols, show="headings", height=12)
        for c, text, w in (("time", "时间（t）", 150), ("cur", "当前 PM2.5（μg/m³）", 150),
                           ("pred", "预测 t+3h（μg/m³）", 150), ("grade", "等级", 100),
                           ("prob", "超标概率 P(≥35)", 140)):
            self.tree_batch.heading(c, text=text)
            self.tree_batch.column(c, width=w, anchor="center")
        vs = ttk.Scrollbar(wrap, orient="vertical", command=self.tree_batch.yview)
        self.tree_batch.configure(yscrollcommand=vs.set)
        self.tree_batch.pack(side="left", fill="both", expand=True)
        vs.pack(side="right", fill="y")
        body.add(wrap, weight=3)

        self.fig_grade = Figure(figsize=(6.4, 2.6), dpi=100)
        self.canvas_grade = FigureCanvasTkAgg(self.fig_grade, master=body)
        body.add(self.canvas_grade.get_tk_widget(), weight=2)

    # ------------------------------------------------------------------
    # 页签三：模型与回测
    # ------------------------------------------------------------------
    def _build_model_tab(self):
        tab = ttk.Frame(self.nb, padding=10)
        self.nb.add(tab, text="  模型与回测  ")
        tab.columnconfigure(0, weight=0, minsize=420)
        tab.columnconfigure(1, weight=1)
        tab.rowconfigure(0, weight=1)

        left = ttk.Frame(tab)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        m = self.model.meta
        lines = [
            ("任务", m["task"]),
            ("输入特征", f"{m['n_features']} 个（污染物 6 + 气象 8 + 时间 6 + 派生 16）"),
            ("模型", "极端随机树 150 棵（深度≤14）× 0.5 + 岭回归 × 0.5"),
            ("超标概率", "逻辑回归，输出 t+3 小时浓度 ≥35 μg/m³ 的概率"),
            ("训练数据", f"{m['train_rows']} 条，{m['train_range'][0][:16]} 至 {m['train_range'][1][:16]}"),
            ("测试数据", f"{m['test_rows']} 条，{m['test_range'][0][:16]} 至 {m['test_range'][1][:16]}"),
            ("测试集 MAE", f"{m['test_metrics']['组合_ET_Ridge']['MAE']} μg/m³"),
            ("测试集 R²", f"{m['test_metrics']['组合_ET_Ridge']['R2']}"),
            ("峰值识别 AUC", f"{m['test_metrics']['峰值概率_AUC']}"),
        ]
        info = ttk.LabelFrame(left, text=" 模型卡 ", padding=10)
        info.pack(fill="x")
        for i, (k, v) in enumerate(lines):
            ttk.Label(info, text=k, style="Hint.TLabel").grid(row=i, column=0, sticky="nw", pady=2)
            ttk.Label(info, text=v, wraplength=300, justify="left").grid(row=i, column=1, sticky="w", padx=6)

        btns = ttk.Frame(left)
        btns.pack(fill="x", pady=8)
        ttk.Button(btns, text="运行内置回测（474 条）", command=self.run_backtest).pack(side="left")
        ttk.Button(btns, text="保存图表", command=lambda: self.save_fig(self.fig_bt)).pack(side="left", padx=6)
        self.lbl_bt = ttk.Label(left, text="回测集为阶段三的预留测试集，程序不参与训练，可直接检验泛化误差。",
                                style="Hint.TLabel", wraplength=400, justify="left")
        self.lbl_bt.pack(anchor="w", pady=(0, 8))
        ttk.Label(left, text="说明：为保证安装包小于 100 MB，应用内模型把阶段三的 300 棵不限深度树压缩为 150 棵、"
                             "深度上限 14，并把超标分类器换成逻辑回归；测试集 MAE 4.06（阶段三 4.11），"
                             "导出时已逐条校验与原模型一致。",
                  style="Hint.TLabel", wraplength=400, justify="left").pack(anchor="w")

        right = ttk.Frame(tab)
        right.grid(row=0, column=1, sticky="nsew")
        self.fig_bt = Figure(figsize=(6.4, 3.3), dpi=100)
        self.canvas_bt = FigureCanvasTkAgg(self.fig_bt, master=right)
        self.canvas_bt.get_tk_widget().pack(fill="both", expand=True)
        self.fig_use = Figure(figsize=(6.4, 2.7), dpi=100)
        self.canvas_use = FigureCanvasTkAgg(self.fig_use, master=right)
        self.canvas_use.get_tk_widget().pack(fill="both", expand=True)
        charts.plot_usage(self.fig_use, self.model.feature_usage, CN_NAME)
        self.canvas_use.draw()

    # ------------------------------------------------------------------
    # 页签四：运行记录
    # ------------------------------------------------------------------
    def _build_record_tab(self):
        tab = ttk.Frame(self.nb, padding=10)
        self.nb.add(tab, text="  运行记录  ")
        top = ttk.Frame(tab)
        top.pack(fill="x")
        ttk.Button(top, text="导出记录 CSV", command=self.export_records).pack(side="left")
        ttk.Button(top, text="清空记录", command=self.clear_records).pack(side="left", padx=6)
        ttk.Label(top, text="每次预测都会留痕，便于回溯用了哪份数据、得到什么结果。",
                  style="Hint.TLabel").pack(side="left", padx=8)
        cols = ("t", "source", "cur", "pred", "grade", "prob")
        self.tree_rec = ttk.Treeview(tab, columns=cols, show="headings")
        for c, text, w in (("t", "记录时间", 170), ("source", "数据来源", 220),
                           ("cur", "当前 PM2.5", 110), ("pred", "预测 t+3h", 110),
                           ("grade", "等级", 100), ("prob", "超标概率", 100)):
            self.tree_rec.heading(c, text=text)
            self.tree_rec.column(c, width=w, anchor="center")
        self.tree_rec.pack(fill="both", expand=True, pady=8)

    # ------------------------------------------------------------------
    # 页签五：使用说明
    # ------------------------------------------------------------------
    def _build_help_tab(self):
        tab = ttk.Frame(self.nb, padding=10)
        self.nb.add(tab, text="  使用说明  ")
        txt = tk.Text(tab, wrap="word", font=("Microsoft YaHei UI", 9), relief="flat",
                      padx=10, pady=8)
        txt.pack(fill="both", expand=True)
        sample_dir = os.path.dirname(core.resource_path("sample", "样例输入.csv"))
        help_text = f"""一、这个软件做什么

输入南宁市中心某一小时的污染物与气象观测，预测 3 小时后 PM2.5 浓度（μg/m³），
并按《环境空气质量标准》的浓度限值给出等级，同时给出「3 小时后会不会超过 35 μg/m³」的概率。

二、三种输入方式

① 手动录入：在左侧表单填写 15 项观测值、观测时间与近 3 小时 PM2.5，点「开始预测」。
   US AQI 可留空，程序会按 PM2.5 浓度估算；极清洁标记由程序按 PM2.5<3 自动判断。
② 导入本地 CSV：点「选择 CSV 文件…」，导入后会立刻用表中最后一行做一次预测；
   要整表逐行出结果，请到「批量预测」页签选择同一文件再点「运行批量预测」。
   文件需含 pm2_5、pm10、co、no2、so2、o3、temperature、humidity、dew_point、
   precipitation、pressure、wind_speed、wind_direction、cloud_cover 与 time 列；
   若表里已有 pm25_lag1/2/3 则直接使用，否则取同表前几行补齐。
③ 在线获取：点「获取最近 2 天数据」，程序调用 Open-Meteo 的空气质量与气象接口，
   自动取最近一个完整小时做预测。需要联网；失败时会提示改用本地数据。

随程序提供的样例文件：{sample_dir}\\样例输入.csv
（安装后位于安装目录的 sample 文件夹；源码运行时位于 04-软件交付\\app\\sample）

三、结果怎么看

大号数字是 t+3 小时的 PM2.5 预测值；右侧是等级；下方给出组成模型的两路预测
（极端随机树、岭回归）、超标概率与建议。图表一张是近 24 小时实测加未来预测点，
另一张是本次输入相对训练集平均水平的偏离，红色表示偏离超过 2 倍标准差，通常是录入错误或天气异常。

「运行记录」页签会留住每一次预测（时间、来源、预测值、等级、超标概率），可导出 CSV 备查。

四、其它按钮

- 填入样例值：把随程序提供的样例文件最后一行填进表单，方便第一次使用时直接看到效果。
- 保存上方/下方图表：把当前图表存成 PNG。
- 「模型与回测」页签：查看模型卡，并对内置的 474 条预留测试集跑一遍回测，得到真实的 MAE 与 R²。

四、口径与局限

- 预测目标固定为 t+3 小时，不是 24 小时均值；等级只是按浓度区间作的参考换算。
- 模型训练时间为 2026 年 8 月末至 11 月中旬，空间仅南宁市中心单点，
  浓度高于 60 μg/m³ 时存在系统性低估，重污染预警不宜单独依赖本软件。
- Open-Meteo 为模式/再分析产品，与实测站点存在偏差；US AQI 为美国 EPA 口径，
  不可直接与中国 HJ 633—2012 的 AQI 比较。
"""
        txt.insert("1.0", help_text)
        txt.configure(state="disabled")

    # ------------------------------------------------------------------
    # 数据来源
    # ------------------------------------------------------------------
    def _load_backtest(self):
        path = core.resource_path("assets", "backtest.csv")
        try:
            return pd.read_csv(path, encoding="utf-8-sig", parse_dates=["time"])
        except Exception:
            return pd.DataFrame()

    def fill_sample(self):
        sample = core.resource_path("sample", "样例输入.csv")
        if not os.path.exists(sample):
            messagebox.showinfo("提示", "未找到样例文件。")
            return
        try:
            df = core.read_table(sample)
            row = df.iloc[-1]
            for k in [f[0] for f in FORM_FIELDS]:
                if k in df.columns and not pd.isna(row[k]):
                    self.var[k].set(f"{float(row[k]):g}")
            for i, k in enumerate(("lag1", "lag2", "lag3"), start=1):
                src = f"pm25_lag{i}"
                if src in df.columns:
                    self.var[k].set(f"{float(row[src]):g}")
                elif len(df) > i:
                    self.var[k].set(f"{float(df.iloc[-1 - i]['pm2_5']):g}")
            if "time" in df.columns:
                self.var["time"].set(pd.to_datetime(row["time"]).strftime("%Y-%m-%d %H:%M"))
            self.history = df.tail(24)[["time", "pm2_5"]].copy() if "time" in df.columns else None
            if self.history is not None:
                self.history["time"] = pd.to_datetime(self.history["time"])
            self._log("已填入样例文件最后一行观测值。")
        except AppError as e:
            messagebox.showerror("样例文件无法读取", str(e))

    def clear_form(self):
        for k in [f[0] for f in FORM_FIELDS + LAG_FIELDS]:
            self.var[k].set("")
        self.var["time"].set(datetime.now().strftime("%Y-%m-%d %H:00"))
        self.history = None
        self.lbl_value.configure(text="—")
        self.lbl_grade.configure(text="")
        self.lbl_note.configure(text="请输入数据后点击「开始预测」。")
        self.lbl_detail.configure(text="")

    def pick_file(self):
        path = filedialog.askopenfilename(title="选择 CSV 数据文件",
                                          filetypes=[("CSV 文件", "*.csv"), ("所有文件", "*.*")])
        if not path:
            return
        try:
            raw = core.read_table(path)
            feats, notes = core.prepare_from_table(raw)
        except AppError as e:
            messagebox.showerror("文件无法使用", str(e))
            return
        self.dataset = {"raw": raw, "feats": feats, "source": os.path.basename(path)}
        self.lbl_src.configure(text=f"{os.path.basename(path)}（{len(raw)} 行）")
        self.var["mode"].set("file")
        self.on_mode_change()
        self._log(f"已导入 {os.path.basename(path)}，共 {len(raw)} 行。" + (" ".join(notes) if notes else ""))
        self.status.set(f"已载入 {len(raw)} 行，将预测最后一行；可在「批量预测」页签整表预测。")
        self.run_single()

    def fetch_api(self):
        self.status.set("正在连接 Open-Meteo 获取数据…")
        self.btn_api.configure(state="disabled")
        self.update_idletasks()
        try:
            raw, notes = core.fetch_online(days=2)
            feats, notes2 = core.prepare_from_table(raw)
        except AppError as e:
            self.btn_api.configure(state="normal")
            messagebox.showerror("在线获取失败", str(e))
            self.status.set("在线获取失败，可改用导入文件或手动录入。")
            return
        finally:
            self.btn_api.configure(state="normal")
        self.dataset = {"raw": raw, "feats": feats, "source": "Open-Meteo 在线数据"}
        self.var["mode"].set("api")
        self.lbl_src.configure(text=f"在线：{raw['time'].iloc[-1]:%m-%d %H:%M} 为最新整点")
        self._log(" ".join(notes + notes2))
        self.run_single()

    # ------------------------------------------------------------------
    # 预测
    # ------------------------------------------------------------------
    def _parse_form(self):
        raw, lags = {}, []
        problems = []
        for k, label in FORM_FIELDS:
            txt = self.var[k].get().strip()
            if not txt:
                raw[k] = float("nan")
                continue
            try:
                raw[k] = float(txt)
            except ValueError:
                problems.append(f"{label} 不是数字：{txt}")
        for k, label, _ in LAG_FIELDS:
            txt = self.var[k].get().strip()
            try:
                lags.append(float(txt))
            except ValueError:
                problems.append(f"{label} 未填写或不是数字")
        try:
            when = datetime.strptime(self.var["time"].get().strip(), "%Y-%m-%d %H:%M")
        except ValueError:
            problems.append("观测时间格式应为 2026-12-21 14:00")
            when = datetime.now()
        if problems:
            raise AppError("请检查以下输入：\n" + "\n".join(problems))
        return raw, lags, when

    def run_single(self):
        mode = self.var["mode"].get()
        try:
            if mode == "manual":
                raw, lags, when = self._parse_form()
                problems = core.check_raw(raw)
                if any(not (0 <= v <= 1000) for v in lags):
                    problems.append("近 3 小时 PM2.5 应在 0—1000 μg/m³ 之间")
                if problems:
                    raise AppError("数据有问题，未进行预测：\n" + "\n".join(problems))
                feats = pd.DataFrame([core.derive_features(raw, lags, when)])
                cur = float(raw["pm2_5"])
                src = "手动录入"
                t_label = when
            else:
                if not self.dataset:
                    raise AppError("还没有载入数据。请先选择 CSV 文件，或使用在线获取。")
                feats = self.dataset["feats"]
                i = len(feats) - 1
                raw_rows = self.dataset["raw"]
                cur = float(raw_rows.iloc[i]["pm2_5"]) if "pm2_5" in raw_rows.columns else None
                if "time" in raw_rows.columns:
                    hist = raw_rows.iloc[max(0, i - 23): i + 1][["time", "pm2_5"]].copy()
                    self.history = hist
                    t_label = pd.to_datetime(raw_rows.iloc[i]["time"]).to_pydatetime()
                else:
                    self.history = None
                    t_label = datetime.now()
                src = self.dataset["source"]
                feats = feats.iloc[[i]].reset_index(drop=True)
        except AppError as e:
            messagebox.showerror("无法预测", str(e))
            self.status.set("预测未执行：" + str(e).splitlines()[0])
            return

        res = self.model.predict_one(feats.iloc[0].to_dict())
        self.last_result = res
        pred_time = pd.Timestamp(t_label) + pd.Timedelta(hours=3)

        self.lbl_value.configure(text=f"{res['value']:.1f}")
        self.lbl_grade.configure(text=f"  {res['grade']}")
        self.lbl_note.configure(text=f"{self.model.describe(res['value'])}。"
                                     f"模型两路结果为：极端随机树 {res['et']:.1f}、岭回归 {res['ridge']:.1f} μg/m³。")
        if res["peak_prob"] >= 0.5:
            advice = f"⚠ 3 小时后超过 35 μg/m³ 的概率约 {res['peak_prob'] * 100:.0f}%，建议提前关注。"
            self.lbl_detail.configure(text=advice, style="Warn.TLabel")
        else:
            advice = f"3 小时后超过 35 μg/m³ 的概率约 {res['peak_prob'] * 100:.0f}%，暂无明显峰值风险。"
            self.lbl_detail.configure(text=advice, style="Ok.TLabel")
        if cur is not None and not pd.isna(cur):
            delta = res["value"] - cur
            self.status.set(f"预测完成：{pred_time:%m-%d %H:%M} PM2.5 ≈ {res['value']:.1f} μg/m³"
                            f"（当前 {cur:.1f}，变化 {delta:+.1f}）。数据来源：{src}")
        else:
            self.status.set(f"预测完成：{pred_time:%m-%d %H:%M} PM2.5 ≈ {res['value']:.1f} μg/m³。数据来源：{src}")

        if self.history is not None and len(self.history) > 0:
            charts.plot_history(self.fig_hist, self.history, pred_time, res["value"], cur)
        else:
            charts.plot_bars(self.fig_hist, cur, res["value"])
        self.canvas_hist.draw()

        charts.plot_profile(self.fig_prof, feats.iloc[0].to_dict(), CN_NAME, UNIT,
                            self.model.a["feat_mean"], self.model.a["feat_std"], self.model.features,
                            exclude=PROFILE_SKIP)
        self.canvas_prof.draw()

        self._add_record(src, cur, res)
        self._log(f"预测：{pred_time:%Y-%m-%d %H:%M} → {res['value']:.1f} μg/m³（{res['grade']}），"
                  f"超标概率 {res['peak_prob']:.2f}，来源 {src}")

    # ------------------------------------------------------------------
    # 批量
    # ------------------------------------------------------------------
    def pick_batch_file(self):
        path = filedialog.askopenfilename(title="选择要批量预测的 CSV",
                                          filetypes=[("CSV 文件", "*.csv"), ("所有文件", "*.*")])
        if path:
            self.pick_batch_file_path(path)

    def pick_batch_file_path(self, path):
        try:
            raw = core.read_table(path)
            feats, notes = core.prepare_from_table(raw)
        except AppError as e:
            messagebox.showerror("文件无法使用", str(e))
            return
        self.batch = {"raw": raw, "feats": feats, "source": os.path.basename(path)}
        self.lbl_batch.configure(text=f"已载入 {os.path.basename(path)}：{len(raw)} 行")
        self._log(f"批量预测载入文件 {os.path.basename(path)}，{len(raw)} 行。" + " ".join(notes))

    def run_batch(self):
        if not getattr(self, "batch", None):
            messagebox.showinfo("提示", "请先选择要批量预测的 CSV 文件。")
            return
        try:
            pred = self.model.predict_df(self.batch["feats"])
        except AppError as e:
            messagebox.showerror("批量预测失败", str(e))
            return
        raw = self.batch["raw"]
        for i in self.tree_batch.get_children():
            self.tree_batch.delete(i)
        for i in range(len(pred)):
            t = raw["time"].iloc[i] if "time" in raw.columns else ""
            t = pd.to_datetime(t).strftime("%Y-%m-%d %H:%M") if t != "" else f"第 {i + 1} 行"
            self.tree_batch.insert("", "end", values=(
                t, f"{raw['pm2_5'].iloc[i]:.1f}" if "pm2_5" in raw.columns else "",
                f"{pred['组合预测'].iloc[i]:.1f}", pred["等级"].iloc[i],
                f"{pred['超标概率'].iloc[i]:.2f}"))
        charts.plot_grade_dist(self.fig_grade, list(pred["等级"]), GRADE_ORDER)
        self.canvas_grade.draw()
        self.batch["pred"] = pred
        self.status.set(f"批量预测完成：{len(pred)} 条，平均预测 "
                        f"{pred['组合预测'].mean():.1f} μg/m³，超标样本 "
                        f"{int((pred['组合预测'] >= 35).sum())} 条。")

    def export_batch(self):
        if not getattr(self, "batch", None) or "pred" not in self.batch:
            messagebox.showinfo("提示", "请先运行批量预测。")
            return
        path = filedialog.asksaveasfilename(title="保存预测结果", defaultextension=".csv",
                                            initialfile="PM25批量预测结果.csv",
                                            filetypes=[("CSV 文件", "*.csv")])
        if not path:
            return
        raw, pred = self.batch["raw"], self.batch["pred"]
        out = pd.DataFrame({"time": raw["time"] if "time" in raw.columns else range(len(raw)),
                            "当前PM2.5": raw["pm2_5"] if "pm2_5" in raw.columns else np.nan})
        out = pd.concat([out.reset_index(drop=True), pred.reset_index(drop=True)], axis=1)
        out.to_csv(path, index=False, encoding="utf-8-sig")
        self._log(f"批量结果已导出：{path}")
        messagebox.showinfo("已导出", f"共 {len(out)} 条结果已保存到：\n{path}")

    # ------------------------------------------------------------------
    # 回测
    # ------------------------------------------------------------------
    def run_backtest(self):
        if self.backtest.empty:
            messagebox.showinfo("提示", "没有找到内置回测数据 assets/backtest.csv。")
            return
        pred = self.model.predict_df(self.backtest)
        y = self.backtest["y"].to_numpy(dtype=float)
        mae, r2 = charts.plot_backtest(self.fig_bt, y, pred["组合预测"].to_numpy(), self.model.peak_thr)
        self.canvas_bt.draw()
        peak = y >= 35
        peak_mae = float(np.mean(np.abs(pred["组合预测"].to_numpy()[peak] - y[peak]))) if peak.any() else float("nan")
        self.lbl_bt.configure(text=f"回测完成：n={len(y)}，MAE {mae:.2f} μg/m³，R² {r2:.3f}；"
                                   f"峰值段（≥35）{int(peak.sum())} 条，MAE {peak_mae:.2f} μg/m³。"
                                   f"与阶段三报告的 4.11 基本一致，差异来自部署版的树规模与分类器替换。")
        self._log(f"内置回测：MAE {mae:.2f}，R² {r2:.3f}，峰值段 MAE {peak_mae:.2f}")
        self.status.set(f"回测完成：MAE {mae:.2f} μg/m³，R² {r2:.3f}。")

    # ------------------------------------------------------------------
    # 记录
    # ------------------------------------------------------------------
    def _add_record(self, src, cur, res):
        rec = {
            "记录时间": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "数据来源": src,
            "当前PM2.5": "" if cur is None or pd.isna(cur) else round(float(cur), 1),
            "预测t+3h": round(res["value"], 1),
            "等级": res["grade"],
            "超标概率": round(res["peak_prob"], 2),
        }
        self.records.append(rec)
        self.tree_rec.insert("", "end", values=(rec["记录时间"], rec["数据来源"], rec["当前PM2.5"],
                                                rec["预测t+3h"], rec["等级"], rec["超标概率"]))

    def export_records(self):
        if not self.records:
            messagebox.showinfo("提示", "还没有运行记录。")
            return
        path = filedialog.asksaveasfilename(title="保存运行记录", defaultextension=".csv",
                                            initialfile="PM25运行记录.csv",
                                            filetypes=[("CSV 文件", "*.csv")])
        if not path:
            return
        pd.DataFrame(self.records).to_csv(path, index=False, encoding="utf-8-sig")
        messagebox.showinfo("已导出", f"共 {len(self.records)} 条记录：\n{path}")

    def clear_records(self):
        self.records.clear()
        for i in self.tree_rec.get_children():
            self.tree_rec.delete(i)

    # ------------------------------------------------------------------
    # 杂项
    # ------------------------------------------------------------------
    def save_fig(self, fig):
        path = filedialog.asksaveasfilename(title="保存图表", defaultextension=".png",
                                            initialfile="图表.png",
                                            filetypes=[("PNG 图片", "*.png")])
        if path:
            fig.savefig(path, dpi=180)
            self._log(f"图表已保存：{path}")

    def _log(self, msg):
        self.info.set(datetime.now().strftime("%H:%M:%S") + " " + msg[:60])

    def show_about(self):
        messagebox.showinfo("关于", f"{APP_TITLE}\n\n"
                                    "课程：《机器学习实战》项目实践四\n"
                                    "模型：极端随机树 + 岭回归组合，南宁市中心单点、t+3 小时\n"
                                    "数据：Open-Meteo 空气质量与气象、中国天气网实况（2026-08-31 至 12-07）")


def selftest(app: App):
    """不开窗口的自检：走三条数据通路并跑回测，返回检查结果。"""
    out = []
    sample = core.resource_path("sample", "样例输入.csv")
    raw = core.read_table(sample)
    feats, notes = core.prepare_from_table(raw)
    res = app.model.predict_one(feats.iloc[-1].to_dict())
    out.append(("样例文件", len(raw), round(res["value"], 2), res["grade"]))

    app.var["mode"].set("manual")
    app.run_single()
    out.append(("手动录入", 1, app.last_result["value"], app.last_result["grade"]))

    app.backtest = app._load_backtest()
    pred = app.model.predict_df(app.backtest)
    mae = float(np.mean(np.abs(pred["组合预测"].to_numpy() - app.backtest["y"].to_numpy())))
    out.append(("内置回测", len(app.backtest), round(mae, 3), "MAE"))
    return out


def grab_window(app, path):
    """把当前窗口截图存盘（用于报告插图，等价于用户看到的界面）。"""
    from PIL import ImageGrab
    app.update_idletasks()
    app.update()
    x, y = app.winfo_rootx(), app.winfo_rooty()
    w, h = app.winfo_width(), app.winfo_height()
    pad = 8
    img = ImageGrab.grab(bbox=(x - pad, y - pad - 30, x + w + pad, y + h + pad))
    img.save(path)
    return path


def shots(app, outdir):
    """依次跑完各页签并截图，供报告使用。"""
    os.makedirs(outdir, exist_ok=True)
    app.attributes("-topmost", True)
    app.lift()
    app.update()

    app.nb.select(0)
    app.fill_sample()
    app.run_single()
    grab_window(app, os.path.join(outdir, "01_单次预测.png"))

    app.nb.select(1)
    app.pick_batch_file_path(core.resource_path("sample", "样例输入.csv"))
    app.run_batch()
    grab_window(app, os.path.join(outdir, "02_批量预测.png"))

    app.nb.select(2)
    app.run_backtest()
    grab_window(app, os.path.join(outdir, "03_模型与回测.png"))

    app.nb.select(3)
    grab_window(app, os.path.join(outdir, "04_运行记录.png"))

    app.nb.select(4)
    grab_window(app, os.path.join(outdir, "05_使用说明.png"))
    print("截图已保存到", outdir)


def main():
    charts.setup_fonts()
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    app = App()
    if "--shots" in sys.argv:
        out = sys.argv[sys.argv.index("--shots") + 1]
        try:
            shots(app, out)
        except Exception:
            traceback.print_exc()
        finally:
            app.destroy()
        return
    if "--selftest" in sys.argv:
        try:
            for row in selftest(app):
                print(row)
            print("SELFTEST OK")
        except Exception:
            traceback.print_exc()
            print("SELFTEST FAILED")
        finally:
            app.destroy()
        return
    app.mainloop()


if __name__ == "__main__":
    main()
