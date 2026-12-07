# -*- coding: utf-8 -*-
"""
生成《数据集报告》DOCX（项目实践二）。
读取 outputs/tables 与 outputs/figures_eda 的既有结果，排版为学术体例报告。
运行：python src/build_dataset_report.py
输出：../南宁市PM2.5预测数据集报告.docx（与项目目录同级，按需修改 OUT 常量）
"""

import os

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # 项目根
FIG = os.path.join(BASE, "outputs", "figures_eda")
OUT = os.path.join(os.path.dirname(BASE), "南宁市PM2.5预测数据集报告.docx")

SONG, HEI, KAI = "宋体", "黑体", "楷体"
EN = "Times New Roman"


# ------------------------------ 基础排版 ------------------------------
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
    r = p.add_run(text)
    set_run(r, size=size, bold=bold)
    return p


def H(doc, text, level=1):
    p = doc.add_paragraph(style=f"Heading {level}")
    r = p.add_run(text)
    set_run(r, size={1: 16, 2: 14, 3: 12}[level], bold=True, cn=HEI)
    return p


def CAP(doc, text):
    p = doc.add_paragraph(style="Caption")
    r = p.add_run(text)
    set_run(r, size=10.5)
    return p


def set_cell_borders(cell, edges):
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


def TBL(doc, headers, rows, widths, aligns, size=10.5):
    """三线表：表头浅灰、表头下细线、行不跨页、首行重复。"""
    t = doc.add_table(rows=1, cols=len(headers))
    t.autofit = False
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    tbl_borders(t)
    tblPr = t._tbl.tblPr
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tblPr.append(layout)

    hdr = t.rows[0]
    trPr = hdr._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))
    trPr.append(OxmlElement("w:cantSplit"))
    for i, h in enumerate(headers):
        c = hdr.cells[i]
        c.width = Cm(widths[i])
        c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        shade(c)
        set_cell_borders(c, {"top": 8, "bottom": 4})
        p = c.paragraphs[0]
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.0
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_run(p.add_run(h), size=size, bold=True)

    for row in rows:
        r = t.add_row()
        trPr = r._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))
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
            set_run(p.add_run(str(val)), size=size)
    return t


def PICP(doc, name, cap, width=13.6):
    doc.add_picture(os.path.join(FIG, name), width=Cm(width))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.paragraphs[-1].paragraph_format.first_line_indent = Pt(0)
    doc.paragraphs[-1].paragraph_format.line_spacing = 1.0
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
    r4 = par.add_run("1")
    set_run(r4, size=10.5)
    r5 = par.add_run()
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    r5._r.append(end)


def page_start(section, start=1):
    sectPr = section._sectPr
    pg = OxmlElement("w:pgNumType")
    pg.set(qn("w:start"), str(start))
    sectPr.append(pg)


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
p = P(doc, "数据集报告", indent=False, size=16, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, after=10)
p.runs[0]._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), HEI)
p = P(doc, "——多源数据质量检查、整合、探索性分析与数据集构建", indent=False, size=12,
      align=WD_ALIGN_PARAGRAPH.CENTER, after=40)
p.runs[0]._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), KAI)

for line in ("《机器学习实战》项目实践（二）",
             "姓名：【姓名】　　学号：【学号】",
             "代码仓库：https://github.com/oilleelssq-wq/nanning-pm2.5",
             "完成日期：2026 年 12 月 7 日"):
    p = P(doc, line, indent=False, size=12, align=WD_ALIGN_PARAGRAPH.CENTER, before=8)

# 目录
doc.add_section(WD_SECTION.NEW_PAGE)
p = P(doc, "目　　录", indent=False, size=16, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, after=12)
p.runs[0]._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), HEI)
tp = doc.add_paragraph()
tp.paragraph_format.first_line_indent = Pt(0)
tp.paragraph_format.line_spacing = 1.0
add_field(tp, 'TOC \\o "1-2" \\h \\z \\u')
P(doc, "（目录为动态域，在 Word 中右键选择“更新域”即可生成页码）", indent=False, size=9,
  align=WD_ALIGN_PARAGRAPH.CENTER, before=10)

# 正文
body = doc.add_section(WD_SECTION.NEW_PAGE)
page_start(body, 1)
for s in (sec, doc.sections[1]):
    s.footer.is_linked_to_previous = False
fp = body.footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
add_field(fp, " PAGE ")

# 一、数据质量与整合
H(doc, "1　数据质量与整合", 1)
P(doc, "本报告沿用项目实践一确定的题目：以南宁市城区（22.8170°N，108.3665°E）为研究范围，"
       "用多源数据预测未来 3 小时 PM2.5 浓度。本阶段不再重新选题，而是对已采集的三源数据"
       "做质量检查、口径统一与整合，并在整合结果上开展探索性分析，最终形成可供后续建模使用的数据集。"
       "除特别说明外，时间均为 Asia/Shanghai 时区的整点时刻，浓度为 μg/m³。")

