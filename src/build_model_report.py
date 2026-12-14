# -*- coding: utf-8 -*-
"""
生成《建模实验报告》DOCX（项目实践三）。
所有表格数字均从 outputs/tables3 的 CSV 读取，避免手工转录误差。
运行：python src/build_model_report.py
输出：../南宁市PM2.5预测建模实验报告.docx
"""

import os

import pandas as pd
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TAB = os.path.join(BASE, "outputs", "tables3")
FIG = os.path.join(BASE, "outputs", "figures3")
OUT = os.path.join(os.path.dirname(BASE), "南宁市PM2.5预测建模实验报告.docx")

SONG, HEI, KAI = "宋体", "黑体", "楷体"
EN = "Times New Roman"

cmp_df = pd.read_csv(os.path.join(TAB, "model_compare.csv"), encoding="utf-8-sig")
tune_sum = pd.read_csv(os.path.join(TAB, "tuning_summary.csv"), encoding="utf-8-sig")
sch_df = pd.read_csv(os.path.join(TAB, "data_schemes.csv"), encoding="utf-8-sig")
imp_df = pd.read_csv(os.path.join(TAB, "improvement.csv"), encoding="utf-8-sig")
stab_sum = pd.read_csv(os.path.join(TAB, "stability_summary.csv"), encoding="utf-8-sig")
stab_diff = pd.read_csv(os.path.join(TAB, "stability_diff.csv"), encoding="utf-8-sig")
fin_df = pd.read_csv(os.path.join(TAB, "final_test.csv"), encoding="utf-8-sig")
seg_df = pd.read_csv(os.path.join(TAB, "test_segment.csv"), encoding="utf-8-sig")
case_df = pd.read_csv(os.path.join(TAB, "case_details.csv"), encoding="utf-8-sig")
err_seg = pd.read_csv(os.path.join(TAB, "error_by_segment.csv"), encoding="utf-8-sig")
err_hour = pd.read_csv(os.path.join(TAB, "error_by_hour.csv"), encoding="utf-8-sig")


def v(df, name, col):
    return df.loc[df["方案"] == name, col].iloc[0]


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


def CAP(doc, text):
    p = doc.add_paragraph(style="Caption")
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
        set_run(p.add_run(h), size=size, bold=True)

    for row in rows:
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
p = P(doc, "建模实验报告", indent=False, size=16, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, after=10)
p.runs[0]._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), HEI)
p = P(doc, "——多模型比较、参数调整、案例分析与稳定性检验", indent=False, size=12,
      align=WD_ALIGN_PARAGRAPH.CENTER, after=40)
p.runs[0]._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), KAI)

for line in ("《机器学习实战》项目实践（三）",
             "姓名：【姓名】　　学号：【学号】",
             "代码仓库：https://github.com/oilleelssq-wq/nanning-pm2.5",
             "完成日期：2026 年 12 月 14 日"):
    P(doc, line, indent=False, size=12, align=WD_ALIGN_PARAGRAPH.CENTER, before=8)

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
sectPr = body._sectPr
pg = OxmlElement("w:pgNumType")
pg.set(qn("w:start"), "1")
sectPr.append(pg)
for s in (sec, doc.sections[1]):
    s.footer.is_linked_to_previous = False
fp = body.footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
add_field(fp, " PAGE ")

# 1
H(doc, "1　建模任务与评价方式", 1)
P(doc, "沿用前两份指南确定的题目：以南宁市城区（22.8170°N，108.3665°E）的逐小时观测为输入，"
       "预测 3 小时后的 PM2.5 浓度。本次实验使用指南二交付的主用数据集 dataset_main.csv，"
       "共 2370 条样本、41 列，其中 36 列作为模型输入，time、y、y_grade、target_bin、split 不参与训练。"
       "输入包括当前小时的六项污染物浓度、八项气象要素、时间循环编码、风矢量与滞后特征；"
       "输出为连续值 y，单位为 μg/m³。")

H(doc, "1.1　数据划分与测试集预留", 2)
P(doc, "按指南二的划分，训练集 1896 条（2026-08-31 03:00—11-18 02:00），测试集 474 条"
       "（2026-11-18 03:00—12-07 20:00）。为使“选模型”和“报结果”两件事互不污染，"
       "训练集内部再按时间顺序取前 80% 为开发集（dev，1516 条）、后 20% 为验证集（val，380 条）："
       "第 2 至第 7 步的比较、调参、改进与稳定性检验全部只在 dev 与 val 上进行，预留测试集保存到第 8 步"
       "才第一次使用。切分按时间先后，不打乱顺序，避免相邻时刻跨集合造成信息泄漏。")

