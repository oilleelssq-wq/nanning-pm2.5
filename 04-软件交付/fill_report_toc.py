# -*- coding: utf-8 -*-
"""
把《项目报告》目录页码填上。
目录是静态条目（不用 Word 域，避免打开时是空白），页码由导出 PDF 后反查标题所在页得到。
用法：python 04-软件交付/fill_report_toc.py <报告.docx> <同名预览.pdf>
"""

import re
import sys

from docx import Document
from pypdf import PdfReader


def norm(s):
    """去掉所有空白（含全角空格），便于标题匹配。"""
    return re.sub(r"[\s\u3000]+", "", s)


def main(docx_path, pdf_path):
    reader = PdfReader(pdf_path)
    pages = [norm(p.extract_text() or "") for p in reader.pages]
    # 封面 1 页 + 目录 1 页，正文页码从第 3 张物理页重新从 1 开始
    offset = 2

    doc = Document(docx_path)
    filled = 0
    for p in doc.paragraphs:
        if "\t" not in p.text:
            continue
        title = p.text.split("\t")[0].strip()
        key = norm(title)
        if not key:
            continue
        page = None
        for i, text in enumerate(pages):
            if i < offset:
                continue
            if key in text:
                page = i + 1 - offset
                break
        if page is None:
            print("未找到标题：", title)
            continue
        for r in p.runs[1:]:
            r._element.getparent().remove(r._element)
        p.runs[0].text = f"{title}\t{page}"
        filled += 1
        print(f"{title} -> {page}")

    doc.save(docx_path)
    print("已回填条目数：", filled)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])