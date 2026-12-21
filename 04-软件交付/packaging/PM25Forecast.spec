# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller 打包配置（onedir，非单文件）。

用法（在仓库根目录执行）：
    python -m PyInstaller --noconfirm --clean packaging\\PM25Forecast.spec ^
        --distpath packaging\\dist --workpath packaging\\build

产物：04-软件交付/packaging/dist/PM25Forecast/PM25Forecast.exe
说明：
- 用 onedir 而不是 onefile，启动快、杀软误报少，也符合「不能打包成单文件」的要求。
- 把 model/、app/assets/、app/sample/ 一并放进包内，运行时通过 sys._MEIPASS 定位。
- 排除 scipy / sklearn / IPython 等未使用的重依赖，控制体积。
"""

import os
import sys

from PyInstaller.utils.hooks import collect_data_files

# 注意：spec 文件由 PyInstaller 以 exec 方式执行，没有 __file__，
# 目录要用 PyInstaller 注入的 SPECPATH。
HERE = os.path.abspath(SPECPATH)
DELIVERY = os.path.dirname(HERE)                 # 04-软件交付
APP = os.path.join(DELIVERY, "app")

datas = [
    (os.path.join(DELIVERY, "model", "pm25_model.npz"), "model"),
    (os.path.join(DELIVERY, "model", "model_meta.json"), "model"),
    (os.path.join(APP, "assets", "backtest.csv"), "assets"),
    (os.path.join(APP, "assets", "app.ico"), "assets"),
    (os.path.join(APP, "sample", "样例输入.csv"), "sample"),
]
# matplotlib 的字体与样式数据必须带上，否则打包后画图会报缺文件
datas += collect_data_files("matplotlib")

a = Analysis(
    [os.path.join(APP, "main.py")],
    pathex=[APP],
    binaries=[],
    datas=datas,
    hiddenimports=["matplotlib.backends.backend_tkagg"],
    hookspath=[],
    runtime_hooks=[],
    excludes=["scipy", "sklearn", "IPython", "pytest", "notebook", "jupyter",
              "PyQt5", "PyQt6", "PySide2", "PySide6", "wx"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="PM25Forecast",
    debug=False,
    strip=False,
    upx=False,
    console=False,
    icon=os.path.join(APP, "assets", "app.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="PM25Forecast",
)