H(doc, "1.1　数据源盘点与任务匹配", 2)
P(doc, "三个数据源共 4753 条记录，覆盖 2026 年 8 月 31 日至 12 月 7 日共 2376 个整点，具体情况见表 1。")
CAP(doc, "表 1　数据源盘点")
TBL(doc,
    ["数据源", "记录数", "覆盖范围", "关键字段", "在任务中的作用"],
    [["S1 Open-Meteo 空气质量接口", "2376", "2026-08-31 00:00—12-07 23:00（逐小时）",
      "pm2_5、pm10、co、no2、so2、o3、us_aqi",
      "目标变量 pm2_5 的唯一来源；同时提供同源气态污染物与颗粒物作为辅助输入"],
     ["S2 Open-Meteo 历史气象接口", "2376", "同上",
      "temperature、humidity、dew_point、precipitation、pressure、wind_speed、wind_direction、cloud_cover",
      "提供扩散条件与湿清除条件，是主要外生输入"],
     ["S3 中国天气网实况接口", "1", "2026-12-07 14:53 采集，观测时刻 14:35",
      "气温、湿度、风向、风力、气压、能见度、天气现象、AQI 与 PM2.5 分指数",
      "提供独立于 S1 的站点观测，用于交叉核验与代表性判断"]],
    [3.6, 1.4, 3.4, 4.0, 3.2], ["c", "c", "l", "l", "l"], size=10)

P(doc, "对照开题报告的任务需要，实际取得的数据基本可用。目标侧，S1 提供逐小时 pm2_5，可直接构造"
       "t+3 小时标签，可用样本 2370 条，足以支撑常规回归与树模型的训练和验证；输入侧，污染物、气象、"
       "时间三类信息齐备，能够刻画惯性、扩散与日变化三条主要路径。仍有两处缺口需要在报告中限定："
       "一是 S1 的 pm2_5 来自模式融合产品而非地面站点实测，城区近地面浓度可能被系统性低估，"
       "只能借助 S3 做一次性核对，不能作为连续标签源；二是缺少边界层高度、能见度等直接反映混合层厚度的"
       "要素，只能用风速、气压、气温露点差间接刻画静稳条件。因此本阶段维持三源、不扩充数据，"
       "而是把口径限制写入结论边界。")

H(doc, "1.2　质量检查规则与结果", 2)
P(doc, "按主键、时间、完整性、取值范围、内部一致性、格式与单位、整行重复七个方面设置规则 T1—T7，"
       "对 S1、S2 全量记录和 S3 单条记录逐项检查，结果见表 2。")
CAP(doc, "表 2　质量检查规则与结果")
TBL(doc,
    ["规则", "对象", "检查方法", "检出", "结论"],
    [["T1 主键唯一性", "S1、S2", "按 time 统计重复条数", "0", "通过"],
     ["T2 时间连续性", "S1、S2", "生成整点序列与实际时间戳比对", "0", "通过，无缺小时"],
     ["T3 完整性", "S1、S2、S3", "逐字段统计空值", "0", "通过"],
     ["T4 取值范围", "S1、S2", "对照物理上下限逐字段判定", "0", "通过，无负浓度、无超量程"],
     ["T5 内部一致性", "S1、S2", "PM2.5≤PM10、露点≤气温", "0", "通过"],
     ["T5 内部一致性", "S1", "由 PM2.5 反算 US AQI 与接口字段比对（容差 1）", "2255",
      "偏差中位 16、最大 124，属口径差异"],
     ["T6 格式与单位", "S3", "逐字段核对类型与量纲", "4",
      "风向为中文文本、风力为“N 级”、观测时刻为 HH:MM、仅有分指数无浓度"],
     ["T6 格式与单位", "S2", "检查风向 0—360 循环量端点", "9", "360° 与 0° 同义，需归一"],
     ["T7 整行重复", "S1、S2", "全字段比对", "0", "通过"]],
    [2.9, 2.0, 5.4, 1.2, 4.1], ["l", "c", "l", "r", "l"], size=10)

P(doc, "结构性检查全部通过：两源均无重复时间戳、无缺失小时、无空值，也没有 PM2.5 大于 PM10 或露点高于气温的"
       "逻辑错误。问题集中在取值口径与格式约定两处。T5 的 2255 条 AQI 偏差需要说明：接口返回的 us_aqi 取"
       "细颗粒物、可吸入颗粒物、臭氧、二氧化氮、二氧化硫、一氧化碳六个分指数中的最大值，而反算只用了 PM2.5 "
       "一个分指数，两者不同源，偏差属定义差异而非记录错误，其中位偏差 16、最大偏差 124 与臭氧在午后的高值"
       "时段吻合。处理方式是不把 us_aqi 当作标签或评价口径，仅作参考特征保留，并在字段说明中标注其计算方式；"
       "评价统一改为按 GB 3095—2012 由 PM2.5 浓度折算的分级与 35 μg/m³ 阈值。")

H(doc, "1.3　清洗规则与处理前后变化", 2)
P(doc, "针对检出问题设置六条清洗规则，原则是最小干预：能通过口径转换解决的，不改动原始数值；"
       "确实属于无效或不可计算的记录，才删除。规则与影响范围见表 3。")
