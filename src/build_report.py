# -*- coding: utf-8 -*-
"""生成开题报告 DOCX（学术排版：A4、2.5 cm 页边距、五号宋体正文、三线表、页码）。"""

import os

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG_DIR = os.path.join(BASE_DIR, "outputs", "figures")
OUT_DOCX = os.path.join(BASE_DIR, "机器学习实战项目开题报告_南宁PM2.5预测.docx")

CN_BODY, CN_HEI, CN_KAI = "宋体", "黑体", "楷体"
EN_FONT = "Times New Roman"


# --------------------------------------------------------------------------
# 基础排版工具
# --------------------------------------------------------------------------
def set_run(run, cn_font=CN_BODY, size=10.5, bold=False, italic=False, superscript=False):
    run.font.name = EN_FONT
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = RGBColor(0, 0, 0)
    if superscript:
        run.font.superscript = True
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:ascii"), EN_FONT)
    rfonts.set(qn("w:hAnsi"), EN_FONT)
    rfonts.set(qn("w:eastAsia"), cn_font)


def paragraph(doc, text="", cn_font=CN_BODY, size=10.5, bold=False, align="justify",
              indent=True, space_before=0, space_after=0, line=1.5, keep_next=False):
    p = doc.add_paragraph()
    fmt = p.paragraph_format
    fmt.alignment = {"justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
                     "center": WD_ALIGN_PARAGRAPH.CENTER,
                     "left": WD_ALIGN_PARAGRAPH.LEFT}[align]
    fmt.space_before = Pt(space_before)
    fmt.space_after = Pt(space_after)
    fmt.line_spacing = line
    fmt.first_line_indent = Pt(size * 2) if indent else Pt(0)
    fmt.keep_with_next = keep_next
    if text:
        run = p.add_run(text)
        set_run(run, cn_font, size, bold)
    return p


def body(doc, text, cite=None):
    """正文段落，可带行内上标引用（cite 为 '1' 或 '3-5' 这样的字符串）。"""
    p = paragraph(doc, text)
    if cite:
        run = p.add_run(f"[{cite}]")
        set_run(run, CN_BODY, 10.5, superscript=True)
    return p


def heading(doc, text, level=1):
    p = doc.add_paragraph()
    fmt = p.paragraph_format
    fmt.alignment = WD_ALIGN_PARAGRAPH.LEFT
    fmt.first_line_indent = Pt(0)
    fmt.keep_with_next = True
    fmt.line_spacing = 1.5
    if level == 1:
        fmt.space_before = Pt(12)
        fmt.space_after = Pt(6)
        size = 12
    else:
        fmt.space_before = Pt(6)
        fmt.space_after = Pt(3)
        size = 10.5
    run = p.add_run(text)
    set_run(run, CN_HEI, size, bold=True)
    # 写入大纲级别，便于导航与目录
    ppr = p._element.get_or_add_pPr()
    outline = OxmlElement("w:outlineLvl")
    outline.set(qn("w:val"), str(level - 1))
    ppr.append(outline)
    return p


def insert_in_order(parent, new_el, successors):
    for child in parent:
        if child.tag in successors:
            child.addprevious(new_el)
            return
    parent.append(new_el)


def three_line_table(table, header_rows=1, font_size=9):
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge, sz in (("top", "8"), ("bottom", "8")):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), sz)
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
    insert_in_order(tbl_pr, borders, [qn("w:shd"), qn("w:tblLayout"),
                                      qn("w:tblCellMar"), qn("w:tblLook")])

    # 表头行底线 0.5 磅
    for cell in table.rows[header_rows - 1].cells:
        tc_pr = cell._tc.get_or_add_tcPr()
        tc_borders = OxmlElement("w:tcBorders")
        bottom = OxmlElement("w:bottom")
        bottom.set(qn("w:val"), "single")
        bottom.set(qn("w:sz"), "4")
        bottom.set(qn("w:space"), "0")
        bottom.set(qn("w:color"), "000000")
        tc_borders.append(bottom)
        insert_in_order(tc_pr, tc_borders, [qn("w:shd"), qn("w:noWrap"),
                                            qn("w:tcMar"), qn("w:vAlign")])

    # 行不跨页 + 表头重复
    for idx, row in enumerate(table.rows):
        tr_pr = row._tr.get_or_add_trPr()
        cant = OxmlElement("w:cantSplit")
        insert_in_order(tr_pr, cant, [qn("w:trHeight"), qn("w:tblHeader")])
        if idx < header_rows:
            header = OxmlElement("w:tblHeader")
            insert_in_order(tr_pr, header, [qn("w:trHeight")])


