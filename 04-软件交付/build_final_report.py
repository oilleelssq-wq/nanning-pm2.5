# -*- coding: utf-8 -*-
"""
生成《项目报告》DOCX（项目实践四，最终交付报告）。
内容分三部分：项目概述（含与开题报告的对照）、用户手册（含完整案例）、项目总结。
运行：python 04-软件交付/build_final_report.py
输出：../南宁市PM2.5预测项目报告.docx（本地保存，不入库）
"""

import os
import sys

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))       # 仓库根
APP = os.path.join(BASE, "04-软件交付", "app")
FIG = os.path.join(APP, "screens")                                       # 界面截图
OUT = os.path.join(os.path.dirname(BASE), "南宁市PM2.5预测项目报告.docx")

SONG, HEI, KAI = "宋体", "黑体", "楷体"
EN = "Times New Roman"


# ------------------------------ 排版工具 ------------------------------
def set_run(run, size=12, bold=False, cn=SONG, en=EN):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = en
    run.font.color.rgb = RGBColor(0, 0, 0)
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), cn)


def init_styles(doc):
    n = doc.styles["Normal"]
    n.font.name = EN
    n.font.size = Pt(12)
    n.element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), SONG)
    pf = n.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.first_line_indent = Pt(24)
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    for name, size, before, after in (("Heading 1", 16, 14, 6),
                                      ("Heading 2", 14, 11, 5),
                                      ("Heading 3", 12, 9, 4)):
        st = doc.styles[name]
        st.font.name = EN
        st.font.size = Pt(size)
        st.font.bold = True
        st.font.color.rgb = RGBColor(0, 0, 0)
        st.element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), HEI)
        st.paragraph_format.space_before = Pt(before)
        st.paragraph_format.space_after = Pt(after)
        st.paragraph_format.first_line_indent = Pt(0)
        st.paragraph_format.line_spacing = 1.5
        st.paragraph_format.keep_with_next = True

    cap = doc.styles["Caption"]
    cap.font.name = EN
    cap.font.size = Pt(10.5)
    cap.font.bold = False
    cap.font.color.rgb = RGBColor(0, 0, 0)
    cap.element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), SONG)
    cap.paragraph_format.first_line_indent = Pt(0)
    cap.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.line_spacing = 1.5
    cap.paragraph_format.space_before = Pt(4)
    cap.paragraph_format.space_after = Pt(6)


def P(doc, text, indent=True, size=12, bold=False, align=None, before=0, after=0):
    p = doc.add_paragraph()
    if not indent:
        p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.space_after = Pt(after)
    if align is not None:
        p.paragraph_format.alignment = align
    set_run(p.add_run(text), size=size, bold=bold)
    return p


def H(doc, text, level=1):
    p = doc.add_paragraph(style=f"Heading {level}")
    set_run(p.add_run(text), size={1: 16, 2: 14, 3: 12}[level], bold=True, cn=HEI)
    return p


def CAP(doc, text, keep=None):
    p = doc.add_paragraph(style="Caption")
    if keep is None:                          # 表题默认与表格同页，图题不跟下一段
        keep = text.startswith("表")
    if keep:
        p.paragraph_format.keep_with_next = True
    set_run(p.add_run(text), size=10.5)
    return p


def set_cell_line_borders(cell, edges):
    tcPr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement("w:tcBorders")
    for edge in ("top", "bottom"):
        if edge in edges:
            el = OxmlElement(f"w:{edge}")
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), str(edges[edge]))
            el.set(qn("w:space"), "0")
            el.set(qn("w:color"), "000000")
            borders.append(el)
    tcPr.append(borders)


def tbl_borders(table):
    tblPr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "bottom"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "8")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "000000")
        borders.append(el)
    for edge in ("left", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "none")
        el.set(qn("w:sz"), "0")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "auto")
        borders.append(el)
    tblPr.append(borders)


def shade(cell, color="F2F2F2"):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color)
    tcPr.append(shd)