CAP(doc, "表 3　清洗规则与影响记录数")
TBL(doc,
    ["规则", "内容", "影响记录数", "处理方式"],
    [["R1", "风向端点归一（360°→0°）", "9", "改写为 0°，供正余弦编码使用"],
     ["R2", "S3 口径转换", "1", "中文风向映射为角度、风力等级转数值、观测时刻改为完整时间戳、分指数按 HJ 633—2012 换算浓度"],
     ["R3", "极低值标记", "27", "保留原值，另设 flag_clean_air 标记"],
     ["R4", "时间戳格式统一", "0", "全部记录已为 ISO 8601，统一声明为 Asia/Shanghai 本地时间"],
     ["R5", "整行去重", "0", "按全字段比对，无重复行"],
     ["R6", "滞后边界处理", "48", "删除序列起始无法计算 48 小时滞后的行，占 2.0%"]],
    [1.2, 4.2, 2.0, 8.2], ["c", "l", "c", "l"], size=10)

P(doc, "R3 的判定依据需要交代。南宁雨季清洁时段的 PM2.5 可低至 1 μg/m³ 量级，27 条低于 3 μg/m³ 的记录与"
       "同期降水、高风速时段对应，属真实观测；若按异常值删除，会截断分布左尾、抬高均值，反而造成偏差，"
       "因此保留原值并加标记，由后续建模决定是否剔除或降权。R6 只在用到 48 小时滞后的方案中生效，"
       "滞后特征必须来自真实历史，不用插值或均值填充伪造；仅需 3 小时滞后的方案只损失起始 3 行。"
       "四条典型记录的处理前后变化见表 4。")
CAP(doc, "表 4　清洗处理前后实例")
TBL(doc,
    ["规则", "字段", "处理前", "处理后", "依据"],
    [["R1", "wind_direction", "2026-09-08 03:00 取值 360", "取值 0", "0° 与 360° 表示同一方位"],
     ["R2", "wind_dir / aqi_pm25 / obs_time", "西风、2 级、分指数 29、14:35", "270°、风力 2 级、20.3 μg/m³、2026-12-07 14:35:00",
      "中文方位映射为角度；分指数按 HJ 633—2012 分段线性换算"],
     ["R3", "pm2_5", "2026-09-01 08:00 取值 2.3", "保留 2.3，flag_clean_air=1", "属真实清洁时段观测，删除会扭曲分布"],
     ["R6", "pm25_lag48", "序列前 48 行无法计算 48 小时滞后", "删除 48 行", "滞后必须取自真实历史，不做填充"]],
    [1.2, 3.3, 4.3, 4.0, 4.2], ["c", "l", "l", "l", "l"], size=9.5)

H(doc, "1.4　多源整合与匹配核查", 2)
P(doc, "三个数据源的分工是：S1 提供目标与同源污染物，S2 提供同一时刻的气象条件，S3 提供一次独立站点观测。"
       "S1 与 S2 同属 Open-Meteo，时间轴、时区一致，以整点时间戳 time 为键做内连接即可；S3 是单次快照，"
       "以观测时刻向下取整到小时与整点序列对齐。匹配结果见表 5。")
CAP(doc, "表 5　匹配统计")
TBL(doc,
    ["匹配对象", "匹配键", "匹配方式", "左表", "右表", "匹配成功", "未匹配"],
    [["S1 × S2", "time（整点时间戳）", "内连接", "2376", "2376", "2376", "0"],
     ["S3 × 整点序列", "obs_time 精确相等", "精确匹配", "1", "2376", "0", "1"],
     ["S3 × 整点序列", "obs_time 向下取整到小时", "最近整点匹配", "1", "2376", "1", "0"]],
    [2.6, 4.4, 2.8, 1.4, 1.4, 1.8, 1.6], ["l", "l", "l", "c", "c", "c", "c"], size=10)

P(doc, "S1 与 S2 全部 2376 条一一匹配，无未匹配记录，原因是两源的采集参数（城市中心坐标、时区、起止日期）"
       "完全一致且同为整点采样。S3 的未匹配记录只有一条，原因是站点观测时刻 14:35 不在整点上，"
       "精确匹配必然失败；改用“向下取整到小时”的规则后匹配到 14:00，时间偏差 35 分钟，"
       "该记录作为一次性质控样本使用，不进入训练集。这一例也说明 S3 这类实况快照不能作为连续标签源："
       "它的采集时刻由接口实时返回，与整点序列天然错位，且样本量不足以支撑学习。")
P(doc, "合并后按 time 分组计数，最大值为 1，行数与 S1 相同，说明没有因一对多关系重复生成样本。"
       "取 2026-12-07 14:00 一条整合样本回溯其原始记录，见表 6。")
