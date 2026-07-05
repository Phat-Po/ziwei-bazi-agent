"""把本地 MD 解读报告转成适合手机或读盘阅读的 PDF。

用法示例：
    python3 scripts/md_to_mobile_pdf.py \
        data/records/readings/20260706_213705_Master-popo-panorama/panorama_interpret.md

    python3 scripts/md_to_mobile_pdf.py --layout reader \
        data/records/readings/20260707_005237_Master-Popo/20260707_005237_report.md

输出：
    与输入文件同目录的 <原文件名>_mobile.pdf（默认手机版）
    或 <原文件名>_reader.pdf（读盘/平板/电脑版）
"""

from __future__ import annotations

import argparse
import re
from datetime import datetime
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import portrait
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    ListFlowable,
    ListItem,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)


FONT_LIGHT = "/System/Library/Fonts/STHeiti Light.ttc"
FONT_MEDIUM = "/System/Library/Fonts/STHeiti Medium.ttc"

# 布局预设：手机阅读 / 读盘阅读（平板/电脑/打印）
LAYOUTS = {
    "mobile": {
        "page": portrait((360, 640)),
        "lm": 14 * mm,
        "rm": 14 * mm,
        "tm": 16 * mm,
        "bm": 18 * mm,
        "cover_title": 22,
        "cover_title_leading": 30,
        "cover_sub": 11,
        "cover_sub_leading": 17,
        "cover_hint": 9,
        "title": 18,
        "title_leading": 24,
        "meta": 9.5,
        "h2": 14,
        "h2_leading": 20,
        "h3": 11.5,
        "h3_leading": 17,
        "body": 10.5,
        "body_leading": 18,
        "bullet": 10.2,
        "bullet_leading": 17,
        "quote": 10.2,
        "quote_leading": 17,
        "label": 10.5,
        "label_leading": 17,
        "small": 7.8,
        "small_leading": 11,
        "foot": 7.6,
    },
    "reader": {
        "page": portrait((419, 595)),  # A5
        "lm": 18 * mm,
        "rm": 18 * mm,
        "tm": 18 * mm,
        "bm": 22 * mm,
        "cover_title": 26,
        "cover_title_leading": 34,
        "cover_sub": 12,
        "cover_sub_leading": 18,
        "cover_hint": 10,
        "title": 20,
        "title_leading": 27,
        "meta": 10.5,
        "h2": 15,
        "h2_leading": 21,
        "h3": 12.5,
        "h3_leading": 18,
        "body": 11.5,
        "body_leading": 20,
        "bullet": 11,
        "bullet_leading": 19,
        "quote": 11,
        "quote_leading": 18,
        "label": 11,
        "label_leading": 18,
        "small": 8.5,
        "small_leading": 12,
        "foot": 8,
    },
}

C_INK = HexColor("#1f2a3d")
C_MUTED = HexColor("#6b7689")
C_TITLE = HexColor("#1f3354")
C_H2 = HexColor("#2a3f5f")
C_H3 = HexColor("#3b4a60")
C_ACCENT = HexColor("#c89b3c")
C_ACCENT_SOFT = HexColor("#fbe9b8")
C_RULE = HexColor("#dfe3ec")
C_QUOTE_BG = HexColor("#f5f0e3")
C_QUOTE_BORDER = HexColor("#c89b3c")
C_COVER_BG = HexColor("#1f3354")
C_COVER_FG = HexColor("#f7f3e8")
C_COVER_ACCENT = HexColor("#c89b3c")
C_FOOT = HexColor("#9098a8")


def escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def inline_markup(text: str) -> str:
    text = escape(text)
    text = re.sub(
        r"\*\*(.+?)\*\*",
        r'<font backColor="#fbe9b8" color="#1f2a3d"><b>\1</b></font>',
        text,
    )
    text = re.sub(
        r"`(.+?)`",
        r'<font color="#5a6478" backColor="#eef0f4">\1</font>',
        text,
    )
    return text


def clean_heading(text: str) -> str:
    return re.sub(r"^#+\s*", "", text).strip()