H(doc, "1.2　评价指标", 2)
P(doc, "以 MAE 为主指标，原因是它的量纲与 PM2.5 浓度一致、对单点误差的解释直观，且不放大离群点。"
       "同时报告 RMSE（对大误差更敏感）、R²（解释方差比例）和平均偏差（预测减实测，正值表示高估），"
       "以判断误差的方向。考虑到本任务的实际用途是浓度预警，另设两个业务指标："
       "峰值段 MAE（实测 ≥35 μg/m³ 的样本上的平均绝对误差）、峰值召回（预测值也 ≥35 的样本占真实峰值样本的比例）"
       "与误报率（非峰值样本被预测为峰值的比例）。指标统一在验证集上计算，第 8 步再在预留测试集上复算一次。")

# 2
H(doc, "2　模型比较与参数调整", 1)
H(doc, "2.1　参照方法与初始对照", 2)
P(doc, "参照方法用持续性预测：直接把当前时刻的 PM2.5 当作 3 小时后的值。它不需要训练，是判断机器学习方法"
       "是否真的带来信息的底线。机器学习方法共八种，全部使用 scikit-learn 的默认参数，"
       "只对尺度敏感的模型（岭回归、KNN、SVR、MLP）在管道内加标准化。结果见表 1 与图 1。")

rows = []
for _, r in cmp_df.iterrows():
    rows.append([r["方案"], f"{r['MAE']:.3f}", f"{r['RMSE']:.3f}", f"{r['R2']:.3f}",
                 f"{r['偏差']:+.3f}", f"{r['峰值段MAE']:.3f}", f"{r['峰值召回']:.3f}",
                 f"{r['误报率']:.3f}"])
CAP(doc, "表 1　参照方法与八种机器学习方法的初始对照（验证集 380 条）")
TBL(doc, ["方法", "MAE", "RMSE", "R²", "偏差", "峰值段MAE", "峰值召回", "误报率"],
    rows, [3.6, 1.5, 1.6, 1.4, 1.5, 2.0, 1.8, 1.6],
    ["l", "r", "r", "r", "r", "r", "r", "r"], size=9.5)
PICP(doc, "model_compare.png", "图 1　各方案的整体误差与峰值段误差")

P(doc, f"八种方法分成三档。第一档是极端随机树（MAE {v(cmp_df,'ExtraTrees','MAE'):.3f}）、"
       f"岭回归（{v(cmp_df,'Ridge','MAE'):.3f}）、直方图梯度提升树（{v(cmp_df,'HistGradientBoosting','MAE'):.3f}）"
       f"与随机森林（{v(cmp_df,'RandomForest','MAE'):.3f}），四者的差距在 0.3 以内，都明显优于持续性基线"
       f"（{v(cmp_df,'持续性基线','MAE'):.3f}），说明输入特征确实携带了 3 小时尺度的增量信息。"
       f"第二档是梯度提升树（{v(cmp_df,'GradientBoosting','MAE'):.3f}），它的默认参数为 100 棵浅树、学习率 0.1，"
       "容量偏小，尚未拟合到数据的复杂度。第三档是 KNN（5.928）、SVR（6.321）与 MLP（8.348），三者都劣于持续性基线。"
       "KNN 的失效原因是高维距离失效：36 个特征中滞后量与当前浓度高度相关，样本在空间中沿对角线分布，"
       "近邻的标签差异很大；SVR 默认 C=1、ε=0.1，对 20 μg/m³ 量级的残差几乎不惩罚，等于只学到了均值附近；"
       "MLP 的默认结构（单隐层 100 个单元、L2 惩罚 1e-4、迭代上限有限）在这个样本量下收敛不足，R² 只有 0.010。"
       "这三者不再进入后续比较，但它们共同说明：本任务的有效信息主要是分段线性的惯性关系与阈值型的扩散条件，"
       "树模型和带正则的线性模型比核方法与神经网络更适配。")