CAP(doc, "表 6　一条整合样本对应的原始记录（2026-12-07 14:00）")
TBL(doc,
    ["字段", "来源", "原始值", "整合后取值", "说明"],
    [["pm2_5", "S1 空气质量", "11.2", "11.2", "直接沿用"],
     ["pm10", "S1 空气质量", "14.2", "14.2", "直接沿用"],
     ["co", "S1 空气质量", "173.0", "173.0", "直接沿用"],
     ["no2", "S1 空气质量", "2.5", "2.5", "直接沿用"],
     ["so2", "S1 空气质量", "2.7", "2.7", "直接沿用"],
     ["o3", "S1 空气质量", "87.0", "87.0", "直接沿用"],
     ["us_aqi", "S1 空气质量", "44.0", "44", "多污染物最大分指数，仅作参考特征"],
     ["temperature", "S2 历史气象", "30.0", "30.0", "直接沿用"],
     ["humidity", "S2 历史气象", "59.0", "59.0", "直接沿用"],
     ["dew_point", "S2 历史气象", "21.0", "21.0", "直接沿用"],
     ["precipitation", "S2 历史气象", "0.0", "0.0", "直接沿用"],
     ["pressure", "S2 历史气象", "999.7", "999.7", "直接沿用"],
     ["wind_speed", "S2 历史气象", "11.8", "11.8", "直接沿用"],
     ["wind_direction", "S2 历史气象", "203.0", "203", "直接沿用"],
     ["cloud_cover", "S2 历史气象", "74.0", "74.0", "直接沿用"],
     ["obs_pm25", "S3 站点实况", "分指数 29", "20.3", "由分指数按 HJ 633—2012 换算"],
     ["obs_temp", "S3 站点实况", "29.1", "29.1", "与 S2 同时刻 30.0 ℃ 相差 −0.9 ℃"]],
    [3.4, 3.2, 2.8, 3.2, 5.0], ["l", "l", "c", "c", "l"], size=9.5)

P(doc, "该样本上 S1 给出 11.2 μg/m³，S3 换算得到 20.3 μg/m³，两者相差 9.1 μg/m³，相对偏差 44.8%，"
       "方向与“模式产品低估城区近地面浓度”的预期一致。由于只有一个时点可比，这一偏差只作为口径提示，"
       "不足以校正整条序列；相应的处理是把 S1 序列定位为“城市尺度逐小时浓度”，不表述为具体站点实测值，"
       "并在结论中提示绝对精度存在系统偏差、相对变化与时段判断更可靠。")

# 二、EDA
H(doc, "2　探索性数据分析", 1)
P(doc, "以整合后的 2376 个整点为分析对象，从样本分布、分组差异、变量关系、时间变化和数据覆盖五个方面"
       "提出六个问题，每个问题用图表与统计量回答。图形均由 src/stage2_eda.py 生成，统计量保存在 "
       "outputs/tables/eda_stats.json。")

H(doc, "2.1　问题一：浓度水平与分布形态如何", 2)
PICP(doc, "q1_distribution.png", "图 1　PM2.5 逐小时浓度分布与空气质量等级构成")
P(doc, "样本均值 18.71、中位数 15.2、标准差 12.6，P95 为 45.1，最大值 73.6，最小值 0.8，偏度 1.46。"
       "按 GB 3095—2012 折算的等级中，优 2121 小时占 89.3%，良 255 小时占 10.7%，没有轻度及以上污染时段；"
       "若以 35 μg/m³ 为阈值，超标样本 256 小时，占 10.8%。分布明显右偏，均值高于中位数 3.5 μg/m³，"
       "高值只是少数时段。这意味着以均方误差为损失的模型会优先压低整体误差，把峰值报低，"
       "而峰值恰是预警最关心的部分，因此需要在数据集层面提高峰值样本的权重。")

H(doc, "2.2　问题二：日内与周内是否存在系统性差异", 2)
PICP(doc, "q2_diurnal.png", "图 2　PM2.5 的日内变化（均值与 25—75 分位带）与周内分布")
P(doc, "日内曲线在 23 时达到峰值 24.12 μg/m³，15 时降至谷值 12.79，峰谷比 1.89；夜间（22—05 时）均值 22.97，"
       "午后（12—16 时）均值 12.93，前者接近后者的 1.8 倍。周内七天均值在 17.03（周日）至 20.11（周三）之间，"
       "极差仅 3.09 μg/m³，且没有单调的周末效应。可见日变化是这一序列的主结构，周变化很弱，"
       "小时特征必须显式进入特征集，而以“工作日/周末”划分子集并不会带来明显的同质性改善。"
       "同时，夜间浓度高、白天低，若服务对象是日间户外活动，夜间样本会拉低模型在白天的适配度，"
       "这为按服务时段切分数据集提供了依据。")

H(doc, "2.3　问题三：气象条件如何影响浓度", 2)
PICP(doc, "q3_weather.png", "图 3　风速、湿度分箱平均浓度与风向下的浓度分布")
P(doc, "与浓度的相关系数依次为：风速 −0.478、湿度 +0.338、气温 −0.126、气压 +0.072、降水 −0.052。"
       "风速是最强因子，0—2 km/h 区间均值 31.57 μg/m³，14—25 km/h 区间降至 11.31，相差近 2.8 倍；"
       "湿度呈现相反的吸湿增长效应，0—50% 区间均值 11.47，90—100% 区间升至 24.53。静风（低于 2 km/h）"
       "共 96 小时，是累积过程的高发条件。降水小时 461 个，占 19.4%，降水时均值 15.34，无降水时 19.52，"
       "湿清除作用存在但幅度有限。风向的极坐标图显示高值集中在偏东与偏南方向，与城区及下风向相对位置一致。"
       "这两条主控路径决定了风速与湿度必须是核心输入，风速还需拆分为东西、南北分量，以便模型识别输送方向。")