def TBL(doc, headers, rows, widths, aligns, size=10):
    t = doc.add_table(rows=1, cols=len(headers))
    t.autofit = False
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    tbl_borders(t)
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    t._tbl.tblPr.append(layout)

    hdr = t.rows[0]
    trPr = hdr._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))
    trPr.append(OxmlElement("w:cantSplit"))
    for i, h in enumerate(headers):
        c = hdr.cells[i]
        c.width = Cm(widths[i])
        c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        shade(c)
        set_cell_line_borders(c, {"top": 8, "bottom": 4})
        p = c.paragraphs[0]
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.0
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = True
        set_run(p.add_run(h), size=size, bold=True)

    total = len(rows)
    for idx, row in enumerate(rows):
        r = t.add_row()
        r._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        for i, val in enumerate(row):
            c = r.cells[i]
            c.width = Cm(widths[i])
            c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = c.paragraphs[0]
            p.paragraph_format.first_line_indent = Pt(0)
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.0
            p.alignment = {"c": WD_ALIGN_PARAGRAPH.CENTER,
                           "l": WD_ALIGN_PARAGRAPH.LEFT,
                           "r": WD_ALIGN_PARAGRAPH.RIGHT}[aligns[i]]
            # 除最后一行外都 keepNext，避免表格被分页切断
            p.paragraph_format.keep_with_next = idx < total - 1
            set_run(p.add_run(str(val)), size=size)
    return t


def PICP(doc, name, cap, width=15.4):
    path = os.path.join(FIG, name)
    if not os.path.exists(path):
        print("缺少截图：", path)
        sys.exit(1)
    doc.add_picture(path, width=Cm(width))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.paragraphs[-1].paragraph_format.first_line_indent = Pt(0)
    doc.paragraphs[-1].paragraph_format.line_spacing = 1.0
    doc.paragraphs[-1].paragraph_format.space_before = Pt(6)
    doc.paragraphs[-1].paragraph_format.space_after = Pt(2)
    doc.paragraphs[-1].paragraph_format.keep_with_next = True
    CAP(doc, cap)


def add_field(par, instr):
    r = par.add_run()
    fld = OxmlElement("w:fldChar")
    fld.set(qn("w:fldCharType"), "begin")
    r._r.append(fld)
    r2 = par.add_run()
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = instr
    r2._r.append(it)
    r3 = par.add_run()
    sep = OxmlElement("w:fldChar")
    sep.set(qn("w:fldCharType"), "separate")
    r3._r.append(sep)
    set_run(par.add_run("1"), size=10.5)
    r5 = par.add_run()
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    r5._r.append(end)


# ------------------------------ 文档 ------------------------------
doc = Document()
init_styles(doc)
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
for m in ("top_margin", "bottom_margin", "left_margin", "right_margin"):
    setattr(sec, m, Cm(2.5))

# 封面
p = P(doc, "南宁市 PM2.5 未来 3 小时浓度预测", indent=False, size=18, bold=True,
      align=WD_ALIGN_PARAGRAPH.CENTER, before=90, after=6)
p.runs[0]._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), HEI)
p = P(doc, "项目报告", indent=False, size=16, bold=True,
      align=WD_ALIGN_PARAGRAPH.CENTER, after=10)
p.runs[0]._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), HEI)
p = P(doc, "——从数据采集到可安装的桌面应用", indent=False, size=12,
      align=WD_ALIGN_PARAGRAPH.CENTER, after=40)
p.runs[0]._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), KAI)

for line in ("《机器学习实战》项目实践（四）",
             "姓名：李绍庆　　学号：2415070115",
             "代码仓库：https://github.com/oilleelssq-wq/nanning-pm2.5",
             "完成日期：2026 年 12 月 21 日"):
    P(doc, line, indent=False, size=12, align=WD_ALIGN_PARAGRAPH.CENTER, before=8)

# 目录
doc.add_section(WD_SECTION.NEW_PAGE)
p = P(doc, "目　　录", indent=False, size=16, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, after=12)
p.runs[0]._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), HEI)

# 静态目录：页码由 make_toc_page.py 依导出的 PDF 回填（先占位 0）
TOC_ITEMS = [
    (1, "一　项目概述"),
    (2, "1.1　选题与目标"),
    (2, "1.2　与开题报告的对照"),
    (2, "1.3　四个阶段的交付物"),
    (2, "1.4　最终模型与交付指标"),
    (1, "二　用户手册"),
    (2, "2.1　安装"),
    (2, "2.2　界面总览"),
    (2, "2.3　三种数据输入方式"),
    (2, "2.4　完整案例：一次单点预测"),
    (2, "2.5　批量预测"),
    (2, "2.6　模型与回测"),
    (2, "2.7　运行记录"),
    (2, "2.8　样例文件与数据文件的位置"),
    (2, "2.9　常见问题"),
    (1, "三　项目总结"),
    (2, "3.1　主要难点与处理"),
    (2, "3.2　局限"),
    (2, "3.3　扩展功能的用途"),
    (2, "3.4　小结"),
]


