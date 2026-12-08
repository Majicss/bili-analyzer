# -*- coding: utf-8 -*-
"""报告 PDF 渲染、叙事模板（Jinja2）与导出辅助，供 views 调用。"""
from __future__ import annotations

import html as html_lib
import json
import re
from io import BytesIO
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

_TEMPLATE_DIR = Path(__file__).resolve().parent / "report_templates"


def is_violence_item(item):
    """与 views.is_violence_item 保持一致（避免 report_export ↔ views 循环导入）。"""
    if not item:
        return False
    if item.get("violence") == 1:
        return True
    if "violence_prob" in item:
        return item.get("violence_prob", 0) > 0.5
    return False


def _e(text) -> str:
    if text is None:
        return ""
    return html_lib.escape(str(text))


def _iter_cjk_font_file_paths():
    """按优先级枚举系统内常见中日韩字体路径（.ttf 优先于 .ttc）。"""
    import os

    windir = os.environ.get("WINDIR") or os.environ.get("SystemRoot") or r"C:\Windows"
    wfonts = os.path.join(windir, "Fonts")
    for p in (
        os.path.join(wfonts, "msyh.ttf"),
        os.path.join(wfonts, "simhei.ttf"),
        os.path.join(wfonts, "simsunb.ttf"),
        os.path.join(wfonts, "msyhbd.ttf"),
        os.path.join(wfonts, "simsun.ttc"),
        os.path.join(wfonts, "msyh.ttc"),
    ):
        yield p
    for p in (
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
        "/usr/share/fonts/truetype/arphic/uming.ttc",
    ):
        yield p
    home = os.path.expanduser("~")
    for p in (
        "/System/Library/Fonts/PingFang.ttc",
        "/Library/Fonts/Arial Unicode.ttf",
        os.path.join(home, "Library/Fonts/Arial Unicode.ttf"),
    ):
        yield p


def _pdf_plaintext_fpdf2(text: str, title: str = "Report") -> bytes:
    """不依赖 xhtml2pdf：用 fpdf2 + 系统字体生成 UTF-8 纯文本 PDF（作兜底）。"""
    import os

    from fpdf import FPDF
    from fpdf.errors import FPDFException

    try:
        from fpdf.enums import WrapMode

        wrap_char = WrapMode.CHAR
    except Exception:
        wrap_char = "CHAR"

    candidates = [p for p in _iter_cjk_font_file_paths() if p and os.path.isfile(p)]
    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_margins(left=15, top=15, right=15)
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.add_page()
    font_ok = False
    for fp in candidates:
        try:
            pdf.add_font("ReportCN", "", fp)
            pdf.set_font("ReportCN", "", 10)
            font_ok = True
            break
        except Exception:
            continue
    if not font_ok:
        pdf.set_font("Helvetica", "", 9)
        pdf.multi_cell(
            0,
            5,
            "Note: Chinese fonts not found. Install: pip install xhtml2pdf markdown\n\n",
        )

    epw = pdf.w - pdf.l_margin - pdf.r_margin

    def _safe_multi_cell(line_h: float, text_chunk: str) -> None:
        text_chunk = (text_chunk or "").rstrip()
        if not text_chunk:
            pdf.ln(line_h)
            return
        try:
            pdf.multi_cell(epw, line_h, text_chunk, wrapmode=wrap_char)
            return
        except FPDFException:
            pass
        except Exception:
            try:
                pdf.multi_cell(epw, line_h, text_chunk.encode("ascii", "replace").decode("ascii"))
                return
            except Exception:
                return
        # 极端情况：某些字符宽度大于可用宽度 → 拆成单字符写入
        for ch in text_chunk:
            try:
                pdf.multi_cell(epw, line_h, ch, wrapmode=wrap_char)
            except Exception:
                continue

    safe_title = (title or "Report").replace("\n", " ").strip()[:120] or "Report"
    pdf.set_font_size(14 if font_ok else 11)
    _safe_multi_cell(7, safe_title)
    pdf.ln(2)
    if font_ok:
        pdf.set_font("ReportCN", "", 10)
    else:
        pdf.set_font("Helvetica", "", 9)

    for block in (text or "").split("\n\n"):
        for line in block.split("\n"):
            _safe_multi_cell(5.5, line[:2000])
        pdf.ln(1)

    out = pdf.output()
    if isinstance(out, str):
        return out.encode("latin-1", "replace")
    return bytes(out)