P(doc, "峰值段的表现与整体并不一致。极端随机树的峰值段 MAE 最低（6.158），岭回归次之（7.861），"
       "直方图梯度提升树 7.406，而持续性基线为 10.362。也就是说，模型在整体上降低了误差，在峰值段上也有改善，"
       "但改善幅度明显小于整体：整体 MAE 相对基线下降 24% 左右，峰值段只下降 40% 中的一部分，"
       "相对误差被压缩得更厉害。这一现象在第 5 步的案例分析中会进一步展开。")

H(doc, "2.2　参数调整", 2)
P(doc, "按“整体误差可降、峰值段不明显”的判断，选取极端随机树为主调对象，同时把岭回归和直方图梯度提升树"
       "纳入调参，以确认极端随机树是否只是默认参数恰好合适。三组网格均只改模型超参数，数据划分、输入特征、"
       "指标保持不变，每组 7 个配置，结果见表 2。")

rows = []
for _, r in tune_sum.iterrows():
    rows.append([r["模型"], r["最优参数"], f"{r['最优MAE']:.3f}", f"{r['最优RMSE']:.3f}",
                 f"{r['最优峰值MAE']:.3f}"])
CAP(doc, "表 2　三组网格搜索的最优配置（每组 7 个配置，验证集）")
TBL(doc, ["模型", "最优参数", "MAE", "RMSE", "峰值段MAE"], rows,
    [3.2, 8.4, 1.7, 1.7, 2.2], ["l", "l", "r", "r", "r"], size=9)
PICP(doc, "tuning.png", "图 2　三组参数配置的验证误差（按 MAE 升序）")

P(doc, "岭回归对正则强度几乎不敏感：alpha 从 0.1 到 10，MAE 只在 3.679 至 3.701 之间变动，"
       "alpha 增大到 100 才开始明显变差（3.746）。说明在 1516 条样本、36 个特征下共线性尚可被容忍，"
       "正则不是瓶颈，最终取 alpha=0.3。"
       "极端随机树的最优配置为 300 棵树、每次分裂随机抽取 50% 特征、叶节点最小样本 1，"
       "MAE 由默认的 3.700 降到 3.664，峰值段由 6.158 升到 6.574。这里出现了取舍：整体变好 0.036，"
       "峰值段变差 0.416。考虑峰值段只有 35 个验证样本，0.4 的差异落在噪声量级内，而整体 MAE 基于 380 个样本、"
       "更稳定，故采用这组参数；第 7 步的稳定性检验会复核这一判断。"
       "直方图梯度提升树的最优配置为学习率 0.05、300 轮、15 个叶节点、无 L2 正则，MAE 3.698，"
       "仍略逊于极端随机树，后续不再作为主模型，仅作为组合模型的成员候选。")

# 3
H(doc, "3　数据方案比较", 1)
P(doc, "保持模型（调参后的极端随机树）与指标不变，每次只改一项数据设置，比较五种方案。"
       "前四种直接取自指南二保存的四套数据集，第五种在训练集内部截取最近 60 天，用于检验样本范围的影响。"
       "结果见表 3 与图 3。需要说明的是，日间集的验证集只含 06:00—22:00 的样本，其误差不能与其余方案逐位比较，"
       "只能看方向。")

rows = []
for _, r in sch_df.iterrows():
    rows.append([r["方案"], r["说明"], str(r["训练样本"]), str(r["验证样本"]),
                 f"{r['MAE']:.3f}", f"{r['R2']:.3f}", f"{r['偏差']:+.3f}", f"{r['峰值段MAE']:.3f}"])
CAP(doc, "表 3　五种数据方案的验证结果（同一模型、同一指标）")
TBL(doc, ["方案", "调整内容", "训练", "验证", "MAE", "R²", "偏差", "峰值段MAE"], rows,
    [2.3, 5.6, 1.2, 1.2, 1.4, 1.3, 1.4, 2.0],
    ["l", "l", "c", "c", "r", "r", "r", "r"], size=9)
PICP(doc, "data_schemes.png", "图 3　各数据方案的误差与训练样本量")

P(doc, "冷启动集去掉全部滞后与滚动特征，只剩 30 个特征，MAE 由 3.664 升到 3.765（+0.101），"
       "R² 由 0.777 降到 0.767，峰值段基本不变（6.603）。代价不大，说明在本任务中，"
       "同期污染物与气象条件已经承担了大部分解释力，滞后特征提供的是边际增益。这对新站点部署是有利的："
       "没有历史序列时，精度损失约 2.8%。")
