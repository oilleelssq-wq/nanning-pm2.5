# 04 软件交付

本目录对应实践四：把建模结果做成可安装的 Windows 桌面应用，交付轻量化的 onedir 可执行程序与带向导的安装包。

## 一、目录与文件

```
04-软件交付/
├── model/
│   ├── pm25_model.npz        # 部署模型：极端随机树 150 棵 + 岭回归 + 超标分类器（1.55 MB）
│   ├── model_meta.json       # 特征顺序、训练/测试区间、指标、浓度等级 bands、峰值阈值
│   └── verify.json           # 导出前后一致性校验（三项 max_abs_diff = 0.0）与测试指标
├── app/
│   ├── core.py               # 纯 numpy 推理 + 36 特征构造 + 数据读取/在线获取 + 物理范围校验
│   ├── charts.py             # 6 个绘图函数（统一 35/75 阈值线与配色）
│   ├── main.py               # Tkinter 主程序，五个页签
│   ├── assets/backtest.csv   # 测试集 474 行（36 特征 + 实测值），供回测与回测图
│   ├── assets/app.ico        # 程序与安装包图标
│   └── sample/样例输入.csv    # 48 行原始观测样例（2026-12-02 05:00—12-04 04:00）
├── packaging/
│   ├── export_model.py       # 用 dataset_main 全训练集重训并导出 npz
│   ├── make_assets.py        # 生成样例 CSV、回测 CSV、图标
│   ├── PM25Forecast.spec     # PyInstaller onedir 配置
│   └── installer.iss         # Inno Setup 安装脚本
└── dist/                     # 交付物：PM25Forecast_Setup_v1.0.0.exe（36.2 MB）
```

## 二、应用功能

- **三种数据输入方式**：
  1. 手动录入——16 项原始观测（PM2.5/PM10/CO/NO2/SO2/O3/US AQI、气温/湿度/露点/降水/气压/风速/风向/云量）+ 3 个滞后项；
  2. 导入 CSV——支持"只有原始列"和"已含 36 特征"两种表头，缺列会明确提示；
  3. 在线获取——调用 Open-Meteo `air-quality` 与 `forecast` 两个接口取近 2 天实测，自动填表（需联网）。
- **预测与解释**：给出 t+3 h 浓度、按 HJ 633—2012 的等级（优/良/轻度/中度/重度/严重）、是否达到二级标准、两路模型各自的数值，以及"3 小时后超过 35 μg/m³ 的概率"和对应的预警建议。
- **六个真实数据图表**：预测曲线（近 24 h 实测 + 外推 + 预测点、35/75 阈值线）、输入数据偏离图（按训练集均值/标准差标准化，取偏离最大的 12 个特征）、批量预测等级分布、回测散点（预测 vs 实测 + 1:1 线）、特征依赖条形图（单特征扫描）、模型卡（指标与结构）。
- **运行记录**：每次预测留痕（时间、来源、当前值、预测值、等级、概率），可导出 CSV、可清空。

## 三、从源码运行

```bash
python -m pip install numpy pandas matplotlib pillow
python 04-软件交付/app/main.py
```

需要带 tkinter 的 Python（Windows 官方安装包默认包含）。调试参数：`--selftest` 只跑推理自检，`--shots <目录>` 依次切五个页签并截图后退出。

模型与素材如需重生成（依赖 `data/final/dataset_main.csv`）：

```bash
python 04-软件交付/packaging/export_model.py    # 重训并导出 model/pm25_model.npz
python 04-软件交付/packaging/make_assets.py     # 重建样例、回测 CSV 与图标
```

## 四、打包流程（完整步骤）

### 1. 环境

| 工具 | 版本 | 说明 |
|---|---|---|
| Python | 3.12.10（含 tkinter） | 本次使用 `C:\Users\Administrator\AppData\Local\Programs\Python\Python312\python.exe` |
| PyInstaller | 6.22.3 | `python -m pip install pyinstaller` |
| 运行依赖 | numpy 2.5.5 / pandas 3.1.2 / matplotlib 3.11.2 / pillow | `python -m pip install numpy pandas matplotlib pillow` |
| Inno Setup | 6.x | `winget install --id JRSoftware.InnoSetup`，默认装在 `%LOCALAPPDATA%\Programs\Inno Setup 6` |

### 2. 打出 onedir 可执行目录（非单文件）

在仓库根目录执行：