H(doc, "2.4　问题四：时间依赖有多长", 2)
PICP(doc, "q4_temporal.png", "图 4　PM2.5 序列自相关结构与月均浓度变化")
P(doc, "自相关系数在 1 阶为 0.9703、3 阶 0.8467、24 阶 0.5224、48 阶 0.3763，衰减缓慢，说明过程具有较强的"
       "持续性记忆。月度均值从 8 月的 13.56 升到 9 月的 20.30，10 月 18.61、11 月 17.30、12 月（前 7 天）19.09，"
       "秋季整体高于夏末。以 35 μg/m³ 为阈值识别连续过程，共 31 段，平均持续 8.26 小时，最长 17 小时，"
       "累计 256 小时。3 小时预测窗口完全落在典型过程尺度之内，短滞后足以捕捉主要惯性；"
       "24 小时与 48 小时自相关仍有 0.52 与 0.38，提示长记忆可能携带额外信息，但是否真的带来增益需要用数据验证，"
       "不能仅凭自相关推断。过程平均持续 8 小时也说明高值往往成段出现，加权应面向时段而非孤立点。")

H(doc, "2.5　问题五：污染物之间如何协同", 2)
PICP(doc, "q5_pollutants.png", "图 5　PM10 与 PM2.5 的关系及臭氧、二氧化氮的日变化")
P(doc, "PM2.5 与 PM10 的相关系数达 0.994，PM2.5/PM10 中位比值 0.959，说明本地颗粒物以细颗粒为主，"
       "粗颗粒贡献很小；NO2 与 CO 的相关系数分别为 0.779 与 0.600，反映机动车与燃烧源的共同影响；"
       "臭氧为负相关 −0.305，其峰值出现在 15 时（123.3 μg/m³），二氧化氮峰值在 23 时（22.6），"
       "两者相位相反，对应白天光化学生成、夜间累积与滴定。us_aqi 与按 PM2.5 折算的 AQI 之差中位为 10，"
       "差值大于 10 的有 1133 小时，再次印证 1.2 节的口径判断。臭氧的反相特征可作为时段指示变量，"
       "也说明不宜把臭氧与颗粒物简单合并为一个“污染程度”指标。")

H(doc, "2.6　问题六：数据覆盖是否足以支撑结论", 2)
PICP(doc, "q6_coverage.png", "图 6　全时段浓度序列与两源同时刻对比")
P(doc, "时间覆盖完整：2026-08-31 00:00 至 12-07 23:00 连续 2376 小时，缺失 0 小时，无中断。"
       "空间与口径代表性有限：S1 为城市中心单点，S3 只有 1 个时点，两源在该时点相差 9.1 μg/m³（44.8%）；"
       "季节上只覆盖夏末至初冬，缺少春季沙尘与隆冬重污染过程。因此后续结论应表述为“该时段、该城市尺度"
       "格点上的 3 小时预测能力”，不外推到全年或其他城市，也不用于判断某监测站的达标情况。")

H(doc, "2.7　发现对候选数据集设计的影响", 2)
P(doc, "上述结果中，有两项直接改变了候选数据集的设计。第一项是问题四的长记忆结构：24 阶与 48 阶自相关"
       "仍有 0.52 与 0.38，若只用 1—3 小时滞后，模型无法利用过程的前史，因此增设“长记忆集”，"
       "在短滞后之外加入 6、12、24、48 小时滞后、6 与 24 小时滚动均值及 24 小时波动，"
       "同时保留不加长滞后的基础集作为对照，以便用同一模型检验长记忆究竟是信息还是噪声。"
       "第二项是问题一的峰值稀缺与问题二的日变化：超标样本仅 10.8%，常规损失函数会把峰值报低，"
       "因此增设“峰值加权集”，对 35 μg/m³ 以上样本加权 3 倍；夜间浓度显著高于午后、"
       "而预警服务面向白天户外活动，因此增设“日间集”，只保留 06:00—22:00 的样本。"
       "此外，问题三显示降水时段浓度系统性偏低、机理不同，据此增设“干期集”用于机理一致性检验；"
       "冷启动集则来自“新站点无历史序列”的现实约束，与探索性分析无直接关系，作为能力边界单独保留。")

# 三、候选方案比较
H(doc, "3　候选方案比较", 1)
P(doc, "围绕同一预测任务，按“样本范围、输入信息、数据处理规则”三个维度生成六套有实质差异的候选数据集，"
       "统一以 t 时刻为特征时点、t+3 小时为标签，按时间顺序 80/20 切分。汇总见表 7。")
CAP(doc, "表 7　六套候选数据集汇总")
TBL(doc,
    ["方案", "调整内容", "设计依据", "特征", "样本", "覆盖率", "≥35 占比", "训练/测试"],
    [["C1 基础集", "1/2/3 小时滞后 + 同期污染物与气象 + 时间特征", "以最少特征覆盖惯性、扩散与日变化", "36", "2370", "99.7%", "10.8%", "1896/474"],
     ["C2 长记忆集", "C1 再加 6/12/24/48 小时滞后、6 与 24 小时滚动均值、24 小时波动", "问题四显示 24、48 阶自相关仍达 0.52、0.38", "44", "2325", "97.9%", "11.0%", "1860/465"],
     ["C3 同期集", "去掉全部滞后与滚动特征，仅用 t 时刻观测", "验证无历史序列时（新站点冷启动）的水平", "30", "2373", "99.9%", "10.8%", "1898/475"],
     ["C4 峰值加权集", "C1 样本不变，35 μg/m³ 以上样本权重 3 倍", "问题一显示超标样本仅 10.8%，需提高等效占比", "36", "2370", "99.7%", "26.6%", "1896/474"],
     ["C5 日间集", "C1 特征，仅保留 06:00—22:00 样本", "问题二显示夜间浓度显著偏高，与服务时段不符", "36", "1681", "70.7%", "8.2%", "1344/337"],
     ["C6 干期集", "C1 特征，剔除降水小时（461 个）", "问题三显示湿清除时段机理不同", "36", "1910", "80.4%", "12.5%", "1528/382"]],
    [2.0, 4.4, 3.9, 1.0, 1.1, 1.2, 1.3, 1.6], ["l", "l", "l", "c", "c", "c", "c", "c"], size=9)