_PDF_PLATYPUS_FONT = "BiliReportCJK"
_PDF_PLATYPUS_FONT_OK: bool | None = None


def _ensure_platypus_cjk_font() -> str:
    """向 reportlab 注册一次中文字体；返回可用字体名（无可用则回退 Helvetica）。"""
    global _PDF_PLATYPUS_FONT_OK
    import os

    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    if _PDF_PLATYPUS_FONT_OK is True:
        return _PDF_PLATYPUS_FONT
    if _PDF_PLATYPUS_FONT in pdfmetrics.getRegisteredFontNames():
        _PDF_PLATYPUS_FONT_OK = True
        return _PDF_PLATYPUS_FONT
    for fp in _iter_cjk_font_file_paths():
        if not (fp and os.path.isfile(fp)):
            continue
        try:
            if fp.lower().endswith((".ttc", ".ttcf")):
                try:
                    pdfmetrics.registerFont(TTFont(_PDF_PLATYPUS_FONT, fp, subfontIndex=0))
                except TypeError:
                    pdfmetrics.registerFont(TTFont(_PDF_PLATYPUS_FONT, fp))
            else:
                pdfmetrics.registerFont(TTFont(_PDF_PLATYPUS_FONT, fp))
            _PDF_PLATYPUS_FONT_OK = True
            return _PDF_PLATYPUS_FONT
        except Exception:
            continue
    _PDF_PLATYPUS_FONT_OK = False
    return "Helvetica"


def _md_inline_to_rl(text: str) -> str:
    """Markdown 行内 → ReportLab Paragraph 标签子集。
    注意：行内代码不能用 Courier 字体（无中文字形会变方块），保留默认 CJK 字体，仅加底色。
    """
    s = html_lib.escape(text or "")
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"__(.+?)__", r"<b>\1</b>", s)
    s = re.sub(r"\*(.+?)\*", r"<i>\1</i>", s)
    s = re.sub(r"`(.+?)`", r'<font backColor="#f3f3f3">\1</font>', s)
    return s