P(doc, "峰值加权集把 35 μg/m³ 以上的样本权重调为 3 倍，MAE 略降到 3.652（−0.012），但峰值段 MAE 反而升到 6.940"
       "（+0.366），峰值召回由 0.543 降到 0.514。加权把损失函数的注意力推向高值，也把大量中等浓度样本的拟合拉偏，"
       "净效果是整体略好、峰值更差。这与指南二设计该数据集时的预期相反，说明加权对极端随机树这类"
       "完全生长、叶节点只有 1 个样本的模型作用有限：叶节点均值已经由落入该叶的样本决定，"
       "权重只能改变树的形状，改变不了预测的压缩趋势。")
P(doc, "日间集只保留 06:00—22:00 的样本，训练样本减到 1075 条，在其自身的日间验证集上 MAE 3.943、"
       "峰值段 8.799，均高于其余方案。剔除夜间样本后，模型失去了夜间高值段的训练信息，"
       "而日间验证集里仍可能出现由夜间延续下来的高值，导致误差上升。"
       "“近期 60 天”方案把训练样本压缩到 1061 条（2026-09-19 之后），MAE 3.744（+0.080），"
       "峰值段 7.048（+0.474）。样本减半而误差只增加 0.08，说明数据存在较强的冗余，"
       "但这并不意味着可以继续删——峰值段误差的上升幅度是整体误差的 6 倍，稀缺样本集中在峰值，"
       "一旦删减，峰值信息最先流失。")
P(doc, "五项调整中，影响最大的是样本范围（日间集与近期 60 天），其次是特征集（冷启动），"
       "权重调整的影响最小。据此，后续仍以主用数据集为基准，不做数据方案层面的替换；"
       "冷启动集作为新站点部署的参照保留。")

# 4
H(doc, "4　案例分析与模型改进", 1)
H(doc, "4.1　误差的结构", 2)
P(doc, f"在验证集上按真实浓度段拆解：低浓度段（<35）{int(err_seg.loc[0,'样本'])} 条，"
       f"平均偏差 {err_seg.loc[0,'偏差']:+.2f}，MAE {err_seg.loc[0,'MAE']:.2f}；"
       f"峰值段（35—75）{int(err_seg.loc[1,'样本'])} 条，平均偏差 {err_seg.loc[1,'偏差']:+.2f}，"
       f"MAE {err_seg.loc[1,'MAE']:.2f}。方向很清楚：低浓度时高估，峰值时低估，"
       "模型整体向均值收缩，这正是回归模型在平方损失下的典型行为——把少数极端值往中间拉，"
       "用整体的平方误差换取局部的偏差。")
P(doc, "按小时拆解，误差最大的三个时次是 7 时（MAE 6.49，偏差 +3.24）、17 时（6.05，−1.61）、18 时（5.88，−0.42）。"
       "7 时的系统性高估与早高峰的浓度抬升有关：模型学到“7 时前后浓度上升”，但实测在部分日子并未上升，"
       "于是高估；17 至 18 时则相反，傍晚的累积过程比模型预期的更强，出现低估。"
       "按时段看，误差集中在两个转换时刻，而不是浓度水平本身，说明模型的短板在于捕捉拐点，而非拟合平缓段。")
PICP(doc, "error_analysis.png", "图 4　按小时的误差、预测—实测散点与分浓度段误差")

H(doc, "4.2　四个代表性案例", 2)
rows = []
for _, r in case_df.iterrows():
    rows.append([r["案例"], r["时间"], f"{r['实测t+3']:.1f}", f"{r['预测']:.1f}",
                 f"{r['误差']:+.1f}", f"{r['当前PM2.5']:.1f}", f"{r['3h变化']:+.1f}",
                 f"{r['风速']:.1f}", f"{r['湿度']:.0f}"])
CAP(doc, "表 4　四个代表性案例（验证集）")
TBL(doc, ["案例", "时间", "实测", "预测", "误差", "当前值", "3h 变化", "风速", "湿度"], rows,
    [2.6, 3.5, 1.4, 1.4, 1.5, 1.5, 1.8, 1.2, 1.2],
    ["l", "l", "r", "r", "r", "r", "r", "r", "r"], size=9)