P(doc, "各方案的覆盖范围与目标分布变化可以分三类看。第一类只改输入，不动样本：C1、C2、C3 的样本量分别为 2370、"
       "2325、2373，差异来自滞后阶数对序列首端的截断，C2 因 48 小时滞后损失前 48 行，覆盖率由 99.7% 降到 97.9%，"
       "被剔除的恰是 8 月最后两天浓度最低的一段，目标均值由 18.73 升到 18.88；C3 不需要滞后，样本最全，"
       "目标均值 18.72 与全样本几乎一致。第二类只改权重：C4 的样本、特征与 C1 完全相同，"
       "但加权后 35 μg/m³ 以上样本的等效占比由 10.8% 升到 26.6%，目标分布的形状不变、权重改变，"
       "这使误差指标更多反映峰值表现而不是整体均值。第三类改样本范围：C5 保留 1681 行，覆盖率 70.7%，"
       "由于夜间高值段被剔除，目标均值降到 17.44、P95 由 45.1 降到 40.4、超标占比降到 8.2%；"
       "C6 保留 1910 行，覆盖率 80.4%，剔除降水时段后目标均值升到 19.46、P95 升到 46.4、超标占比升到 12.5%，"
       "说明降水既降低浓度也改变了样本构成。")

H(doc, "3.1　可用性验证", 2)
P(doc, "为判断方案差异是否真实有效，用同一模型（梯度提升树，200 轮、学习率 0.06、随机种子 42）在 C1—C4 上"
       "按各自的时间切分训练与测试，并给出持续性基线（直接用 t 时刻浓度预测 t+3 时刻）。本步不追求最优精度，"
       "只用于检验数据集可用性与方案差异，结果见表 8 与图 7。")
CAP(doc, "表 8　四套候选数据集在同一模型下的误差对比")
TBL(doc,
    ["候选集", "特征数", "训练/测试", "MAE", "RMSE", "高浓度段 MAE", "持续性基线 MAE"],
    [["C1 基础集", "36", "1896/474", "4.062", "5.910", "10.350", "4.839"],
     ["C2 长记忆集", "44", "1860/465", "4.347", "6.178", "10.529", "4.865"],
     ["C3 同期集", "30", "1898/475", "4.542", "6.336", "10.765", "4.831"],
     ["C4 峰值加权集", "36", "1896/474", "4.090", "5.938", "8.949", "4.839"]],
    [3.4, 1.9, 2.6, 2.2, 2.2, 2.6, 3.1], ["l", "c", "c", "r", "r", "r", "r"], size=10)
PICP(doc, "candidate_validation.png", "图 7　四套候选数据集的整体误差与高浓度段误差", width=12.4)

P(doc, "四点结论。其一，四套方案的误差均低于持续性基线，说明特征确实提供了增量信息，数据集可用于建模。"
       "其二，长记忆集没有带来增益，整体 MAE 由 4.062 升到 4.347，高浓度段也小幅变差。原因是新增的 6—48 小时"
       "滞后与滚动均值同 1—3 小时滞后、3 小时滑动均值高度共线，在 1860 条训练样本上主要增加了方差；"
       "问题四中 0.52 与 0.38 的自相关是边际相关信息，被短滞后吸收后余量不足以抵消模型复杂度上升。"
       "这是一项负结果，但结论明确：在现有样本量下不必为长记忆付出 48 行样本与 8 个特征的代价。"
       "其三，同期集最差，MAE 4.542，比基础集高 0.48，说明短时惯性是核心信息，同时给出冷启动场景的"
       "能力上限约为 4.5 μg/m³ 量级。其四，峰值加权集整体误差只上升 0.028，但高浓度段 MAE 由 10.350 降到 8.949，"
       "降幅 13.5%，符合“以少量整体精度换峰值精度”的设计意图，说明加权是本任务中成本最低的调整手段。")

H(doc, "3.2　入选数据集与用途", 2)
P(doc, "综合探索性分析与验证结果，后续建模以基础集（C1）为主用数据集：36 个特征、2370 条样本，"
       "覆盖 99.7% 的可建模时段，目标分布与全样本一致，在同模型对比中误差最低，且特征量最小、可解释性最好。"
       "长记忆集（C2）不入选，其负结果已记录，待样本量扩大后可重新检验；干期集（C6）不入选，"
       "剔除降水会改变目标分布，与全年连续预警的业务定义不符，仅作为机理分析的备查数据保留。"
       "另保留三套辅助数据集，各自回答一个不同的问题：峰值加权集（C4）回答“预警场景下峰值能否报准”，"
       "日间集（C5）回答“日间户外服务时段的精度是否更高”，冷启动集（C3）回答“新站点缺乏历史序列时的可用精度”。"
       "四套数据集合计覆盖“基准能力、峰值能力、时段适配、冷启动”四个维度，后续实践可在这四个维度上分别报告结果。")