def table(doc, headers, rows, widths, aligns, caption=None, font_size=9):
    if caption:
        p = paragraph(doc, caption, CN_HEI, font_size, bold=True, align="center",
                      indent=False, space_before=6, space_after=2, line=1.0, keep_next=True)

    t = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for r_idx, row_data in enumerate([headers] + rows):
        row = t.rows[r_idx]
        for c_idx, value in enumerate(row_data):
            cell = row.cells[c_idx]
            cell.width = Cm(widths[c_idx])
            p = cell.paragraphs[0]
            fmt = p.paragraph_format
            fmt.first_line_indent = Pt(0)
            fmt.left_indent = Pt(0)
            fmt.right_indent = Pt(0)
            fmt.line_spacing = 1.0
            fmt.space_before = Pt(1)
            fmt.space_after = Pt(1)
            fmt.alignment = (WD_ALIGN_PARAGRAPH.CENTER if r_idx == 0 else
                             {"l": WD_ALIGN_PARAGRAPH.LEFT,
                              "r": WD_ALIGN_PARAGRAPH.RIGHT,
                              "c": WD_ALIGN_PARAGRAPH.CENTER}[aligns[c_idx]])
            run = p.add_run(str(value))
            set_run(run, CN_BODY, font_size)
    three_line_table(t, font_size=font_size)
    paragraph(doc, "", indent=False, space_after=0, line=1.0)
    return t


def figure(doc, filename, caption, width_cm=15.0):
    p = doc.add_paragraph()
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(os.path.join(FIG_DIR, filename), width=Cm(width_cm))
    paragraph(doc, caption, CN_HEI, 9, bold=True, align="center",
              indent=False, space_before=0, space_after=6, line=1.0)


# --------------------------------------------------------------------------
# 文档骨架
# --------------------------------------------------------------------------
def setup_document():
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Cm(21)
    sec.page_height = Cm(29.7)
    for attr in ("top_margin", "bottom_margin", "left_margin", "right_margin"):
        setattr(sec, attr, Cm(2.5))

    normal = doc.styles["Normal"]
    normal.font.name = EN_FONT
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = RGBColor(0, 0, 0)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), CN_BODY)

    # 页脚居中页码
    footer_p = sec.footer.paragraphs[0]
    footer_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = footer_p.add_run()
    set_run(run, CN_BODY, 9)
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_end)
    return doc