P(doc, "案例一，2026-11-14 17:00，实测 45.6、预测 21.9，低估 23.7。当时浓度只有 9.8，风速 1.9 km/h，"
       "处于静风状态。之后三小时浓度依次升到 17.3、31.7、45.6，是一次典型的静稳累积过程。"
       "模型看到了“当前值低”和“风速小”，但两者在训练集中同时出现的样本很少，"
       "模型没有学到“低基数 + 静风”会在 3 小时内翻四倍，只能给出接近当前值的预测。"
       "这类案例的问题不在于特征缺失，而在于组合条件的样本稀疏。")
P(doc, "案例二，2026-11-14 18:00，实测 46.1、预测 26.2，低估 19.9。此时浓度已升到 17.3，3 小时变化 +7.9，"
       "属于上升过程中的中段。模型给出 26.2，方向正确、幅度不足，说明它对“上升趋势的延续速度”估计偏保守。"
       "这与滞后特征的设计有关：1、2、3 小时滞后与 3 小时滑动均值把趋势平滑了，"
       "在快速上升阶段，平滑值天然落后于真实曲线。")
P(doc, "案例三，2026-11-12 20:00，实测 42.0、预测 33.5，低估 8.5。该小时有 0.2 mm 降水，"
       "浓度在 3 小时内从 32.7 升到 42.0。降水通常对应湿清除、浓度下降，模型因此压低了预测，"
       "但这一次降水量很小，清除作用被夜间的累积过程抵消。说明“是否降水”这个二值特征的粒度不够，"
       "0.2 mm 与 5 mm 被同等对待，需要在后续引入降水强度分级。")
P(doc, "案例四，2026-11-08 18:00，实测 2.8、预测 20.4，高估 17.6。当时湿度 92%、降水 1.3 mm，"
       "浓度在随后几小时持续降到 2 μg/m³ 以下。模型给出 20.4，几乎等于该时刻均值的两倍，"
       "原因同上：它把“傍晚”与“中等浓度”绑定，而没有识别出强降水加高湿的清洗条件。"
       "这一例的问题比前两例更严重，因为高估会导致不必要的预警。")
P(doc, "四个案例指向三个共性问题：一是模型对峰值存在系统性压缩，尤其是低基数、静风、快速累积的组合；"
       "二是趋势特征被平滑，拐点处的响应滞后；三是降水只作为二值输入，强度信息丢失。"
       "第一、二条可以通过组合模型与概率加权缓解，第三条需要补充特征，超出本次实验的数据条件，"
       "列为下一步改进的方向。")

H(doc, "4.3　改进方案与效果", 2)
P(doc, "针对峰值压缩与整体偏差，实施三项改进并在相同验证集上比较。M1 把极端随机树与岭回归按 1:1 平均，"
       "利用两类模型的误差互补：树模型在分段处灵活，线性模型在外推时稳定。"
       "M2 与 M3 是两阶段方案：先用梯度提升分类器估计“3 小时后是否 ≥35 μg/m³”的概率，"
       "再用低浓度段与峰值段分别训练的回归器预测浓度，分别按概率软混合、按 0.5 阈值硬切换。"
       "M4 在基准预测上直接加 3 倍超标概率，用最简单的形式抵消低估。"
       "M5 在 M1 的基础上按超标概率加权：概率高时偏向树模型，概率低时偏向组合模型。结果见表 5 与图 5。")

rows = []
for _, r in imp_df.iterrows():
    rows.append([r["方案"], r["说明"], f"{r['MAE']:.3f}", f"{r['RMSE']:.3f}", f"{r['R2']:.3f}",
                 f"{r['偏差']:+.3f}", f"{r['峰值段MAE']:.3f}", f"{r['峰值召回']:.3f}", f"{r['误报率']:.3f}"])
CAP(doc, "表 5　改进方案在验证集上的比较")
TBL(doc, ["方案", "说明", "MAE", "RMSE", "R²", "偏差", "峰值段MAE", "召回", "误报率"], rows,
    [3.6, 4.6, 1.4, 1.4, 1.2, 1.4, 2.0, 1.3, 1.5],
    ["l", "l", "r", "r", "r", "r", "r", "r", "r"], size=8.5)
PICP(doc, "improvement.png", "图 5　改进前后的误差与峰值预警能力")