```powershell
cd "04-软件交付"
python -m PyInstaller --noconfirm --clean packaging\PM25Forecast.spec `
    --distpath packaging\dist --workpath packaging\build
```

产物 `packaging/dist/PM25Forecast/`：`PM25Forecast.exe` + `_internal/`（Python 运行时、numpy/pandas/matplotlib、`model/`、`assets/`、`sample/`）。未压缩合计 106.3 MB。

spec 里三个关键点：① `model/`、`app/assets/`、`app/sample/` 用 `datas` 打进包内，运行时由 `core.resource_path` 依次查 `sys._MEIPASS` → 应用目录 → 上级目录；② `hiddenimports` 显式声明 `matplotlib.backends.backend_tkagg`；③ `excludes` 掉 scipy/sklearn/IPython 等未用到的重依赖以控制体积。

### 3. 打出安装程序（带向导）

```powershell
& "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe" packaging\installer.iss
```

产物：`dist/PM25Forecast_Setup_v1.0.0.exe`，**36.2 MB**（lzma2/max + 固实压缩），远低于 100 MB 上限。

`installer.iss` 中与要求对应的设置：

| 要求 | 设置 |
|---|---|
| 向导可选择安装路径 | `DisableDirPage=no`，默认目录 `{autopf}\PM25Forecast`，用户可在"选择目标位置"页点浏览修改 |
| 可选桌面快捷方式 | `[Tasks]` 定义 `desktopicon`（`Flags: unchecked`，默认不勾选）；`[Icons]` 条目的 `Tasks: desktopicon` |
| 轻量安装、无需管理员 | `PrivilegesRequired=lowest`，按用户装到 `%LOCALAPPDATA%\Programs\PM25Forecast` |
| 可卸载 | 自动生成 `unins000.exe`，开始菜单含卸载项 |

安装向导界面语言为英文（Inno Setup 官方发行包不带简体中文 `ChineseSimplified.isl`；如需中文界面，把该语言文件放到 `packaging/` 下并把 `[Languages]` 改为 `MessagesFile: "ChineseSimplified.isl"` 后重新编译）。

### 4. 验证

```powershell
# 静默安装到临时目录
.\dist\PM25Forecast_Setup_v1.0.0.exe /VERYSILENT /DIR=C:\PM25Test /TASKS=
# 运行安装后的程序并自动截图五个页签
C:\PM25Test\PM25Forecast.exe --shots C:\shots
# 卸载
C:\PM25Test\unins000.exe /VERYSILENT
```

本次验证结果：安装目录生成 `PM25Forecast.exe` + `_internal` + `unins000.exe`；程序启动正常，五个页签截图与源码运行一致，说明打包后模型、回测数据、样例文件均能正确定位。

## 五、部署模型的取舍

- 不用 joblib：joblib 依赖 scikit-learn + scipy，打进包内必然超过 100 MB，且卸载/升级容易因版本不一致出错。
- 改为导出 `npz`：树结构存为扁平数组（`children_left/right/feature/threshold/value` + `tree_offsets`），线性模型存系数与标准化参数。推理只用 numpy，包体小、启动快。
- 导出时两个必须注意的细节：树内 children 是**局部下标**，拼成扁平数组后回溯要加 `base` 偏移；sklearn 训练用 float32，阈值也落在 float32 网格上，因此阈值按 float32 存、推理时 `X.astype(np.float32)` 再比较。做到这两点，逐条校验最大绝对差才能是 0.0。

## 六、部署版指标（测试集 474 条）

| 方案 | MAE | R² |
|---|---|---|
| 极端随机树（150 棵） | **4.011** | — |
| 0.5·ET + 0.5·岭回归 | 4.064 | 0.810 |
| 概率加权（含超标分类器） | 4.107 | — |

峰值段（y ≥ 35）MAE 9.78，超标概率 AUC 0.959。部署版 ET 比阶段三的 300 棵版本（4.087）还略好，原因是全训练集重训 + 树数减少带来的方差下降。

## 七、已知使用边界

- 在线获取依赖 Open-Meteo 可用性；无网络时请用样例 CSV 或手动录入。
- 模型只在 2026-08 末—12 月初、南宁市中心单点上训练，换城市/换季节需要重新训练。
- 浓度高于 60 μg/m³ 时模型系统性低估（与阶段三的误差分析一致），样例案例中实测 70.1、预测 51.1。重污染预警应结合实测趋势，不能只依赖本应用。
- 应用不写注册表、不联网上传数据；运行记录只保存在本机当前会话内，可自行导出 CSV。