# 四、最终数据集说明
H(doc, "4　最终数据集说明", 1)
H(doc, "4.1　保存形式与文件内容", 2)
P(doc, "数据以 CSV 保存（UTF-8 带 BOM，便于直接用 Excel 打开核对），每套数据集同时提供全集、训练集与测试集，"
       "字段说明与划分记录单独成表，文件清单见表 9。")
CAP(doc, "表 9　最终数据集文件清单")
TBL(doc,
    ["文件", "规模", "内容"],
    [["dataset_main.csv", "2370 行 × 41 列", "主用数据集全集（基础集 C1）"],
     ["dataset_main_train.csv / dataset_main_test.csv", "1896 行 / 474 行", "按时间顺序 80/20 切分"],
     ["dataset_peakweighted*.csv", "2370 行 × 42 列", "峰值加权集，多一列 sample_weight"],
     ["dataset_daytime*.csv", "1681 行 × 41 列", "日间集，仅 06:00—22:00"],
     ["dataset_coldstart*.csv", "2373 行 × 35 列", "冷启动集，无滞后与滚动特征"],
     ["data_dictionary.csv", "41 行 × 5 列", "逐字段的类型、单位、说明与来源"],
     ["split_log.csv", "8 行 × 9 列", "各数据集训练/测试的时间范围、样本数与目标统计"]],
    [5.6, 3.6, 6.4], ["l", "c", "l"], size=9.5)

H(doc, "4.2　字段说明", 2)
P(doc, "主用数据集共 41 列，由 1 个时间键、30 个输入特征、6 个滞后特征、3 个标签列和 1 个划分列组成，"
       "按用途分组说明见表 10，逐字段的完整字典见 data_dictionary.csv。")
CAP(doc, "表 10　主用数据集字段分组说明")
TBL(doc,
    ["分组", "字段", "单位", "用途与说明"],
    [["时间键", "time", "—", "整点时间戳，Asia/Shanghai，合并与切分的依据"],
     ["目标同源污染物", "pm2_5、pm10、co、no2、so2、o3", "μg/m³", "当前小时浓度，反映排放强度与颗粒物组成"],
     ["参考指标", "us_aqi", "无量纲", "接口提供的多污染物最大分指数，仅作参考特征，口径与 PM2.5 不同"],
     ["清洗标记", "flag_clean_air", "0/1", "浓度低于 3 μg/m³ 的极清洁时段标记（规则 R3）"],
     ["气象条件", "temperature、humidity、dew_point", "℃、%、℃", "反映热力条件与吸湿增长"],
     ["气象条件", "precipitation、pressure、cloud_cover", "mm、hPa、%", "反映湿清除、气压场与辐射条件"],
     ["气象条件", "wind_speed、wind_direction", "km/h、°", "反映扩散强度与输送方向"],
     ["时间特征", "hour、dow、month、is_weekend", "时、—、月、0/1", "刻画日变化、周变化与季节位置"],
     ["循环编码", "hour_sin、hour_cos、dow_sin、dow_cos、wind_dir_sin、wind_dir_cos", "—", "避免 23 时与 0 时、0° 与 360° 在数值上被割裂"],
     ["风矢量", "wind_u、wind_v", "km/h", "东西、南北向风分量，负值分别表示西风与北风输送"],
     ["派生量", "temp_dew_gap、is_raining", "℃、0/1", "气温露点差近似饱和程度；是否降水"],
     ["滞后特征", "pm25_lag1、pm25_lag2、pm25_lag3", "μg/m³", "前 1—3 小时浓度，承载短时惯性"],
     ["滞后特征", "pm25_diff1、pm25_diff3、pm25_roll3", "μg/m³", "变化量与近 3 小时滑动均值"],
     ["标签", "y", "μg/m³", "t+3 小时 PM2.5 浓度，建模目标"],
     ["标签", "y_grade、target_bin", "—、0/1", "按 GB 3095—2012 的分级；是否达到 35 μg/m³（供两阶段建模）"],
     ["划分", "split", "—", "train / test，按时间顺序切分，不参与建模"]],
    [2.4, 6.0, 2.4, 4.8], ["l", "l", "c", "l"], size=9)

H(doc, "4.3　数据划分方式", 2)
P(doc, "四套数据集统一采用按时间顺序切分，前 80% 为训练集、后 20% 为测试集，不随机打乱。原因是序列存在"
       "强自相关，随机切分会让测试样本的邻近时刻进入训练集，造成信息泄漏、虚高精度；按时间切分虽使测试集"
       "落在后段、目标均值略高，但更接近真实使用场景。各组的边界与样本数见表 11。")