def render_pdf_from_markdown(md: str, title: "str | None" = None) -> bytes:
    """使用 ReportLab Platypus 渲染 Markdown，外观贴近前端报告（标题、卡片、表格、列表、引用块）。"""
    from io import BytesIO

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        HRFlowable,
        ListFlowable,
        ListItem,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    font = _ensure_platypus_cjk_font()
    deep = colors.HexColor("#294d61")
    accent = colors.HexColor("#faa943")
    body_color = colors.HexColor("#2f3e47")
    soft = colors.HexColor("#7b8ba5")
    grid_color = colors.HexColor("#dddddd")
    head_bg = colors.HexColor("#eef4f4")
    quote_bg = colors.HexColor("#fff7e6")

    s_h1 = ParagraphStyle("h1", fontName=font, fontSize=20, leading=26, textColor=deep, spaceAfter=4)
    s_h2 = ParagraphStyle("h2", fontName=font, fontSize=14, leading=20, textColor=colors.HexColor("#425d5f"),
                          spaceBefore=14, spaceAfter=6)
    s_h3 = ParagraphStyle("h3", fontName=font, fontSize=12, leading=18, textColor=colors.HexColor("#556d6f"),
                          spaceBefore=10, spaceAfter=4)
    s_body = ParagraphStyle("body", fontName=font, fontSize=10.5, leading=16, textColor=body_color,
                            spaceBefore=2, spaceAfter=2)
    s_quote = ParagraphStyle("quote", fontName=font, fontSize=10, leading=16,
                             textColor=colors.HexColor("#556d6f"),
                             leftIndent=10, rightIndent=4, borderPadding=8,
                             backColor=quote_bg, borderColor=accent, borderWidth=0)

    flowables: list = []
    if title:
        flowables.append(Paragraph(html_lib.escape(title), s_h1))
        flowables.append(HRFlowable(width="100%", thickness=2, color=accent, spaceBefore=2, spaceAfter=10))

    def _emit_table(rows: list) -> None:
        if not rows:
            return
        n_cols = max(len(r) for r in rows)
        rows = [r + [""] * (n_cols - len(r)) for r in rows]
        para_rows = [[Paragraph(_md_inline_to_rl(c), s_body) for c in r] for r in rows]
        t = Table(para_rows, hAlign="LEFT")
        t.setStyle(TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.5, grid_color),
            ("BACKGROUND", (0, 0), (-1, 0), head_bg),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        flowables.append(t)
        flowables.append(Spacer(1, 6))

    lines = (md or "").split("\n")
    i, n = 0, len(lines)
    while i < n:
        s = lines[i].rstrip()
        if not s.strip():
            flowables.append(Spacer(1, 4))
            i += 1
            continue
        ls = s.lstrip()
        m_h = re.match(r"^(#{1,6})\s+(.+)$", ls)
        if m_h:
            lvl = len(m_h.group(1))
            sty = s_h1 if lvl == 1 else (s_h2 if lvl == 2 else s_h3)
            flowables.append(Paragraph(_md_inline_to_rl(m_h.group(2)), sty))
            i += 1
            continue
        if re.match(r"^-{3,}$", ls):
            flowables.append(HRFlowable(width="100%", thickness=1, color=grid_color, spaceBefore=4, spaceAfter=6))
            i += 1
            continue
        if ls.startswith(">"):
            qs = []
            while i < n and lines[i].lstrip().startswith(">"):
                qs.append(lines[i].lstrip().lstrip(">").strip())
                i += 1
            flowables.append(Paragraph("<br/>".join(_md_inline_to_rl(q) for q in qs), s_quote))
            continue
        if re.match(r"^[-*]\s+", ls):
            items = []
            while i < n and re.match(r"^[-*]\s+", lines[i].lstrip()):
                t = re.sub(r"^[-*]\s+", "", lines[i].lstrip())
                items.append(ListItem(Paragraph(_md_inline_to_rl(t), s_body), leftIndent=14))
                i += 1
            flowables.append(ListFlowable(items, bulletType="bullet", start="•", leftIndent=14, bulletColor=accent))
            continue
        if re.match(r"^\d+\.\s+", ls):
            items = []
            while i < n and re.match(r"^\d+\.\s+", lines[i].lstrip()):
                t = re.sub(r"^\d+\.\s+", "", lines[i].lstrip())
                items.append(ListItem(Paragraph(_md_inline_to_rl(t), s_body), leftIndent=14))
                i += 1
            flowables.append(ListFlowable(items, bulletType="1", start="1", leftIndent=14))
            continue
        if "|" in s and i + 1 < n and re.match(r"^\s*\|?[\-:\s|]+\|?\s*$", lines[i + 1]):
            rows = []
            while i < n and "|" in lines[i] and lines[i].strip():
                if re.match(r"^\s*\|?[\-:\s|]+\|?\s*$", lines[i]):
                    i += 1
                    continue
                row = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                rows.append(row)
                i += 1
            _emit_table(rows)
            continue
        flowables.append(Paragraph(_md_inline_to_rl(s), s_body))
        i += 1

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=18 * mm, bottomMargin=18 * mm,
        title=title or "Report",
    )
    doc.build(flowables)
    return buf.getvalue()


def _setup_xhtml2pdf_chinese_fonts():
    """为 xhtml2pdf/reportlab 注册中文字体，解决中文乱码问题。"""
    import os
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    windir = os.environ.get("WINDIR") or os.environ.get("SystemRoot") or r"C:\Windows"
    font_dir = os.path.join(windir, "Fonts")
    font_candidates = [
        ("SimHei", os.path.join(font_dir, "simhei.ttf")),
        ("Microsoft YaHei", os.path.join(font_dir, "msyh.ttf")),
        ("Microsoft YaHei", os.path.join(font_dir, "msyh.ttc")),
        ("SimSun", os.path.join(font_dir, "simsun.ttc")),
    ]
    for font_name, font_path in font_candidates:
        if os.path.isfile(font_path):
            try:
                pdfmetrics.registerFont(TTFont(font_name, font_path))
                return font_name
            except Exception:
                continue
    return None