def make_styles(p: dict):
    base = getSampleStyleSheet()
    cover_title = ParagraphStyle(
        "coverTitle",
        parent=base["Title"],
        fontName="STHeitiMedium",
        fontSize=p["cover_title"],
        leading=p["cover_title_leading"],
        alignment=TA_CENTER,
        textColor=C_COVER_FG,
        spaceAfter=10,
    )
    cover_sub = ParagraphStyle(
        "coverSub",
        parent=base["BodyText"],
        fontName="STHeitiLight",
        fontSize=p["cover_sub"],
        leading=p["cover_sub_leading"],
        alignment=TA_CENTER,
        textColor=C_COVER_FG,
        spaceAfter=4,
    )
    cover_hint = ParagraphStyle(
        "coverHint",
        parent=base["BodyText"],
        fontName="STHeitiLight",
        fontSize=p["cover_hint"],
        leading=14,
        alignment=TA_CENTER,
        textColor=HexColor("#a9b3c4"),
        spaceAfter=4,
    )
    title = ParagraphStyle(
        "title",
        parent=base["Title"],
        fontName="STHeitiMedium",
        fontSize=p["title"],
        leading=p["title_leading"],
        alignment=TA_CENTER,
        textColor=C_TITLE,
        spaceAfter=8,
    )
    meta = ParagraphStyle(
        "meta",
        parent=base["BodyText"],
        fontName="STHeitiLight",
        fontSize=p["meta"],
        leading=14,
        alignment=TA_CENTER,
        textColor=C_MUTED,
        spaceAfter=2,
    )
    h2 = ParagraphStyle(
        "h2",
        parent=base["Heading2"],
        fontName="STHeitiMedium",
        fontSize=p["h2"],
        leading=p["h2_leading"],
        textColor=C_H2,
        spaceBefore=12,
        spaceAfter=6,
        keepWithNext=True,
    )
    h3 = ParagraphStyle(
        "h3",
        parent=base["Heading3"],
        fontName="STHeitiMedium",
        fontSize=p["h3"],
        leading=p["h3_leading"],
        textColor=C_H3,
        spaceBefore=8,
        spaceAfter=4,
        keepWithNext=True,
    )
    body = ParagraphStyle(
        "body",
        parent=base["BodyText"],
        fontName="STHeitiLight",
        fontSize=p["body"],
        leading=p["body_leading"],
        firstLineIndent=0,
        textColor=C_INK,
        spaceAfter=5,
    )
    quote = ParagraphStyle(
        "quote",
        parent=base["BodyText"],
        fontName="STHeitiLight",
        fontSize=p["quote"],
        leading=p["quote_leading"],
        leftIndent=10,
        rightIndent=4,
        textColor=HexColor("#4d6077"),
        backColor=C_QUOTE_BG,
        borderColor=C_QUOTE_BORDER,
        borderWidth=0,
        leftBorderWidth=2.5,
        borderPadding=(6, 6, 6, 6),
        spaceBefore=4,
        spaceAfter=8,
    )
    small = ParagraphStyle(
        "small",
        parent=base["BodyText"],
        fontName="STHeitiLight",
        fontSize=p["small"],
        leading=p["small_leading"],
        leftIndent=0,
        rightIndent=0,
        textColor=C_MUTED,
        backColor=HexColor("#f4f5f8"),
        borderColor=HexColor("#e2e6ee"),
        borderWidth=0.4,
        borderPadding=(4, 4, 4, 4),
        spaceBefore=2,
        spaceAfter=8,
    )
    bullet = ParagraphStyle(
        "bullet",
        parent=body,
        firstLineIndent=0,
        leftIndent=10,
        fontSize=p["bullet"],
        leading=p["bullet_leading"],
        spaceAfter=4,
    )
    label = ParagraphStyle(
        "label",
        parent=base["BodyText"],
        fontName="STHeitiMedium",
        fontSize=p["label"],
        leading=p["label_leading"],
        textColor=HexColor("#2f4963"),
        backColor=HexColor("#eef2f9"),
        borderPadding=(5, 5, 5, 5),
        spaceBefore=4,
        spaceAfter=6,
    )
    foot = ParagraphStyle(
        "foot",
        parent=base["BodyText"],
        fontName="STHeitiLight",
        fontSize=p["foot"],
        leading=11,
        alignment=TA_CENTER,
        textColor=C_FOOT,
        spaceAfter=2,
    )
    return dict(
        cover_title=cover_title,
        cover_sub=cover_sub,
        cover_hint=cover_hint,
        title=title,
        meta=meta,
        h2=h2,
        h3=h3,
        body=body,
        quote=quote,
        small=small,
        bullet=bullet,
        label=label,
        foot=foot,
    )


def h2_decorator(label_text: str, st: ParagraphStyle) -> list:
    text = inline_markup(label_text)
    bullet_text = f'<font color="#c89b3c">▍</font>&nbsp;{text}'
    return [Paragraph(bullet_text, st)]


def build_cover(st, title_text: str, subtitle: str, when: str, p: dict):
    flows = []
    flows.append(Spacer(1, 60))
    flows.append(
        HRFlowable(
            width="60%",
            thickness=0.8,
            color=C_COVER_ACCENT,
            hAlign="CENTER",
            spaceBefore=0,
            spaceAfter=18,
        )
    )
    flows.append(Paragraph(escape(title_text), st["cover_title"]))
    if subtitle:
        flows.append(Paragraph(escape(subtitle), st["cover_sub"]))
    flows.append(Spacer(1, 6))
    flows.append(Paragraph("紫微斗數 · 整體解讀", st["cover_hint"]))
    flows.append(Spacer(1, 24))
    flows.append(
        HRFlowable(
            width="60%",
            thickness=0.8,
            color=C_COVER_ACCENT,
            hAlign="CENTER",
            spaceBefore=0,
            spaceAfter=20,
        )
    )
    if when:
        flows.append(Paragraph(escape(when), st["cover_sub"]))
    flows.append(Spacer(1, 12))
    flows.append(
        Paragraph("僅作術數參考，不替代醫療、法律、財務專業意見", st["cover_hint"])
    )
    return flows