def TOC_LINE(doc, level, text, page="0"):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.first_line_indent = Pt(0)
    pf.line_spacing = 1.5
    pf.space_before = Pt(2 if level == 1 else 0)
    pf.left_indent = Cm(0 if level == 1 else 0.8)
    pf.tab_stops.add_tab_stop(Cm(15.6), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
    run = p.add_run(text + "\t" + str(page))
    set_run(run, size=12 if level == 1 else 11, bold=(level == 1),
            cn=HEI if level == 1 else SONG)
    return p


for _lv, _txt in TOC_ITEMS:
    TOC_LINE(doc, _lv, _txt)

# 正文
body = doc.add_section(WD_SECTION.NEW_PAGE)
sectPr = body._sectPr
pg = OxmlElement("w:pgNumType")
pg.set(qn("w:start"), "1")
sectPr.append(pg)
for s in (sec, doc.sections[1]):
    s.footer.is_linked_to_previous = False
fp = body.footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
add_field(fp, " PAGE ")

# ==================================================================
# 第一部分　项目概述
# ==================================================================
H(doc, "一　项目概述", 1)

H(doc, "1.1　选题与目标", 2)
P(doc, "本项目预测南宁市城区（22.8170°N，108.3665°E）未来 3 小时的地面 PM2.5 浓度。"
       "选 3 小时作为提前量是一个折中：公开空气质量接口本身有 1 至 2 小时的更新延迟，"
       "提前量再短就没有决策价值；提前量拉长到 6 小时以上，模式场与实测的差距会迅速放大，"
       "模型误差将超过持续性预测。项目最终目标不是只做出一个模型，而是把这个模型交付到"
       "“别人装上就能用”的程度——这正是第四次实践要解决的问题。")
P(doc, "四个实践阶段串成一条完整链路：阶段一采数据、造特征、跑基线；阶段二做数据盘点、质量检查、"
       "多源整合、探索性分析，落成可复现的数据集；阶段三在固定数据集上比较八种方法、调参、"
       "做方案对比与稳定性检验；阶段四把经过检验的模型导出、封装成 Windows 桌面应用，"
       "并打成带向导的安装包。")

H(doc, "1.2　与开题报告的对照", 2)
P(doc, "开题报告确定的是方向与假设，执行过程中有六处按实际情况做了调整。逐项对照见表 1，"
       "调整的理由都写在右列，不做事后美化。")

CAP(doc, "表 1　开题计划与实际执行的对照")
TBL(doc,
    ["计划项", "开题时的计划", "实际执行", "调整原因"],
    [["数据来源", "三个公开数据源联合建模",
      "三源全部采集，但站点实况（S3）只作口径校验，不进入训练特征",
      "S3 是页面快照接口，每次只能取到 1 条当前观测，采到的样本量无法支撑训练"],
     ["特征设计", "污染物 + 气象 + 时间，约 30 个",
      "36 个：六项污染物、八项气象、时间与风向循环编码、风矢量、1/2/3 小时滞后与差分、3 小时滑动均值",
      "探索性分析发现风速风向与污染物协同比单纯的小时数更有解释力，补入风矢量与滑动均值"],
     ["模型比较", "比较 5 种回归方法",
      "持续性基线 + 8 种方法，另做三组网格调参、5 种数据方案、5 种改进方案",
      "默认参数下线性模型与树模型差距极小，必须把“调参”和“换数据”两条路都走一遍才能判断瓶颈"],
     ["交付形态", "脚本 + 命令行预测",
      "Windows 桌面应用（三个页签以上）+ 带向导的安装程序",
      "指南四要求以可安装软件形式交付，命令行无法满足非技术用户的使用场景"],
     ["模型部署", "保存 joblib 模型直接调用",
      "导出为 npz（树结构扁平数组 + 线性参数），用纯 numpy 推理",
      "joblib 依赖 scikit-learn 与 scipy，打包后必然超过 100 MB 的体积上限"],
     ["文档产出", "一份结题报告",
      "阶段报告三份（开题、数据集、建模实验）+ 本报告",
      "每个阶段都有独立的交付要求，合并成一份会丢掉阶段内的过程证据"]],
    [2.4, 4.0, 5.6, 4.4], ["l", "l", "l", "l"], size=9)

H(doc, "1.3　四个阶段的交付物", 2)
P(doc, "仓库按四个阶段分目录组织，每个目录内附 README 说明本阶段的文件、运行命令与结论，"
       "脚本之间不跨目录互相 import，可以单独重跑。交付物清单见表 2。")

CAP(doc, "表 2　四个阶段的目录与主要交付物")
TBL(doc,
    ["阶段", "目录", "主要交付物"],
    [["实践一", "01-选题与采集/", "三源采集脚本、36 特征宽表构造、基线模型对照与图表"],
     ["实践二", "02-数据集构建/", "质量检查与清洗规则、多源整合与样本溯源、6 个探索性问题、6 套候选集、最终数据集与字段说明"],
     ["实践三", "03-建模实验/", "8 种方法对照、三组调参、5 种数据方案、4 个案例、5 种改进、10 轮稳定性、预留测试集评价"],
     ["实践四", "04-软件交付/", "部署模型（1.55 MB）、桌面应用源码、onedir 可执行目录、安装程序（36.2 MB）、打包脚本与说明"]],
    [2.0, 4.0, 10.4], ["c", "l", "l"], size=9.5)

H(doc, "1.4　最终模型与交付指标", 2)
P(doc, "交付用的模型不是阶段三分数最高的那个配置，而是“能被轻量打包”的那个配置："
       "在全部 1896 条训练样本上重训极端随机树（150 棵、最大深度 14、叶节点最少 2 个样本、"
       "特征采样比例 0.5），搭配岭回归（alpha = 0.3）与一个逻辑回归超标分类器——"
       "后者的参数只有 37 个，代价极小，却能为界面提供“3 小时后超标概率”这一栏。")
P(doc, "导出后逐条校验：极端随机树、岭回归、超标分类器三条推理路径与 scikit-learn 原模型的最大绝对差"
       "均为 0.0，说明重写推理逻辑没有引入任何偏差。测试集 474 条上的表现见表 3。")

CAP(doc, "表 3　部署模型在预留测试集（474 条）上的表现")
TBL(doc,
    ["方案", "MAE（μg/m³）", "R²", "说明"],
    [["极端随机树（150 棵）", "4.011", "—", "单模型，界面主结果"],
     ["0.5·树 + 0.5·岭回归", "4.064", "0.810", "界面第二路结果，偏差更小"],
     ["概率加权组合", "4.107", "—", "含超标分类器，用于概率输出"],
     ["阶段三 S1（300 棵）", "4.087", "0.806", "对照口径，未部署"]],
    [5.2, 3.0, 2.2, 6.0], ["l", "c", "c", "l"], size=9.5)
P(doc, "峰值段（实测 ≥35 μg/m³）MAE 9.78，超标概率的 AUC 为 0.959。部署版 150 棵树反而比阶段三的"
       "300 棵版本误差更小，原因是重训用了全部训练样本、且树数减少降低了方差——"
       "这也说明在这个数据规模上继续堆树没有收益。")

# ==================================================================
# 第二部分　用户手册
# ==================================================================
doc.add_page_break()
H(doc, "二　用户手册", 1)

H(doc, "2.1　安装", 2)
P(doc, "系统要求：Windows 10 及以上（64 位），安装后约占用 107 MB 磁盘空间，"
       "安装过程不需要管理员权限，也不需要预先安装 Python。")
P(doc, "双击安装包 PM25Forecast_Setup_v1.0.0.exe，向导共四步：欢迎页、选择安装位置、"
       "附加任务、准备安装。第二步可以点“浏览”把程序装到其他目录，默认位置是当前用户的"
       "本地程序目录（%LOCALAPPDATA%\\Programs\\PM25Forecast）；"
       "第三步是“创建桌面快捷方式”复选框，默认不勾选，需要就勾上。"
       "点“安装”后约十秒完成，结束页可以直接勾选运行程序。")
PICP(doc, "06_安装向导.png", "图 1　安装向导的选择安装位置与确认页面（可自行修改目标目录）", width=12.6)
P(doc, "卸载走 Windows 的“应用和功能”，或开始菜单里的“卸载 南宁市 PM2.5 未来 3 小时预测系统”。"
       "安装包 36.2 MB，向导界面为英文——Inno Setup 官方发行包不带简体中文语言文件，"
       "如需中文界面，把 ChineseSimplified.isl 放进 packaging 目录并改一行配置重新编译即可，"
       "方法写在 04-软件交付/README.md 里。")

H(doc, "2.2　界面总览", 2)
P(doc, "主窗口分五个页签：单次预测、批量预测、模型与回测、运行记录、使用说明。"
       "顶部一行是固定的任务说明与站点信息（站点坐标、预测目标 t+3 小时）；"
       "底部状态栏显示最近一次操作的摘要。窗口会按屏幕分辨率自适应，小屏幕上不会被裁掉。")
P(doc, "单次预测页是最常用的页面，左侧是数据输入区，右侧是两张图：上方为未来 3 小时预测与近 24 小时"
       "实测的对照曲线，下方为输入数据相对训练集平均水平的偏离图。左侧自上而下依次是输入方式选择、"
       "观测时间、16 项原始观测（单位统一写在提示行：污染物 μg/m³、气温与露点 ℃、湿度与云量 %、"
       "降水 mm、气压 hPa、风速 km/h、风向 °）、三个滞后项，以及“开始预测 / 填入样例值 / 清空”三个按钮。")
PICP(doc, "01_单次预测.png", "图 2　单次预测页：输入区、结果卡与两张诊断图")

H(doc, "2.3　三种数据输入方式", 2)
P(doc, "三种方式共用同一套预测流程，区别只在数据从哪来，适用场合见表 4。")

CAP(doc, "表 4　三种输入方式的适用场合与注意事项")
TBL(doc,
    ["方式", "操作", "适用场合", "注意事项"],
    [["手动录入", "在左侧 16 个输入框填写观测值，或点“填入样例值”自动填入一组真实观测",
      "临时查一次、验证某个假设情景", "物理范围有校验，明显越界的值会被拦下并提示"],
     ["导入 CSV", "点“选择 CSV 文件”，选含原始列（或已含 36 个特征列）的表格",
      "手上已有一批历史观测，想做批量评估", "支持 UTF-8 与 GBK 编码；缺列会明确告知缺哪一列"],
     ["在线获取", "点“获取最近 2 天数据”，自动调用 Open-Meteo 空气质量与气象两个接口",
      "想做一次真实的当前预测", "需要联网；取回后仍显示在左侧输入框，可手工微调再预测"]],
    [2.2, 5.4, 3.8, 5.0], ["l", "l", "l", "l"], size=9)

H(doc, "2.4　完整案例：一次单点预测", 2)
P(doc, "下面按实际操作顺序走一遍，用的是安装目录里自带的样例数据。")
P(doc, "第一步，打开“单次预测”页，输入方式保持默认的“手动录入”，点“填入样例值”。"
       "界面会填入样例文件的最后一行——2026-12-04 04:00 的观测：PM2.5 62.4、PM10 67.8、"
       "CO 610、NO2 48、SO2 4.7、O3 14、US AQI 98，气温 20.8 ℃、湿度 97%、露点 20.2 ℃、"
       "降水 0、气压 1007.6 hPa、风速 3.2 km/h、风向 74°、云量 59%，以及三个滞后项 61.5、57.9、54.2。")
P(doc, "第二步，确认观测时间后点“开始预测”。结果卡显示：预测浓度 51.1 μg/m³，等级“良”，"
       "达到二级标准；两路模型分别给出 53.8（极端随机树）与 48.5（岭回归）；"
       "下方一行红色提示“3 小时后超过 35 μg/m³ 的概率约 86%，建议提前关注”。"
       "右上的曲线把近 24 小时实测、外推趋势和预测点画在一起，可以看出这一时段浓度正处在"
       "从夜间高位回落的阶段；右下的偏离图指出 PM10（67.8，偏离 +3.4 个标准差）、PM2.5（62.4，+3.1）"
       "与滞后项是当前输入中最“不寻常”的几个量。")
PICP(doc, "01_单次预测.png", "图 3　案例结果：62.4 μg/m³ 输入，预测 3 小时后 51.1 μg/m³（良），超标概率 86%")
P(doc, "第三步，读结果。这次预测值得说明的地方是它与实测的差距：该时刻的真实值是 70.1 μg/m³，"
       "模型低估了 19 μg/m³。这不是偶发错误，而是阶段三误差分析已经指出的系统性现象——"
       "浓度越高，树模型越倾向于向均值回归。因此界面上把“超标概率”单独列出来："
       "点估计虽然偏低，但概率项给出了 86% 的预警信号，两个数字一起看才不会漏报。"
       "这也是本项目对模型能力边界的诚实交代：它适合做趋势与概率提示，不适合替代实测做重污染判定。")

H(doc, "2.5　批量预测", 2)
P(doc, "“批量预测”页用于一次处理整段数据。点“选择要预测的 CSV”，选中样例文件后点“运行批量预测”，"
       "下方表格逐行给出每个时刻的当前值、预测值、等级与超标概率，底部状态栏汇总“共 48 条、"
       "平均预测 25.0 μg/m³、超标样本 9 条”，并配一张按等级分组的样本数柱状图。"
       "点击“导出结果 CSV”可以把这张表存下来做后续分析。")
PICP(doc, "02_批量预测.png", "图 4　批量预测：48 行逐条结果与等级分布")
P(doc, "样例覆盖 2026-12-02 05:00 至 12-04 04:00，包含 12 月 3 日夜间到 4 日凌晨的一次抬升过程。"
       "48 条结果里“优”39 条、“良”9 条，与原始观测的走势一致；"
       "表格里超标概率随浓度上升而增大，可以作为连续的风险排序使用，而不是只能给出一个等级标签。")
P(doc, "如果某一行缺少“1 小时前”的 PM2.5，程序会用当前值代替并在状态栏注明，"
       "不会静默丢行——这一点在批量处理真实数据时很关键。")

H(doc, "2.6　模型与回测", 2)
P(doc, "“模型与回测”页回答“这个模型凭什么可信”。页面顶部是模型卡：模型类型、树的数量与深度、"
       "训练样本区间与条数、特征数；下方是三项回测指标（MAE 4.06、R² 0.810、峰值段 MAE 9.78），"
       "以及测试集 474 条样本的预测值与实测值散点图，点越贴近 1:1 线说明越准，"
       "高浓度端的点普遍落在对角线下方，正是前面提到的低估。")
PICP(doc, "03_模型与回测.png", "图 5　模型卡、回测散点与特征依赖图")
P(doc, "右下是特征依赖图：固定其他特征为样本中位数，只把一个特征从低到高扫一遍，看预测值怎么变。"
       "图上 PM2.5 与滞后项几乎单调上升，PM10、NO2 次之，气温与湿度的作用明显更弱且非单调。"
       "这张图不做模型解释的理论宣称，只用来回答“输入改一下，结果会不会跟着变”——"
       "对使用者判断“这个预测是不是对输入太不敏感”有用。")
P(doc, "回测用的是随程序打包的测试集数据（474 行、36 个特征），不依赖外部文件，"
       "删掉原始数据也能复现这些数字。")

H(doc, "2.7　运行记录", 2)
P(doc, "每次单点预测都会在“运行记录”页留一条：记录时间、数据来源（手动录入 / 导入 CSV / 在线获取）、"
       "当前 PM2.5、预测值、等级、超标概率。记录只保存在当前运行的内存里，"
       "关掉程序就清空，点“导出记录 CSV”可以另存到任意位置，点“清空记录”立即删除。"
       "这样设计是为了不写注册表、不在用户目录留下痕迹。")
PICP(doc, "04_运行记录.png", "图 6　运行记录：来源、输入、预测与概率留痕")

H(doc, "2.8　样例文件与数据文件的位置", 2)
P(doc, "安装后程序目录结构如下（以默认安装位置为例）：")
P(doc, "　　%LOCALAPPDATA%\\Programs\\PM25Forecast\\", indent=False, size=10.5)
P(doc, "　　　　PM25Forecast.exe　　　　　　　主程序", indent=False, size=10.5)
P(doc, "　　　　_internal\\model\\　　　　　　部署模型 pm25_model.npz、model_meta.json", indent=False, size=10.5)
P(doc, "　　　　_internal\\sample\\样例输入.csv　48 行原始观测样例", indent=False, size=10.5)
P(doc, "　　　　_internal\\assets\\　　　　　　测试集回测数据 backtest.csv、程序图标", indent=False, size=10.5)
P(doc, "在应用的“使用说明”页里也写了这个路径。要把样例拷出来用，直接到这个目录复制即可；"
       "也可以把程序目录整体拷到 U 盘，换台机器双击 exe 就能跑，不需要重新安装。")

H(doc, "2.9　常见问题", 2)
P(doc, "在线获取失败：多见于公司网络或代理环境，接口需要访问 air-quality-api.open-meteo.com 与 "
       "api.open-meteo.com，此时改用手动录入或导入 CSV。")
P(doc, "导入 CSV 报缺列：程序按列名匹配，表头必须是原始观测的列名，缺哪一列会直接提示列名；"
       "如果表格已是 36 个特征列，也能直接识别。")
P(doc, "杀毒软件拦截：程序未经代码签名，个别杀软会对新编译的 exe 报警，"
       "选择“允许”即可；源码在仓库里，可以自行重新编译核对。")
P(doc, "数字与网页上看到的不一致：本应用的输入是模式场（CAMS）与再分析（ERA5）数据，"
       "与国控站实测存在系统性偏差，实测样本上平均低约 45%；"
       "拿来做横向比较时请用同一口径的数据。")

# ==================================================================
# 第三部分　项目总结
# ==================================================================
doc.add_page_break()
H(doc, "三　项目总结", 1)

H(doc, "3.1　主要难点与处理", 2)
P(doc, "这一阶段真正的难点不在建模，而在“把模型搬出实验室”。四个阶段遇到的问题里，"
       "最难的三件事都发生在交付环节，见表 5。")

CAP(doc, "表 5　交付阶段的主要技术难点与处理方式")
TBL(doc,
    ["难点", "现象", "处理方式"],
    [["模型不能带依赖",
      "joblib 依赖 scikit-learn + scipy，打包后目录超过 200 MB，突破 100 MB 上限",
      "导出为 npz：树结构存扁平数组（children、feature、threshold、value 加每棵树的偏移），"
      "线性模型存系数与标准化参数，推理改为纯 numpy"],
     ["导出后预测对不上",
      "首次校验最大偏差 31.38，集中在深层样本",
      "两个原因：树内 children 是局部下标，拼成扁平数组后回溯要加偏移；"
      "sklearn 训练用 float32，阈值也落在 float32 网格上，阈值按 float32 存、推理时先转 float32 再比较"],
     ["界面文字整片消失",
      "ttk 控件全部只剩 4 像素宽，反复调列宽无效",
      "Tk 的字体字号必须是整数，写成 9.5 会让控件请求宽度退化；全部改为整数后恢复"],
     ["图表时间轴报错",
      "matplotlib 抛 'value' must be an instance of str or bytes",
      "字符串时间与 Timestamp 混用导致 x 轴被当成分类轴，绘图前统一 pd.to_datetime"],
     ["窗口在小屏被裁",
      "固定 1280×860 的窗口在 1296×898 的屏幕上超出边界",
      "改为按 winfo_screenwidth/height 自适应，取 min(1240, 屏宽−40) 与 min(840, 屏高−80)"],
     ["安装包体积",
      "onedir 未压缩 106.3 MB",
      "Inno Setup 用 lzma2 最大压缩 + 固实压缩，并剔除 scipy、sklearn、IPython 等未用依赖，最终 36.2 MB"]],
    [3.2, 5.6, 7.6], ["l", "l", "l"], size=9)

P(doc, "这些问题的共同点是：错误现象离原因很远。预测对不上看起来像模型转写错了，"
       "实际是数组下标与浮点精度两个细节；界面文字消失看起来像布局压缩，实际是字体参数类型。"
       "处理办法都是同一条——把可疑环节单独拆出来做最小验证，用可观测的差值定位，而不是靠猜。")

H(doc, "3.2　局限", 2)
P(doc, "第一，时间与空间覆盖都窄。训练数据只覆盖 2026 年 8 月末到 12 月初、南宁市中心一个点，"
       "换城市、换季节都需要重新训练，不能直接迁移。")
P(doc, "第二，输入是模式场而非实测。Open-Meteo 的空气质量数据来自 CAMS 模式，"
       "与国控站实测相比系统性偏低（样本上约 45%），模型学到的是“模式场到实况”的映射，"
       "这个映射在重污染时最不可靠。")
P(doc, "第三，高浓度端系统性低估。测试集上浓度超过 60 μg/m³ 的样本普遍预测偏低，"
       "案例里实测 70.1、预测 51.1 就是典型。原因是树模型的分段常数输出天然向均值收缩，"
       "而峰值样本在训练集中占比很低（不足 3%）。界面用超标概率部分补偿了这个缺陷，"
       "但没有从根本上解决。")
P(doc, "第四，提前量固定为 3 小时。模型不接受其他提前量，也不给出预测区间；"
       "要做 6 小时或多步预测需要另训模型。")
P(doc, "第五，安装包未做代码签名，首次运行可能触发杀软提示；向导界面为英文。"
       "这两点不影响功能，但影响首次使用的观感。")

H(doc, "3.3　扩展功能的用途", 2)
P(doc, "交付的应用除了“必需项”，还做了几处扩展。它们不是装饰，各自对应一个具体的使用场景，见表 6。")

CAP(doc, "表 6　扩展功能与对应用途")
TBL(doc,
    ["扩展功能", "用途"],
    [["三种输入方式并存",
      "手动录入用于验证情景（“如果明天 PM2.5 到 80，3 小时后会是多少”）；导入 CSV 用于回溯评估；"
      "在线获取用于真实当前预测。三种方式共用同一套推理，避免结果口径不一致"],
     ["超标概率与预警建议",
      "把点预测补成风险判断。点估计偏低但概率高的情形（本案例 51.1 与 86%）正是需要预警的时候，"
      "只报浓度会漏掉"],
     ["输入数据偏离图",
      "把输入按训练集均值与标准差标准化，指出哪些输入是“训练时少见”的，"
      "提示使用者这次预测处在模型的插值区还是外推区"],
     ["特征依赖图",
      "回答“输入变一点结果会不会变”。若某特征几乎不影响输出，说明模型没有用上它，"
      "对判断输入质量与模型可信度有用"],
     ["内置回测与回测散点",
      "把 474 条测试集样本随程序打包，用户在任何机器上都能看到模型在真实数据上的误差分布，"
      "不必相信文档里的数字"],
     ["运行记录与导出",
      "留痕便于事后核对“这条预测是用哪份数据、什么时间做的”，导出后可并入值班记录或作业报告"],
     ["单目录绿色可用",
      "程序目录整体拷贝即可在另一台机器运行，适合实验室、机房等无法安装软件的场合"]],
    [4.6, 11.8], ["l", "l"], size=9)

H(doc, "3.4　小结", 2)
P(doc, "四次实践走完，最有价值的收获不是某一个模型的分数，而是两类判断力。"
       "一类是“选择”的判断：在验证集上，岭回归和极端随机树几乎打平（3.682 与 3.700），"
       "继续调参只换来 1% 的改进，真正有效的动作是换组合方式与换数据方案；"
       "在交付时，分数最高的配置（300 棵树 + 超标分类器）反而因为体积与依赖被放弃，"
       "选了 150 棵树的全量重训版本，误差还更小。")
P(doc, "另一类是“说清楚边界”的判断：模型在高浓度端低估，这不是可以靠调参掩盖的瑕疵，"
       "而是必须写进手册、画进散点图、用概率项补偿的事实。把这一点讲明白，"
       "比把 MAE 从 4.06 降到 4.00 更有用——用的人知道什么时候该信它，什么时候该看实测。")
P(doc, "交付物最终落在三样东西上：一个可复现的仓库（四阶段分目录、每目录有 README、脚本可单独重跑）、"
       "一个 36.2 MB 的安装包（向导可选路径、可选桌面快捷方式、可卸载），"
       "以及一份把“做了什么、怎么用、哪里不行”都写下来的报告。")

doc.save(OUT)
print("已生成：", OUT)