def html_to_pdf_bytes(html: str, plain_text_fallback: "str | None" = None) -> bytes:
    """
    生成 PDF：
    - 若提供 Markdown 兜底文本：用 ReportLab Platypus 渲染（带样式、表格、列表，外观贴近前端报告）。
    - 失败再退到 fpdf2 纯文本；否则才走 xhtml2pdf。
    """
    if plain_text_fallback:
        title = "Report"
        body_md = plain_text_fallback
        m = re.match(r"^\s*#\s+(.+?)\n+", body_md)
        if m:
            title = m.group(1).strip()[:120] or title
            # 抽出顶级标题后从正文里去掉，避免与 render 自带的标题重复
            body_md = body_md[m.end():]
        try:
            return render_pdf_from_markdown(body_md, title=title)
        except Exception:
            return _pdf_plaintext_fpdf2(plain_text_fallback, title=title)

    try:
        from xhtml2pdf import pisa

        _setup_xhtml2pdf_chinese_fonts()
        out = BytesIO()
        result = pisa.CreatePDF(src=html, dest=out, encoding="utf-8")
        data = out.getvalue()
        if result.err and not data:
            raise RuntimeError("xhtml2pdf 渲染失败")
        return data
    except ImportError:
        raise RuntimeError("未安装 xhtml2pdf，请执行: pip install xhtml2pdf markdown") from None


def report_dict_to_pdf_html(report: dict) -> str:
    """将聚合报告转为带简易条形图样式的 HTML，供 PDF 使用。"""
    v = report.get("video") or {}
    d = report.get("danmaku") or {}
    c = report.get("comments") or {}
    vo = report.get("violence_overview") or {}
    title = _e(v.get("title") or "弹幕与评论分析报告")
    bvid = _e(report.get("bvid") or "")
    gen_at = _e(report.get("generated_at") or "")

    segs = d.get("time_segments") or []
    max_c = max((s.get("count") or 0) for s in segs) or 1
    bars = []
    for s in segs[:12]:
        cnt = int(s.get("count") or 0)
        pct = min(100, int(round(cnt / max_c * 100)))
        lab = _e(s.get("segment") or "")
        bars.append(
            f'<tr><td class="lab">{lab}</td><td class="bar"><span style="width:{pct}%"></span></td>'
            f'<td class="num">{cnt}</td></tr>'
        )
    bars_html = "\n".join(bars) if bars else "<tr><td colspan='3'>暂无分段数据</td></tr>"

    kw_dm = "、".join(_e(x.get("word")) for x in (d.get("top_keywords") or [])[:8]) or "—"
    kw_c = "、".join(_e(x.get("word")) for x in (c.get("top_keywords") or [])[:8]) or "—"

    insights = "".join(f"<li>{_e(t)}</li>" for t in (report.get("insights") or []))
    risks = "".join(
        f"<li><span class='tag'>{_e('弹幕' if s.get('source') == 'danmaku' else '评论')}</span>{_e(s.get('content'))}</li>"
        for s in (report.get("risk_content_samples") or [])[:8]
    )

    sent_dm = d.get("sentiment") or {}
    sent_c = c.get("sentiment") or {}
    sent_line = ""
    if sent_dm or sent_c:
        sent_line = (
            f"<p><strong>情感（抽样）</strong> 弹幕 正/负：{sent_dm.get('positive', '—')}/{sent_dm.get('negative', '—')} · "
            f"评论 正/负：{sent_c.get('positive', '—')}/{sent_c.get('negative', '—')}</p>"
        )

    top_like = "".join(
        f"<li><em>{int(row.get('like') or 0)} 赞</em> {_e((row.get('content') or '')[:180])}</li>"
        for row in (c.get("top_by_like") or [])[:5]
    )

    return f"""<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml">
<head>
  <meta charset="utf-8" />
  <title>{title}</title>
  <style>
    @page {{ size a4; margin: 18mm 16mm; }}
    body {{
      font-family: "Microsoft YaHei", "PingFang SC", SimHei, sans-serif;
      font-size: 11pt; color: #2f3e47; line-height: 1.55;
    }}
    h1 {{ font-size: 20pt; color: #294d61; margin: 0 0 8px; border-bottom: 3px solid #faa943; padding-bottom: 6px; }}
    .meta {{ color: #6d7f82; font-size: 10pt; margin-bottom: 16px; }}
    h2 {{ font-size: 13pt; color: #425d5f; margin: 18px 0 8px; }}
    .card {{ background: #f8f7f2; border: 1px solid #e0ded5; border-radius: 8px; padding: 12px 14px; margin: 10px 0; }}
    table.kv {{ width: 100%; border-collapse: collapse; margin: 8px 0; }}
    table.kv td {{ border: 1px solid #ddd; padding: 6px 8px; }}
    table.kv td:first-child {{ width: 32%; background: #eef4f4; color: #425d5f; font-weight: 600; }}
    table.bar {{ width: 100%; border-collapse: collapse; font-size: 9.5pt; }}
    table.bar td.lab {{ width: 22%; white-space: nowrap; }}
    table.bar td.bar {{ width: 62%; }}
    table.bar td.bar span {{
      display: block; height: 10px; background: linear-gradient(90deg, #425d5f, #faa943);
      border-radius: 4px; min-width: 2px;
    }}
    table.bar td.num {{ width: 14%; text-align: right; color: #556d6f; }}
    ul {{ margin: 6px 0; padding-left: 18px; }}
    li {{ margin: 4px 0; }}
    .tag {{ display: inline-block; background: #e45d48; color: #fff; font-size: 8pt;
      padding: 2px 6px; border-radius: 4px; margin-right: 6px; }}
    em {{ color: #f08b2a; font-style: normal; font-weight: 600; }}
    .foot {{ margin-top: 24px; font-size: 9pt; color: #9aa8b5; border-top: 1px solid #ddd; padding-top: 8px; }}
  </style>
</head>
<body>
  <h1>弹幕与评论分析报告</h1>
  <div class="meta">BV：{bvid} · 生成时间：{gen_at}<br/>标题：{title}</div>
  <div class="card">
    <p><strong>UP 主</strong>：{_e(v.get("owner_name") or "—")} &nbsp;·&nbsp; <strong>时长</strong>：{_e(v.get("duration_label") or str(v.get("duration_seconds") or "—"))}</p>
    <p><strong>弹幕条数</strong>：{d.get("count", 0)} &nbsp;·&nbsp; <strong>评论抓取</strong>：{c.get("fetched_count", 0)} &nbsp;·&nbsp;
    <strong>风险条数</strong>：{vo.get("violence_items", 0)} / {vo.get("items_total", 0)}（{vo.get("risk_percent", 0)}%）</p>
    {sent_line}
  </div>
  <h2>结论摘要</h2>
  <ul>{insights or "<li>暂无</li>"}</ul>
  <h2>弹幕时间分布（相对热度）</h2>
  <table class="bar">{bars_html}</table>
  <h2>关键词</h2>
  <div class="card"><p><strong>弹幕 Top</strong>：{kw_dm}</p><p><strong>评论 Top</strong>：{kw_c}</p></div>
  <h2>高赞评论摘录</h2>
  <ul>{top_like or "<li>暂无</li>"}</ul>
  <h2>风险文本样例</h2>
  <ul>{risks or "<li>暂无</li>"}</ul>
  <div class="foot">本 PDF 由 BiliAnalyzer 根据系统聚合数据自动生成，仅供参考。</div>
</body>
</html>"""