def build_story(md: str, layout: str):
    p = LAYOUTS[layout]
    pdfmetrics.registerFont(TTFont("STHeitiLight", FONT_LIGHT))
    pdfmetrics.registerFont(TTFont("STHeitiMedium", FONT_MEDIUM))
    st = make_styles(p)

    lines = md.splitlines()

    title_text = "解讀報告"
    for raw in lines:
        line = raw.rstrip()
        if line.startswith("# "):
            title_text = clean_heading(line)
            break

    subtitle = "手機閱讀版" if layout == "mobile" else "讀盤版"
    when = datetime.now().strftime("%Y-%m-%d")

    story: list = []
    pending_bullets: list[str] = []

    def flush_bullets():
        nonlocal pending_bullets
        if pending_bullets:
            items = [
                ListItem(Paragraph(inline_markup(x), st["bullet"]), bulletColor=C_H2)
                for x in pending_bullets
            ]
            story.append(
                ListFlowable(
                    items,
                    bulletType="bullet",
                    leftIndent=12,
                    bulletFontName="STHeitiLight",
                    bulletColor=C_H2,
                )
            )
            pending_bullets = []

    story.extend(build_cover(st, title_text, subtitle, when, p))
    story.append(PageBreak())

    for raw in lines:
        line = raw.rstrip()
        if not line:
            flush_bullets()
            story.append(Spacer(1, 3))
            continue
        if line == "---":
            flush_bullets()
            story.append(
                HRFlowable(
                    width="100%",
                    thickness=0.4,
                    color=C_RULE,
                    spaceBefore=4,
                    spaceAfter=8,
                )
            )
            continue
        if line.startswith("# "):
            flush_bullets()
            continue
        if line.startswith("## "):
            flush_bullets()
            story.extend(h2_decorator(clean_heading(line), st["h2"]))
            continue
        if line.startswith("### "):
            flush_bullets()
            story.append(Paragraph(inline_markup(clean_heading(line)), st["h3"]))
            continue
        if line.startswith("> "):
            flush_bullets()
            story.append(Paragraph(inline_markup(line[2:].strip()), st["quote"]))
            continue
        if line.startswith("- "):
            pending_bullets.append(line[2:].strip())
            continue
        if line.startswith("**") and line.endswith("**"):
            flush_bullets()
            story.append(Paragraph(inline_markup(line), st["label"]))
            continue
        flush_bullets()
        story.append(Paragraph(inline_markup(line), st["body"]))

    flush_bullets()
    return story, title_text


def build_pdf(md_path: Path, pdf_path: Path, layout: str):
    p = LAYOUTS[layout]
    md = md_path.read_text(encoding="utf-8")
    story, title_text = build_story(md, layout)
    suffix = "手機版" if layout == "mobile" else "讀盤版"

    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=p["page"],
        leftMargin=p["lm"],
        rightMargin=p["rm"],
        topMargin=p["tm"],
        bottomMargin=p["bm"],
        title=f"{title_text}（{suffix}）",
        author="Local Divination Agent",
    )

    page = p["page"]

    def page_chrome(canvas, doc_):
        canvas.saveState()
        canvas.setStrokeColor(HexColor("#e2d4a8"))
        canvas.setLineWidth(0.4)
        canvas.line(p["lm"], page[1] - 9 * mm, page[0] - p["rm"], page[1] - 9 * mm)
        canvas.setFont("STHeitiLight", p["foot"])
        canvas.setFillColor(C_FOOT)
        canvas.drawCentredString(page[0] / 2, 8 * mm, f"— {canvas.getPageNumber()} —")
        canvas.restoreState()

    def cover_chrome(canvas, doc_):
        canvas.saveState()
        canvas.setFillColor(C_COVER_BG)
        canvas.rect(0, 0, page[0], page[1], fill=1, stroke=0)
        canvas.setStrokeColor(C_COVER_ACCENT)
        canvas.setLineWidth(0.6)
        canvas.line(
            p["lm"] + 6 * mm,
            page[1] - 22 * mm,
            page[0] - p["rm"] - 6 * mm,
            page[1] - 22 * mm,
        )
        canvas.restoreState()

    doc.build(story, onFirstPage=cover_chrome, onLaterPages=page_chrome)


def main() -> None:
    parser = argparse.ArgumentParser(description="把 MD 解读报告转成 PDF")
    parser.add_argument("md_path", type=Path, help="输入 Markdown 文件路径")
    parser.add_argument(
        "--out",
        "-o",
        type=Path,
        default=None,
        help="输出 PDF 路径",
    )
    parser.add_argument(
        "--layout",
        "-l",
        choices=["mobile", "reader"],
        default="mobile",
        help="布局：mobile（手机版）/ reader（读盘/平板版）",
    )
    args = parser.parse_args()

    if not args.md_path.exists():
        raise SystemExit(f"文件不存在：{args.md_path}")

    suffix = "_mobile.pdf" if args.layout == "mobile" else "_reader.pdf"
    pdf_path = args.out or args.md_path.with_name(f"{args.md_path.stem}{suffix}")
    build_pdf(args.md_path, pdf_path, args.layout)
    size = pdf_path.stat().st_size
    print(f"OK  {pdf_path}  ({size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