P(doc, f"组合模型 M1 的效果最好：MAE 由 3.664 降到 {v(imp_df,'M1 组合模型','MAE'):.3f}（−4.1%），"
       f"R² 由 0.777 升到 {v(imp_df,'M1 组合模型','R2'):.3f}，平均偏差由 +0.392 降到 {v(imp_df,'M1 组合模型','偏差'):+.3f}，"
       "几乎消除了系统性高估。线性模型负责给出平缓段的稳定基线，树模型负责刻画非线性转折，"
       "两者的误差方向在多数样本上相反，平均后相互抵消。代价是峰值段 MAE 由 6.574 升到 7.098，"
       "即整体精度换来了更均衡的偏差，但峰值没有同步改善。")
P(doc, f"两阶段方案失败得比较彻底：M2 的 MAE {v(imp_df,'M2 两阶段软混合','MAE'):.3f}、"
       f"M3 的 {v(imp_df,'M3 两阶段硬切换','MAE'):.3f}，都劣于基准，峰值段 MAE 高达 11.2 与 12.0。"
       "原因在样本量：开发集中峰值样本只有 158 条，切给峰值回归器后，"
       "模型要在 158 条样本上拟合 36 维输入，几乎必然过拟合；分类器本身的判别力也有限，"
       "把大量中等浓度样本误判为峰值，硬切换时误差被放大。这说明“分段建模”在有充足峰值样本时才成立，"
       "本例不具备这个条件。")
P(doc, f"M4 把峰值召回由 0.543 提到 {v(imp_df,'M4 概率抬升','峰值召回'):.3f}，代价是整体 MAE 升到 "
       f"{v(imp_df,'M4 概率抬升','MAE'):.3f}、误报率由 0.014 升到 0.017、偏差转为 +0.566。"
       f"M5 在组合模型上按概率加权，MAE {v(imp_df,'M5 概率加权组合','MAE'):.3f}、偏差 "
       f"{v(imp_df,'M5 概率加权组合','偏差'):+.3f}、峰值段 {v(imp_df,'M5 概率加权组合','峰值段MAE'):.3f}，"
       "是整体与偏差两个维度上最均衡的方案，但峰值段仍不如基准的 6.574。")
P(doc, "结论是保留 M1 与 M5 作为改进方案，二者相对基准在整体误差上有 4% 左右的稳定改善，"
       "偏差基本归零；放弃两阶段方案，其失败有明确的样本量原因，记录在案。"
       "峰值压缩的问题没有得到解决——四个案例中的前两个仍会被低估，这需要在数据层面补充"
       "边界层高度、能见度等直接反映混合层厚度的要素，或引入相邻站点的空间信息，超出本次实验范围。")

# 5
H(doc, "5　稳定性检验与最终测试", 1)
H(doc, "5.1　重复验证", 2)
P(doc, "取两套方案：S1 为调参后的极端随机树，S2 为概率加权组合（M5）。改变两项实验设置重复验证："
       "一是在 80/20 划分下换 5 个随机种子（42、7、2024、123、999）重新训练；"
       "二是把验证比例改为 75/25，再用同样 5 个种子重跑。两套方案在每一轮使用完全相同的划分与指标。"
       "结果见表 6 与图 6。")

rows = []
for _, r in stab_sum.iterrows():
    rows.append([r["验证比例"], r["方案"], f"{r['MAE均值']:.3f}", f"{r['MAE标准差']:.3f}",
                 f"{r['峰值MAE均值']:.3f}", f"{r['峰值MAE标准差']:.3f}", f"{r['召回均值']:.3f}"])
CAP(doc, "表 6　两套方案在 2 种划分 × 5 个种子下的重复验证结果")
TBL(doc, ["划分", "方案", "MAE 均值", "MAE 标准差", "峰值MAE 均值", "峰值MAE 标准差", "召回均值"],
    rows, [2.0, 3.0, 2.3, 2.5, 2.6, 2.8, 2.2],
    ["c", "l", "r", "r", "r", "r", "r"], size=9)
PICP(doc, "stability.png", "图 6　两套方案在不同种子与划分下的误差波动")