def markdown_to_html_fragment(md: str) -> str:
    import markdown

    # 避免 extra 引入过多 HTML 特性导致 xhtml2pdf 解析失败
    return markdown.markdown(
        md,
        extensions=["tables", "fenced_code", "nl2br"],
        output_format="html5",
    )


def narrative_md_to_pdf_html(md: str, title: str = "叙事分析报告") -> str:
    body = markdown_to_html_fragment(md)
    t = _e(title)
    return f"""<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml">
<head>
  <meta charset="utf-8" />
  <title>{t}</title>
  <style>
    @page {{ size a4; margin: 18mm 16mm; }}
    body {{
      font-family: "Microsoft YaHei", "PingFang SC", SimHei, sans-serif;
      font-size: 11pt; color: #2f3e47; line-height: 1.65;
    }}
    h1 {{ font-size: 18pt; color: #294d61; border-bottom: 3px solid #faa943; padding-bottom: 6px; }}
    h2 {{ font-size: 13pt; color: #425d5f; margin-top: 18px; }}
    table {{ border-collapse: collapse; width: 100%; margin: 10px 0; font-size: 10pt; }}
    th, td {{ border: 1px solid #ccc; padding: 6px 8px; text-align: left; }}
    th {{ background: #eef4f4; }}
    ul {{ padding-left: 20px; }}
    strong {{ color: #294d61; }}
    hr {{ border: none; border-top: 1px solid #ddd; margin: 20px 0; }}
  </style>
</head>
<body>
{body}
</body>
</html>"""