CAP(doc, "表 11　数据划分记录")
TBL(doc,
    ["数据集", "划分", "时间范围", "样本数", "≥35 样本", "y 均值"],
    [["dataset_main", "train", "2026-08-31 03:00—11-18 02:00", "1896", "198", "18.59"],
     ["dataset_main", "test", "2026-11-18 03:00—12-07 20:00", "474", "58", "19.29"],
     ["dataset_coldstart", "train", "2026-08-31 00:00—11-18 01:00", "1898", "198", "18.58"],
     ["dataset_coldstart", "test", "2026-11-18 02:00—12-07 20:00", "475", "58", "19.27"],
     ["dataset_peakweighted", "train", "2026-08-31 03:00—11-18 02:00", "1896", "198", "18.59"],
     ["dataset_peakweighted", "test", "2026-11-18 03:00—12-07 20:00", "474", "58", "19.29"],
     ["dataset_daytime", "train", "2026-08-31 06:00—11-18 06:00", "1344", "105", "17.38"],
     ["dataset_daytime", "test", "2026-11-18 07:00—12-07 20:00", "337", "33", "17.68"]],
    [4.2, 1.6, 6.4, 1.6, 1.6, 1.6], ["l", "c", "l", "c", "c", "c"], size=9.5)

H(doc, "4.4　交付前核验", 2)
P(doc, "落盘后对四套全集逐项复核：时间键唯一、无空值、训练集与测试集时间不重叠，结果见表 12。")
CAP(doc, "表 12　数据集交付前核验")
TBL(doc,
    ["数据集", "行数", "列数", "重复时间戳", "空值", "训练集止", "测试集起", "时间不重叠"],
    [["dataset_main", "2370", "41", "0", "0", "2026-11-18 02:00", "2026-11-18 03:00", "是"],
     ["dataset_coldstart", "2373", "35", "0", "0", "2026-11-18 01:00", "2026-11-18 02:00", "是"],
     ["dataset_peakweighted", "2370", "42", "0", "0", "2026-11-18 02:00", "2026-11-18 03:00", "是"],
     ["dataset_daytime", "1681", "41", "0", "0", "2026-11-18 06:00", "2026-11-18 07:00", "是"]],
    [3.4, 1.3, 1.2, 1.8, 1.1, 2.8, 2.8, 1.9], ["l", "c", "c", "c", "c", "c", "c", "c"], size=9.5)

P(doc, "核验中曾发现一版数据集的空值数为 4648，原因是把仅有一个时点有效的 S3 核验列一并写入了候选集，"
       "导致其余时刻全为空。确认后从候选集与最终数据集中移除该列，S3 的核验作用改由整合阶段的溯源表承担，"
       "随即复跑构建与落盘，空值归零。这一处修正说明核验必须在落盘后按实际文件复核，而不能只依赖构建过程的中间结果。")

H(doc, "4.5　生成与读取", 2)
P(doc, "数据集由脚本从原始数据重新生成，不依赖手工整理。生成顺序、目录结构与读取示例见附录 A，"
       "同一流程也写入仓库 README.md 的阶段二章节，任何人克隆仓库后可按顺序复现全部结果。")

# 附录
doc.add_page_break()
H(doc, "附录 A　运行说明", 1)
P(doc, "环境为 Windows 11、Python 3.13；依赖 pandas、numpy、scikit-learn、matplotlib、requests、python-docx，"
       "可通过 python -m pip install -r requirements.txt 安装。全部脚本位于 src 目录，"
       "均以项目根目录为工作目录运行，并按以下顺序执行。")
for line in ("python src/collect_data.py --days 98",
             "python src/stage2_quality.py",
             "python src/stage2_integrate.py",
             "python src/stage2_eda.py",
             "python src/stage2_candidates.py",
             "python src/stage2_validate.py",
             "python src/stage2_finalize.py"):
    p = P(doc, line, indent=False, size=10.5)
    p.paragraph_format.left_indent = Cm(0.74)
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_before = Pt(2)

P(doc, "各脚本的产出对应关系是：collect_data.py 采集三源原始数据写入 data/raw；stage2_quality.py 完成盘点、"
       "七类检查与六条清洗规则，写入 data/clean 与 outputs/tables 下的质量表；stage2_integrate.py 完成匹配、"
       "重复生成检查与样本溯源；stage2_eda.py 生成六个问题的图表与统计量；stage2_candidates.py 生成六套候选集"
       "与汇总表；stage2_validate.py 用同一模型检验四套方案的可用性；stage2_finalize.py 保存最终数据集、"
       "字段说明、划分记录并做交付前核验。")
P(doc, "读取数据集只需按整点时间解析时间列，并保持时间顺序，示例代码如下：")
code = ("import pandas as pd\n"
        "df = pd.read_csv('data/final/dataset_main.csv', encoding='utf-8-sig',\n"
        "                 parse_dates=['time'])\n"
        "train = df[df['split'] == 'train']\n"
        "test = df[df['split'] == 'test']\n"
        "feats = [c for c in df.columns\n"
        "         if c not in ('time', 'y', 'y_grade', 'target_bin', 'split')]")
p = P(doc, code, indent=False, size=10)
p.paragraph_format.left_indent = Cm(0.74)
p.paragraph_format.line_spacing = 1.0
P(doc, "字段含义以 data_dictionary.csv 为准，切分边界以 split_log.csv 为准；两表与数据集同目录存放，"
       "修改数据集时应同步更新。代码仓库地址为 https://github.com/oilleelssq-wq/nanning-pm2.5 。", before=6)

doc.save(OUT)
print("saved:", OUT)