def main():
    doc = setup_document()

    # ---------------- 题名与基本信息 ----------------
    paragraph(doc, "基于多源数据融合的城市 PM2.5 小时浓度预测", CN_HEI, 18, bold=True,
              align="center", indent=False, space_before=0, space_after=6, line=1.2)
    paragraph(doc, "——以南宁市为例", CN_HEI, 15, bold=True, align="center",
              indent=False, space_after=6, line=1.2)
    paragraph(doc, "机器学习项目实战（一）开题报告", CN_KAI, 12, align="center",
              indent=False, space_after=10, line=1.2)
    paragraph(doc, "姓名：【姓名】　　学号：【学号】　　专业：【专业】　　指导教师：【教师】",
              CN_KAI, 12, align="center", indent=False, space_after=4, line=1.2)
    paragraph(doc, "报告日期：2026 年 11 月 30 日", CN_KAI, 12, align="center",
              indent=False, space_after=14, line=1.2)

    # ---------------- 1 候选问题与选题理由 ----------------
    heading(doc, "1 候选问题与选题理由", 1)

    heading(doc, "1.1 候选研究问题", 2)
    body(doc, "预备阶段围绕课程给出的三个方向（科学与工程、行业与公共服务、数字内容与智能工具）"
              "各提出一个候选问题，并为每个问题做了小规模的数据试探，用采集结果判断题目是否成立。")

    body(doc, "候选一，城市细颗粒物小时浓度短期预测。以南宁市城区为对象，用公开的空气质量与气象数据"
              "预测未来 3 小时的 PM2.5 浓度。它对应生态环境部门小时级预警的实际需求：目前公众看到的 AQI "
              "是实况值，当平台提示“中度污染”时人群已经暴露在污染空气中；如果能提前 3 小时给出浓度走向，"
              "老人、儿童和呼吸系统疾病患者就能据此调整户外活动安排，学校与体育场馆也可以据此调整课间与"
              "户外训练。初步采集情况良好：从 Open-Meteo 的空气质量接口与历史气象接口各取到 91 天逐小时"
              "数据 2 184 条，字段完整、无缺失，标签可以直接构造，题目可做。")

    body(doc, "候选二，公交线路短时客流预测。以南宁市若干净线路为对象，预测未来 1 小时的站点上车人数，"
              "服务于车辆调度与运力投放。问题价值明确——高峰拥挤、平峰空驶是公共交通的典型痛点——但短时"
              "客流数据几乎没有公开入口：公交企业的实时车辆位置与刷卡数据不对外开放，第三方出行平台只提供"
              "地点检索，不提供逐时客流序列。试探检索未找到可稳定获取的公开接口；若改为人工计数，样本量"
              "不足以支撑逐时建模，因此判定数据可行性不足，暂不选择。")

    body(doc, "候选三，本地景区在线评论的情感与主题分析。抓取南宁主要景区的游客评论，识别满意度的构成，"
              "为景区服务改进提供依据。该题在方法训练上很有价值，但主流点评平台对评论列表设有登录与频率"
              "限制，robots 协议也不允许批量抓取，小范围试探只能获得数十条样本，无法支撑有统计意义的结论。"
              "在“只采集允许采集的数据”这一约束下，同样判定为可行性不足。")

    heading(doc, "1.2 选定题目与理由", 2)
    body(doc, "正式题目确定为“基于多源数据融合的城市 PM2.5 小时浓度预测——以南宁市为例”。按选题思路的"
              "三个问题逐项说明理由。")
    body(doc, "它重要吗。问题来自生态环境部门的日常业务与公众的健康防护需求，结果的使用者是普通市民、"
              "学校与社区管理者。预测结果可以直接转换为“未来 3 小时是否需要减少户外活动”的提示，"
              "其价值不依赖复杂的下游系统即可兑现。")
    body(doc, "它具有挑战性吗。真实数据带来三个具体困难。其一，序列惯性极强，当前浓度与前一小时浓度的"
              "相关系数为 0.969，“照抄当前值”的持续性预测已经是一个不弱的参照，任何模型都必须证明自己"
              "确实优于它，而不是只在与“瞎猜”比较时显得准确。其二，分布高度偏斜，88.8% 的时刻处于“优”"
              "等级，超过 35 μg/m³ 的时刻仅占 11.2%，模型容易向低浓度收缩、低估污染峰值。其三，污染过程"
              "由气象条件驱动，风速、湿度和风向与浓度的关系是非线性、带时滞的，需要通过比较不同模型结构"
              "才能判断这类非线性到底值不值得引入。")
    body(doc, "我能从这个项目学到什么。项目要求把三个异构数据源对齐成一张可建模的表，这会训练时间序列"
              "特征构造、时区与粒度的对齐、缺失与异常的处理；模型比较环节会训练如何设置一个诚实的基线、"
              "如何按时间切分数据以避免信息泄漏、如何用分段误差而不是单一指标判断模型是否可用。这些都是"
              "后续课程项目与工程实践的基础能力。")

    heading(doc, "1.3 研究目标", 2)
    body(doc, "研究目标是建立一条可复现的流程：从公开接口采集南宁市空气质量与气象数据，构造特征，"
              "在严格的时间顺序切分下比较线性模型、集成树模型与持续性基线，回答两个问题——非线性模型"
              "相对基线能带来多少精度增益；这种增益在低浓度段与较高浓度段是否一致。最终交付可运行的代码"
              "与本报告。")

    # ---------------- 2 数据来源与采集结果 ----------------
    heading(doc, "2 数据来源与采集结果", 1)
    body(doc, "项目使用三个相互独立的数据源，全部由自己编写的 Python 程序从公开接口采集，未使用现成下载的"
              "数据集。采集程序为 src/collect_data.py，单次运行即可完成三个源的数据拉取，原始数据落盘为 CSV，"
              "便于复核与重跑。三个源的基本情况如表 1 所示。")

    table(doc,
          ["数据源", "接口入口", "采集方式", "采集范围与结果", "在项目中的用途"],
          [["S1 空气质量",
            "air-quality-api.open-meteo.com\n/v1/air-quality",
            "按经纬度请求 JSON，\n落盘为逐时 CSV",
            "2026-09-01—11-30，91 天逐小时，2 184 条 × 8 字段，无缺失",
            "PM2.5 标签来源与历史序列；PM10、CO、NO₂、SO₂、O₃ 作协同污染物特征"],
           ["S2 历史气象",
            "archive-api.open-meteo.com\n/v1/archive",
            "同上",
            "同期逐小时，2 184 条 × 8 字段，无缺失",
            "气温、露点、湿度、降水、气压、风速、风向、云量，作扩散条件特征"],
           ["S3 站点实况",
            "d1.weather.com.cn\n/sk_2d/101300101.html",
            "解析页面内 JSON 快照，\n按采集时间追加",
            "南宁站当前实况，每次 1 条 × 14 字段；目前 1 条（11-30 14:50）",
            "中国气象局观测与官方 AQI，作独立核验与在线更新的观测锚点"]],
          widths=[2.2, 3.8, 2.6, 3.6, 3.8],
          aligns=["c", "l", "l", "l", "l"],
          caption="表 1　三个数据源的基本情况",
          font_size=8.5)

    body(doc, "S1 与 S2 均为欧洲中期天气预报中心模式产品的公开再分析接口，请求参数只需经纬度与时间范围，"
              "无需密钥，按小时返回。两个源以 22.8170°N、108.3665°E（南宁市青秀区）为中心点，覆盖同一时段，"
              "因此可以直接按整点时间戳对齐。S3 返回的是站点当前实况，只能通过定时运行逐步积累序列，"
              "目前只取得 1 条记录；它的作用不是提供训练样本，而是提供独立于模式产品的观测参照，"
              "以及后续在线更新时的真值锚点。", cite="6")

    body(doc, "S1 与 S2 各 2 184 小时记录，按时间戳内连接后为 2 184 行；由于构造 48 小时滞后特征与 3 小时"
              "预测标签，序列首尾各损失一部分样本，最终建模数据集为 2 133 行、46 列，时间跨度 2026-09-03 "
              "00:00 至 2026-11-30 20:00。三源数据的时间统一使用 Asia/Shanghai 时区，避免模式产品的 UTC "
              "时间与本地时刻错位。")

    body(doc, "对 S3 的一处关键口径差异需要提前说明：该接口返回的 aqi_pm25 字段是 PM2.5 的 AQI 分指数，"
              "按 HJ 633—2012 折算，11-30 14:50 的分指数 104 对应浓度约 79 μg/m³；而同一时刻 S1 给出的"
              "浓度为 44.1 μg/m³，US AQI 为 99。模式场在这一次过程中低估了约四成，说明模式产品不能直接当作"
              "地面实况使用。这正是保留 S3 作为核验源的原因，也决定了本项目在讨论结果时必须区分两类数据"
              "口径。" + "", cite="2")

    # ---------------- 3 数据如何支撑任务 ----------------
    heading(doc, "3 数据如何支撑任务", 1)
    heading(doc, "3.1 一条实际样本的解读", 2)
    body(doc, "从数据集中选取 2026-10-12 02:00 这一条样本，说明它代表什么、哪些信息可以作为模型输入、"
              "希望模型输出什么。该样本的关键字段见表 2。")

    table(doc,
          ["字段", "取值", "含义与在模型中的角色"],
          [["PM2.5 浓度（当前）", "67.3 μg/m³", "当前时刻的细颗粒物浓度，是最强的输入特征"],
           ["PM10 浓度", "68.0 μg/m³", "与 PM2.5 高度相关（r=0.994），反映同一气团的总颗粒物水平"],
           ["CO / NO₂", "776 / 58.3 μg/m³", "一次排放示踪物，夜间高值通常指向交通与不完全燃烧源"],
           ["O₃", "27.0 μg/m³", "夜间低值，说明此时没有光化学生成，污染以累积为主"],
           ["气温 / 相对湿度", "24.2 ℃ / 82%", "高湿有利于吸湿增长与二次转化，是浓度抬升的有利条件"],
           ["风速 / 风向", "0.8 km/h / 117°", "近静风，水平输送与稀释能力弱，是累积过程的核心原因"],
           ["前一小时浓度", "65.9 μg/m³", "刻画序列惯性，模型最主要的参照量"],
           ["过去 24 小时均值", "33.55 μg/m³", "当前浓度约为日均的两倍，处于一次明显的抬升过程"],
           ["预测目标（t+3 h）", "69.8 μg/m³（良）", "模型需要输出的量：05:00 的浓度，等级为“良”"]],
          widths=[3.4, 3.6, 9.0],
          aligns=["c", "r", "l"],
          caption="表 2　样本 2026-10-12 02:00 的关键字段",
          font_size=9)

    body(doc, "这条样本描述的是典型的静稳夜间累积过程：夜间边界层高度低、风速接近零，一次排放（由 CO 与"
              "NO₂ 的高值指示）在近地层累积，同时 82% 的相对湿度促进颗粒物吸湿增长，使浓度在数小时内由"
              "日均 33.55 μg/m³ 抬升至 67.3 μg/m³，并在 3 小时后继续升至 69.8 μg/m³。作为模型输入，"
              "当前浓度、滞后与滑动统计、协同污染物、风速与湿度共同刻画了“已经积累到什么程度”和"
              "“是否具备继续积累的条件”；作为输出，模型给出的是 3 小时后的浓度值，该值可直接换算为等级，"
              "成为预警提示的依据。")

    heading(doc, "3.2 三个来源如何配合", 2)
    body(doc, "S1 承担标签与历史序列，是模型要学习的目标本身；同时提供 PM10、CO、NO₂、SO₂、O₃ 五项协同"
              "污染物，用来区分污染来源与二次生成过程——夜间 NO₂ 与 CO 同高指向一次排放，白天 O₃ 高而"
              "PM2.5 低则说明处于不同的化学 regime。")
    body(doc, "S2 提供扩散条件。同一浓度在不同气象条件下走向不同：同样是 60 μg/m³，静风高湿的夜间往往继续"
              "上升，而冷空气过境、风速升到 15 km/h 以上时会在数小时内被清除。把气象要素作为解释变量，"
              "模型才有可能区分这两类走向。")
    body(doc, "S3 提供独立观测。它不参与训练标签的构造，承担两项工作：一是核验模式产品的量级偏差，"
              "避免把系统性低估带进结论；二是在后续上线阶段按小时采集，形成“模式 + 站点”的观测序列，"
              "用于监测数据漂移。三个来源由此形成“目标—解释变量—核验”的分工，而不是简单叠加。")

    # ---------------- 4 机器学习实施方案 ----------------
    heading(doc, "4 机器学习实施方案", 1)

    heading(doc, "4.1 数据探索", 2)
    body(doc, "探索阶段关注四件事：浓度分布、等级构成、日变化规律与要素间的相关性。")
    body(doc, "浓度分布呈明显右偏：均值 18.92 μg/m³，中位数仅 15.6 μg/m³，95% 分位数为 45.1 μg/m³，"
              "最大值 69.80 μg/m³，最小值 0.8 μg/m³。均值高于中位数说明少数高浓度过程把分布拉出了长尾。"
              "按 GB 3095—2012 的 24 小时平均限值分级，“优”占 88.8%，“良”占 11.2%，“轻度污染”及以上"
              "为 0 例。这种不平衡意味着：任何以整体误差为目标的模型，都会倾向于把预测值压向低浓度区间。",
         cite="1")
    body(doc, "日变化很清楚：夜间 22:00 至次日 07:00 的均值在 22—24 μg/m³，午后 13:00—17:00 降到 13 μg/m³ "
              "左右，相差近一倍。这一形态由边界层日变化驱动——白天边界层抬升、湍流混合强，夜间近地层稳定。"
              "因此小时信息必须作为特征显式给出。")
    body(doc, "相关性方面，PM2.5 与 PM10 的相关系数为 0.994，与前一小时的相关系数为 0.969，与 24 小时"
              "滑动均值的相关也较高；与风速的相关系数为 −0.46，与相对湿度为 0.345。数据全貌见图 1。")

    figure(doc, "data_overview.png", "图 1　2026-09-03—11-30 逐小时 PM2.5 浓度与同期风速", width_cm=15.0)

    heading(doc, "4.2 数据整理与整合", 2)
    body(doc, "需要处理的问题有四个。第一是时间对齐：两个模式接口均可按时区参数返回本地时间，统一使用 "
              "Asia/Shanghai，按整点时间戳内连接，两侧记录数一致（各 2 184 条），没有时钟偏移。第二是"
              "缺失与边界空值：原始两表均无缺失；构造滞后特征后序列首尾出现空值，直接删除 51 行，"
              "不采用插值填充，以免在标签附近制造虚假的平滑。第三是量纲与单位：S1 各项浓度统一为 μg/m³，"
              "S2 的气温为 ℃、风速为 km/h、气压为 hPa、降水为 mm，全部保持原单位并在特征说明中标注，"
              "不做额外的标准化以外的变换。第四是口径差异：官方 AQI 与接口 US AQI 采用不同标准，"
              "两者只在趋势上可比，报告中不做数值对等。")
    body(doc, "异常值的处理原则是保留而不删除。数据中的高浓度点对应真实的污染过程，是模型最需要学到的"
              "形态；若按三倍标准差剔除，等于把最难的样本清掉，使指标虚高。对这些点采取的策略是在模型侧"
              "处理——用树模型的非线性与后续的样本加权来适应长尾，而不是在数据侧抹平它。")

    heading(doc, "4.3 特征构建", 2)
    body(doc, "把原始字段转换成 43 维数值特征，分为四组。")
    body(doc, "第一组是历史惯性，包括 PM2.5 的 1、2、3、6、12、24、48 小时滞后值，3、6、24 小时滑动均值，"
              "24 小时滑动标准差与最大值，以及 1 小时与 3 小时的变化量。设置 48 小时滞后是为了让模型看到"
              "过程的前史，而不只是最近几小时。")
    body(doc, "第二组是协同污染物，直接使用 PM10、CO、NO₂、SO₂、O₃ 与 US AQI 六项，用于区分一次排放与"
              "二次生成。")
    body(doc, "第三组是气象与扩散条件，包括气温、露点、相对湿度、气温与露点之差、降水量、是否有降水、"
              "地面气压、云量，以及由风速与风向合成的 u、v 分量。风向是 0—360° 的循环量，直接作为数值会"
              "把 359° 与 1° 当成两端，因此拆为正弦与余弦两列，并进一步与风速相乘得到东西向、南北向的"
              "输送分量。")
    body(doc, "第四组是时间特征，包括小时、星期、月份，以及小时与星期的正弦余弦编码、是否周末。"
              "循环编码保证 23 时与 0 时在特征空间里相邻，符合日变化的实际形态。")

    heading(doc, "4.4 模型选择与比较", 2)
    body(doc, "参照方法选择持续性预测，即用当前时刻浓度直接作为 3 小时后的预测值。这一基线在强惯性序列上"
              "非常强，用它作为参照可以避免“模型比瞎猜准”的虚假结论。")
    body(doc, "在基线之上比较三类模型。岭回归作为线性参照，带 L2 正则，用来回答“线性关系是否已经足够”；"
              "随机森林通过自助抽样与随机特征子集构造大量回归树再平均，能自动捕捉非线性与特征交互，"
              "对异常值相对稳健；梯度提升树逐棵拟合前一轮的残差，通常在同一数据量下精度更高，"
              "也便于后续做分位数回归以给出区间预测。三者分别代表线性、装袋与提升三种思路，"
              "选择它们是为了让比较具有结构意义，而不只是堆叠模型。", cite="3-5")

    heading(doc, "4.5 结果评估", 2)
    body(doc, "数据按时间顺序切分，前 80% 训练（1 706 条，2026-09-03—11-13），后 20% 测试（427 条，"
              "11-13—11-30）。不使用随机 K 折，因为相邻小时的样本高度相关，随机划分会把测试样本的"
              "“邻居”留在训练集里，造成信息泄漏与虚高的精度。")
    body(doc, "指标采用平均绝对误差（MAE）、均方根误差（RMSE）与决定系数（R²）。MAE 以 μg/m³ 为单位，"
              "可直接解释；RMSE 对大误差更敏感，用于观察峰值附近的失误；R² 衡量模型解释了多少方差。"
              "另外计算相对基线的技能得分 1−MAE_model/MAE_baseline，正值表示优于基线。由于样本不平衡，"
              "评估还必须按浓度分段进行，分别报告低浓度段（<35 μg/m³，360 条）与较高浓度段"
              "（≥35 μg/m³，67 条）的误差。")

    heading(doc, "4.6 初步实验结果", 2)
    body(doc, "在 427 条测试样本上，四个方案的结果如表 3 所示。")
    table(doc,
          ["模型", "MAE（μg/m³）", "RMSE（μg/m³）", "R²", "相对基线 MAE 改进"],
          [["持续性基线", "5.109", "7.793", "0.625", "—"],
           ["岭回归", "4.861", "6.763", "0.717", "4.9%"],
           ["随机森林", "4.752", "6.735", "0.720", "7.0%"],
           ["梯度提升树", "4.553", "6.602", "0.731", "10.9%"]],
          widths=[3.2, 3.4, 3.4, 2.6, 3.4],
          aligns=["c", "r", "r", "r", "r"],
          caption="表 3　测试集整体评估结果（427 条样本）",
          font_size=9)

    body(doc, "三个模型均优于基线，梯度提升树的增益最大：MAE 由 5.109 降到 4.553，技能得分 10.9%，"
              "R² 由 0.625 提高到 0.731。线性模型提升有限，说明仅靠线性关系无法把气象与污染物交互"
              "刻画出来，而非线性结构确实带来了可观的增益。预测曲线与实测曲线的对比见图 2。")

    figure(doc, "test_timeseries.png", "图 2　测试集：未来 3 小时 PM2.5 预测与实测对比", width_cm=15.0)

    body(doc, "按照浓度分段后，结论出现了明显的反转，结果见表 4。")
    table(doc,
          ["模型", "低浓度段 MAE（<35，360 条）", "较高浓度段 MAE（≥35，67 条）"],
          [["持续性基线", "4.566", "8.025"],
           ["岭回归", "4.046", "9.239"],
           ["随机森林", "3.742", "10.181"],
           ["梯度提升树", "3.449", "10.486"]],
          widths=[5.3, 5.3, 5.3],
          aligns=["c", "r", "r"],
          caption="表 4　分浓度段的 MAE 对比",
          font_size=9)

    body(doc, "在低浓度段，梯度提升树把 MAE 从 4.566 降到 3.449，误差下降约四分之一；但在较高浓度段，"
              "三个模型的 MAE 都高于基线，梯度提升树达到 10.486，比基线的 8.025 高出三成。"
              "图 3 的散点可以解释这个反转：基线的预测点沿 y=x 分布，在 50 μg/m³ 附近仍落在对角线上；"
              "两个学习模型的点云在对角线上方收紧、整体向均值压缩，峰值点明显落在对角线下方，"
              "即对高浓度存在系统性低估。")

    figure(doc, "pred_scatter.png", "图 3　测试集预测值与实测值对比（虚线为理想预测 y=x）", width_cm=15.0)

    body(doc, "这一现象的原因有三层。目标分布严重右偏，平方误差型损失会把预测值向条件均值拉，"
              "而条件均值远低于峰值；高浓度样本只有 67 条，树模型在其中分到的叶子样本很少，"
              "无法稳定学到极值形态；此外，训练期（9—11 月）恰好是南宁空气质量较好的季节，"
              "模型从未见过更高浓度的过程，外推能力天然受限。")
    body(doc, "特征重要性（图 4）显示，贡献最大的依次是当前 PM2.5、PM10、小时的正弦分量、3 小时滑动均值"
              "与 1 小时变化量，气象要素中只有风速进入了前十五位。这说明在 3 小时这一提前期上，"
              "预测主要依赖“当前状态 + 日变化相位”，气象条件的作用被强惯性掩盖了一部分；"
              "这也解释了为什么线性模型与树模型的差距有限。")

    figure(doc, "feature_importance.png", "图 4　影响 3 小时预测的主要特征（随机森林置换重要性）",
           width_cm=11.5)

    body(doc, "综合来看，模型在“平稳与缓慢变化”的时段已经可用，在“污染过程峰值”的时段尚不可用。"
              "如果直接把这个模型接到预警上，会在最需要提示的时候给出偏低的浓度，"
              "这是当前版本不能接受的地方，也是下一阶段的改进重点。")

    heading(doc, "4.7 改进计划与进度安排", 2)
    body(doc, "针对峰值低估，计划从四个方向改进。其一，改损失函数：用分位数回归（P50 与 P90 同时训练）"
              "替代均方误差，直接优化偏高分位，并在评估中同时报告命中率与虚警率。其二，改样本组织："
              "对高浓度样本加权，或采用两阶段结构——先判断未来 3 小时是否超过 35 μg/m³，再对超标样本"
              "单独回归浓度。其三，补特征：加入边界层高度、能见度与周边城市浓度，把“扩散能力”和"
              "“区域输送”显式化；接入 S3 的逐时实况，形成观测—模式的偏差订正。其四，改评估方式："
              "按污染过程而非按小时统计，检验模型能否抓住每一次抬升的起点。")
    body(doc, "后续工作按五个阶段推进，安排见表 5。")
    table(doc,
          ["阶段", "时间", "主要任务与产出"],
          [["一", "第 13—14 周", "扩充采集：S3 定时运行积累实况序列，补入周边城市与边界层数据"],
           ["二", "第 15 周", "特征与基线复现：完成偏差订正，固定基线与评估口径"],
           ["三", "第 16 周", "模型改进：分位数回归、样本加权与两阶段模型对比"],
           ["四", "第 17 周", "阈值评估与误差归因，完成可交付的预测脚本与命令行工具"],
           ["五", "第 18 周", "整理仓库、撰写项目报告与答辩材料，提交代码与文档"]],
          widths=[2.0, 3.2, 10.8],
          aligns=["c", "c", "l"],
          caption="表 5　后续工作进度安排",
          font_size=9)

    # ---------------- 5 材料提交 ----------------
    heading(doc, "5 材料提交", 1)
    body(doc, "项目代码按采集、特征、建模、评估四段组织，目录与运行方式如下：src/collect_data.py 负责三个"
              "数据源的采集，src/build_features.py 完成对齐与特征构造，src/train_eval.py 完成训练、评估与"
              "图表输出，src/report_stats.py 生成本报告所需的描述性统计；数据落在 data/ 下，指标与图表落在"
              "outputs/ 下；运行说明与依赖清单见 README.md 与 requirements.txt。按 README 的三条命令即可"
              "在本机完整复现表 3、表 4 与全部图件。")
    body(doc, "代码仓库地址：https://github.com/oilleelssq-wq/nanning-pm2.5　仓库包含全部采集、特征、"
              "建模脚本与运行说明，按 README 的三条命令即可复现表 3、表 4 与全部图件。")

    # ---------------- 参考文献 ----------------
    doc.add_page_break()
    heading(doc, "参考文献", 1)
    refs = [
        "[1] GB 3095—2012 环境空气质量标准[S]. 北京: 中国环境科学出版社, 2012.",
        "[2] HJ 633—2012 环境空气质量指数（AQI）技术规定（试行）[S]. 北京: 中国环境科学出版社, 2012.",
        "[3] BREIMAN L. Random forests[J]. Machine Learning, 2001, 45(1): 5-32.",
        "[4] FRIEDMAN J H. Greedy function approximation: a gradient boosting machine[J]. "
        "The Annals of Statistics, 2001, 29(5): 1189-1232.",
        "[5] HOERL A E, KENNARD R W. Ridge regression: biased estimation for nonorthogonal problems[J]. "
        "Technometrics, 1970, 12(1): 55-65.",
        "[6] Open-Meteo. Air Quality API documentation[EB/OL]. [2026-11-30]. "
        "https://open-meteo.com/en/docs/air-quality-api.",
    ]
    for r in refs:
        p = doc.add_paragraph()
        fmt = p.paragraph_format
        fmt.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        fmt.first_line_indent = Pt(0)
        fmt.left_indent = Pt(21)
        fmt.first_line_indent = Pt(-21)
        fmt.line_spacing = 1.0
        fmt.space_before = Pt(0)
        fmt.space_after = Pt(3)
        run = p.add_run(r)
        set_run(run, CN_BODY, 9)

    doc.save(OUT_DOCX)
    print(f"已生成: {OUT_DOCX}")


if __name__ == "__main__":
    main()