P(doc, f"波动很小。S1 的 MAE 标准差在 80/20 划分下为 0.035、75/25 下为 0.017；"
       f"S2 分别为 0.021 与 0.009，比 S1 更稳定。两种划分下 S2 的 MAE 均值都比 S1 低 0.17 至 0.19，"
       "且 10 轮中每一轮的差值都落在 −0.13 至 −0.18 之间，符号从未反转。"
       "峰值段则相反：S1 在 10 轮中始终优于 S2（6.58 至 6.78 对 7.01 至 7.26），差距约 0.4 至 0.7。"
       "两套方案的优劣关系因此是稳定的、方向相反的：S2 整体更准、偏差更小，S1 峰值更准。"
       "这一结论支持把它们都保留，分别用于常规预测与峰值核查，而不是二选一。")

H(doc, "5.2　预留测试集上的最终测试", 2)
P(doc, "用完整训练集（1896 条）重新训练，在从未参与任何选择的测试集（474 条，2026-11-18—12-07）上评价，"
       "结果见表 7、表 8 与图 7。")

rows = []
for _, r in fin_df.iterrows():
    rows.append([r["方案"], r["说明"], f"{r['MAE']:.3f}", f"{r['RMSE']:.3f}", f"{r['R2']:.3f}",
                 f"{r['偏差']:+.3f}", f"{r['峰值段MAE']:.3f}", f"{r['峰值召回']:.3f}", f"{r['误报率']:.3f}"])
CAP(doc, "表 7　预留测试集上的最终结果（474 条）")
TBL(doc, ["方案", "说明", "MAE", "RMSE", "R²", "偏差", "峰值段MAE", "召回", "误报率"], rows,
    [3.7, 4.3, 1.4, 1.4, 1.2, 1.4, 2.0, 1.3, 1.5],
    ["l", "l", "r", "r", "r", "r", "r", "r", "r"], size=8.5)

rows = []
for _, r in seg_df.iterrows():
    rows.append([r["index"], int(r["样本"]), f"{r['S1_MAE']:.3f}", f"{r['S2_MAE']:.3f}",
                 f"{r['持续_MAE']:.3f}"])
CAP(doc, "表 8　测试集分浓度段误差")
TBL(doc, ["真实浓度段", "样本", "S1 MAE", "S2 MAE", "持续性 MAE"], rows,
    [3.2, 2.4, 2.8, 2.8, 3.2], ["c", "c", "r", "r", "r"], size=9.5)
PICP(doc, "final_test.png", "图 7　预留测试集的时间序列与散点")

P(doc, f"测试集上，极端随机树 S1 的 MAE 最低（{v(fin_df,'S1 调参极端随机树','MAE'):.3f}），"
       f"概率加权组合 S2 为 {v(fin_df,'S2 概率加权组合（入选）','MAE'):.3f}，相差 0.024，"
       f"落在第 5.1 节 0.02 至 0.04 的种子波动范围内，可以视为等价；两者都明显优于持续性基线"
       f"（{v(fin_df,'持续性基线','MAE'):.3f}）与岭回归（{v(fin_df,'岭回归','MAE'):.3f}）。"
       "但验证集上 S2 稳定领先 4%、测试集上却被 S1 反超 0.6%，说明这 4% 的改进在时间外推时没有复现，"
       "部分来自验证集本身的特性。相对基线的改进则稳定成立：测试集 MAE 降低 15.5%，R² 由 0.684 升到 0.806。")
P(doc, f"峰值段的差异更值得注意。测试集上岭回归的峰值段 MAE 最低（{v(fin_df,'岭回归','峰值段MAE'):.3f}），"
       f"S2 为 {v(fin_df,'S2 概率加权组合（入选）','峰值段MAE'):.3f}，S1 为 {v(fin_df,'S1 调参极端随机树','峰值段MAE'):.3f}，"
       f"持续性基线 {v(fin_df,'持续性基线','峰值段MAE'):.3f}。也就是说，在 58 个峰值样本上，"
       "极端随机树几乎没有比“把当前值当作 3 小时后的值”更好，只有岭回归略有改善。"
       "这与验证集的结论相反（验证集上树模型峰值段 6.57 对基线 10.36），"
       "原因是测试集包含 11 月末至 12 月初的几次强累积过程，浓度最高到 73.6，超出验证集的分布范围，"
       "树模型的结构决定了它无法外推到训练时未见过的区间，而线性模型的外推不受此限制。"
       "这是一个需要在报告中如实交代的局限：模型在分布内表现良好，在分布外的极端峰值上不如简单基线。")