def _viol_ratio_score(ratio: float) -> int:
    if ratio < 0.01:
        return 0
    if ratio < 0.05:
        return 3
    if ratio <= 0.10:
        return 6
    return 10


def _neg_ratio_score(neg_ratio: float) -> int:
    return _viol_ratio_score(neg_ratio)


def _peak_density_score(danmaku_list: list, duration_sec) -> int:
    violent = [
        d
        for d in (danmaku_list or [])
        if is_violence_item(d) and d.get("progress") is not None
    ]
    try:
        dur = float(duration_sec or 0)
    except (TypeError, ValueError):
        dur = 0
    if not violent or dur <= 0:
        return 5
    n = 10
    bins = [0] * n
    for d in violent:
        try:
            sec = float(d.get("progress", 0)) / 1000.0
        except (TypeError, ValueError):
            continue
        idx = min(n - 1, int(sec / dur * n))
        bins[idx] += 1
    mx = max(bins)
    if mx == 0:
        return 0
    if mx <= 2:
        return 4
    if mx <= 5:
        return 7
    return 10


def _risk_rows_for_narrative(danmaku_list: list, comments_list: list, limit: int = 5):
    rows = []
    for d in danmaku_list or []:
        if not is_violence_item(d) or not d.get("content"):
            continue
        prob = float(d.get("violence_prob", 1.0 if d.get("violence") == 1 else 0.0) or 0.0)
        try:
            sec = round(float(d.get("progress", 0)) / 1000.0, 1)
        except (TypeError, ValueError):
            sec = 0.0
        rows.append({"text": d.get("content", "")[:200], "time": sec, "prob": round(prob, 3), "_p": prob})
    for c in comments_list or []:
        if not is_violence_item(c) or not c.get("content"):
            continue
        prob = float(c.get("violence_prob", 1.0 if c.get("violence") == 1 else 0.0) or 0.0)
        ct = c.get("ctime")
        try:
            tlabel = int(ct) if ct is not None else "—"
        except (TypeError, ValueError):
            tlabel = "—"
        rows.append({"text": c.get("content", "")[:200], "time": f"评论ctime={tlabel}", "prob": round(prob, 3), "_p": prob})
    rows.sort(key=lambda x: x["_p"], reverse=True)
    for r in rows:
        r.pop("_p", None)
    return rows[:limit]


def _hot_timepoints(danmaku_list: list, duration_sec, topn: int = 5):
    secs = []
    for d in danmaku_list or []:
        if not is_violence_item(d) or d.get("progress") is None:
            continue
        try:
            secs.append(int(round(float(d.get("progress", 0)) / 1000.0)))
        except (TypeError, ValueError):
            continue
    if not secs:
        return []
    from collections import Counter

    c = Counter(secs)
    return [str(s) for s, _ in c.most_common(topn)]


def build_narrative_context(report: dict, result: dict) -> dict:
    """从聚合报告与原始 result 构造 Jinja2 叙事模板变量。"""
    v = report.get("video") or {}
    d = report.get("danmaku") or {}
    c = report.get("comments") or {}
    vo = report.get("violence_overview") or {}
    danmaku_list = result.get("danmaku") or []
    comments_list = result.get("comments") or []

    video_title = v.get("title") or result.get("part") or "未命名视频"
    bvid = report.get("bvid") or ""
    generated_time = report.get("generated_at") or ""

    danmaku_total = int(vo.get("danmaku_total") or d.get("count") or 0)
    comment_total = int(vo.get("comments_total") or c.get("fetched_count") or 0)
    violation_total = int(vo.get("violence_items") or 0)
    items_total = int(vo.get("items_total") or (danmaku_total + comment_total) or 0)
    violation_ratio = (violation_total / items_total) if items_total else 0.0

    sent_dm = d.get("sentiment") or {}
    sent_c = c.get("sentiment") or {}
    pos_dm = float(sent_dm.get("positive") or 0) if sent_dm else None
    neg_dm = float(sent_dm.get("negative") or 0) if sent_dm else None
    pos_c = float(sent_c.get("positive") or 0) if sent_c else None
    neg_c = float(sent_c.get("negative") or 0) if sent_c else None

    if sent_dm and sent_c:
        pos = (pos_dm + pos_c) / 2.0
        neg = (neg_dm + neg_c) / 2.0
    elif sent_dm:
        pos, neg = pos_dm, neg_dm
    elif sent_c:
        pos, neg = pos_c, neg_c
    else:
        pos, neg = 0.5, 0.5
    s = max(pos + neg, 1e-9)
    if pos + neg > 1.001:
        pos, neg = pos / s, neg / s
    neutral_ratio = max(0.0, 1.0 - pos - neg)
    s2 = pos + neg + neutral_ratio
    positive_ratio = pos / s2
    negative_ratio = neg / s2
    neutral_ratio = neutral_ratio / s2

    if positive_ratio >= negative_ratio and positive_ratio >= neutral_ratio:
        dominant_sentiment = "正面"
    elif negative_ratio >= positive_ratio and negative_ratio >= neutral_ratio:
        dominant_sentiment = "负面"
    else:
        dominant_sentiment = "中性"

    top_kw_objs = (d.get("top_keywords") or [])[:5] + (c.get("top_keywords") or [])[:5]
    seen = set()
    top_keywords = []
    for o in top_kw_objs:
        w = (o.get("word") or "").strip()
        if w and w not in seen:
            seen.add(w)
            top_keywords.append(w)
        if len(top_keywords) >= 5:
            break

    risk_samples = _risk_rows_for_narrative(danmaku_list, comments_list, 5)
    hot_timepoints = _hot_timepoints(danmaku_list, result.get("duration"), 5)

    if violation_total == 0:
        risk_type_distribution = "当前样本中未检出模型标记的风险文本；若需细分类占比，请先在「语言暴力检测」中加载检测并确保模型输出子类字段。"
    else:
        risk_type_distribution = (
            "当前模型为二分类（风险/正常），未输出辱骂、人身攻击等子类标签；"
            f"风险互动共 {violation_total} 条，占全量 {violation_ratio * 100:.2f}%。"
        )

    risk_ratio_score = _viol_ratio_score(violation_ratio)
    neg_sentiment_score = _neg_ratio_score(negative_ratio)
    peak_density_score = _peak_density_score(danmaku_list, result.get("duration"))
    total_score = round((risk_ratio_score + neg_sentiment_score + peak_density_score) / 3.0, 1)

    if total_score >= 8:
        risk_level = "高风险"
    elif total_score >= 4:
        risk_level = "中风险"
    else:
        risk_level = "低风险"

    violation_ratio_hint = violation_ratio_hint_zh(violation_ratio)

    return {
        "video_title": video_title,
        "bvid": bvid,
        "generated_time": generated_time,
        "danmaku_total": danmaku_total,
        "comment_total": comment_total,
        "violation_total": violation_total,
        "violation_ratio": violation_ratio,
        "positive_ratio": positive_ratio,
        "neutral_ratio": neutral_ratio,
        "negative_ratio": negative_ratio,
        "top_keywords": top_keywords,
        "risk_samples": risk_samples,
        "hot_timepoints": hot_timepoints,
        "risk_type_distribution": risk_type_distribution,
        "dominant_sentiment": dominant_sentiment,
        "risk_ratio_score": risk_ratio_score,
        "neg_sentiment_score": neg_sentiment_score,
        "peak_density_score": peak_density_score,
        "total_score": total_score,
        "risk_level": risk_level,
        "violation_ratio_hint": violation_ratio_hint,
    }


_narrative_jinja_env = None


def _get_narrative_jinja_env() -> Environment:
    global _narrative_jinja_env
    if _narrative_jinja_env is None:
        _narrative_jinja_env = Environment(
            loader=FileSystemLoader(str(_TEMPLATE_DIR)),
            autoescape=False,
            trim_blocks=True,
            lstrip_blocks=True,
        )
    return _narrative_jinja_env


def render_narrative_markdown(context: dict) -> str:
    tpl = _get_narrative_jinja_env().get_template("narrative_bullet_comment.md.j2")
    return tpl.render(**context)


def violation_ratio_hint_zh(ratio: float) -> str:
    if ratio > 0.05:
        return "该视频存在较为明显的网络暴力风险，需引起重视。"
    if ratio < 0.01:
        return "该视频存在少量风险言论，暂不影响整体观感。"
    return "该视频的内容生态较为健康，风险言论极少。"