H(doc, "5.3　入选方案、保存与适用边界", 2)
P(doc, "最终保留两个模型，各自用途不同。S1 极端随机树作为主预测模型：测试集 MAE 4.087、R² 0.806、"
       "偏差 −0.728，整体误差最低，结构简单、训练与推理都很快，适合逐小时出数。"
       "S2 概率加权组合作为并列模型保留：它在验证集上 10 轮全部优于 S1、偏差接近 0，"
       "在浓度分布与训练期接近时更稳，适合作为交叉核对；代价是峰值段略差。"
       "岭回归不再作为主模型，但它在峰值段上的表现（测试集 9.163）说明线性结构在外推时有优势，"
       "留作峰值时段的参考。峰值加权、两阶段方案不入选，理由已在第 3、4 节说明。")
P(doc, "模型以 joblib 序列化保存：models/model_et.joblib 为 S1，models/model_final.joblib 为 S2"
       "（含极端随机树、岭回归、超标分类器与特征清单），models/manifest.json 记录任务定义、"
       "特征列表、训练与测试区间、入选理由和测试指标。加载后按 manifest 中的特征顺序构造输入即可推理，"
       "不需要重新拟合。")
P(doc, "适用边界有三条。第一，时间上只覆盖 2026 年 8 月末至 12 月初，模型没有见过春季沙尘与隆冬重污染，"
       "在这两类过程中不应直接使用。第二，空间上只有南宁市中心一个格点，不代表具体监测站，"
       "也不适用于其他城市。第三，浓度上模型在 10 至 45 μg/m³ 的分布内可靠，"
       "超过 60 μg/m³ 时系统性低估，若用于重污染预警，应以岭回归或持续性基线作为下限保障，"
       "不能单独依赖树模型。后续改进的方向是补充边界层高度与能见度、引入降水强度分级、"
       "以及用相邻站点做空间约束。")

# 附录
doc.add_page_break()
H(doc, "附录 A　运行说明与模型读取", 1)
P(doc, "环境为 Windows 11、Python 3.13，依赖见 requirements.txt（pandas、numpy、scikit-learn、"
       "matplotlib、joblib、requests、python-docx）。全部脚本位于 src 目录，以项目根目录为工作目录运行，"
       "第 1 至第 9 步按以下顺序执行。")
for line in ("python src/stage3_compare.py      # 第 1—2 步：指标设定、参照方法与初始对照",
             "python src/stage3_tune.py         # 第 3 步：三组网格搜索",
             "python src/stage3_schemes.py      # 第 4 步：五种数据方案比较",
             "python src/stage3_cases.py        # 第 5 步：误差拆解与四个案例",
             "python src/stage3_improve.py      # 第 6 步：五种改进方案比较",
             "python src/stage3_stability.py    # 第 7 步：2 种划分 × 5 个种子",
             "python src/stage3_final.py        # 第 8—9 步：测试集评价与模型保存"):
    p = P(doc, line, indent=False, size=10)
    p.paragraph_format.left_indent = Cm(0.74)
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_before = Pt(2)

P(doc, "各脚本的输出统一落在 outputs/tables3（CSV）与 outputs/figures3（PNG），模型落在 models。"
       "读取已保存的模型并预测的示例代码如下：")
code = ("import json, joblib, pandas as pd\n"
        "bundle = joblib.load('models/model_final.joblib')\n"
        "feats = bundle['features']\n"
        "df = pd.read_csv('data/final/dataset_main.csv', encoding='utf-8-sig',\n"
        "                 parse_dates=['time'])\n"
        "row = df[df['split'] == 'test'].tail(1)\n"
        "p_et = bundle['et'].predict(row[feats])\n"
        "p_ridge = bundle['ridge'].predict(row[feats])\n"
        "p_peak = bundle['clf'].predict_proba(row[feats])[:, 1]\n"
        "pred = p_peak * p_et + (1 - p_peak) * (0.5 * p_et + 0.5 * p_ridge)\n"
        "print(round(float(pred[0]), 2))")
p = P(doc, code, indent=False, size=10)
p.paragraph_format.left_indent = Cm(0.74)
p.paragraph_format.line_spacing = 1.0
P(doc, "特征顺序以 manifest.json 的 features 字段为准，列名需与数据集一致；"
       "若更换数据源，应先按指南二的口径统一，再进入推理。"
       "代码仓库地址为 https://github.com/oilleelssq-wq/nanning-pm2.5 。", before=6)

doc.save(OUT)
print("saved:", OUT)