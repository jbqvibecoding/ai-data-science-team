"""PDF-input branch: structured-extraction report through the same renderer.

Offline mode ships chapters 1–2 plus the extraction inventory (section
tree, exhibit list, numeric-claims table) with a banner noting that
claim re-derivation workers require LLM mode.
"""

from __future__ import annotations

import time
from datetime import date
from pathlib import Path

from pardus.synthesis.model import Figure, Chapter, Report
from pardus.synthesis.strings import UI, CHAPTER_TITLES


def run_pdf_pipeline(state: dict) -> dict:
    from pardus.pdf_input.extract import extract_pdf
    from pardus import ingest
    from pardus.render.html import build_html, self_containment_violations
    from pardus.render.pdf import html_to_pdf, PdfError

    cfg = state["cfg"]
    path = state["input_path"]
    t0 = time.time()
    ex = extract_pdf(path)
    lang = ex.lang if cfg.lang == "auto" else cfg.lang
    ui = UI[lang]
    slug = ingest.slugify(path)
    src = Path(path).name

    if lang == "zh":
        summary = (f"研究报告 `{src}`：{ex.n_pages} 页，识别出 {len(ex.sections)} 个章节标题、"
                   f"{len(ex.exhibits)} 个图表（Exhibit）与 {len(ex.claims)} 条含量化数字的论断。\n\n"
                   f"**离线模式说明。** 论断复核与再推导需要 LLM 模式"
                   f"（`--model` 参数）；本报告为结构化抽取清单，供人工审阅或后续 worker 分发。")
        method = (f"抽取管线：pypdf 逐页取文 → 标题/Exhibit 正则分割 → "
                  f"数字论断识别（每句 ≥2 个数量）。语言检测：{lang}。")
    else:
        summary = (f"Research report `{src}`: {ex.n_pages} pages, {len(ex.sections)} "
                   f"section headings, {len(ex.exhibits)} exhibits and "
                   f"{len(ex.claims)} quantitative claims detected.\n\n"
                   f"**Offline-mode note.** Claim verification / re-derivation workers "
                   f"require LLM mode (`--model`); this report is the structured "
                   f"extraction inventory for human review or later dispatch.")
        method = (f"Extraction pipeline: pypdf page text → heading/exhibit regex "
                  f"segmentation → quantitative-claim detection (≥2 quantities per "
                  f"sentence). Detected language: {lang}.")

    titles = CHAPTER_TITLES[lang]
    figs = []

    def table_fig(fid, title, rows):
        return Figure(id=fid, component="pardusRankedTable", title=title,
                      takeaway="", source=f"{src} · Pardus pdf_input",
                      data={"rows": rows}, options={"autoColumns": True})

    ch1 = Chapter(1, titles[1], body_md=summary)
    ch2 = Chapter(2, titles[2], body_md=method)
    ch3 = Chapter(3, "Sections" if lang == "en" else "章节结构")
    if ex.sections:
        ch3.figures.append(table_fig("pdf-sections", ch3.title, ex.sections[:60]))
    ch4 = Chapter(4, "Exhibits" if lang == "en" else "图表清单")
    if ex.exhibits:
        ch4.figures.append(table_fig("pdf-exhibits", ch4.title, ex.exhibits[:60]))
    ch5 = Chapter(5, "Quantitative claims" if lang == "en" else "量化论断")
    if ex.claims:
        rows = [{"page": c["page"], "claim": c["sentence"][:220],
                 "numbers": ", ".join(c["numbers"])} for c in ex.claims[:80]]
        ch5.figures.append(table_fig("pdf-claims", ch5.title, rows))

    report = Report(
        lang=lang,
        title=(f"{Path(path).stem} — PDF Extraction Inventory" if lang == "en"
               else f"{Path(path).stem} — PDF 结构化抽取"),
        subtitle=f"{date.today().isoformat()} · {ui['report_by']}",
        slug=slug,
        chapters=[ch1, ch2, ch3, ch4, ch5],
        kpis=[{"label": "Pages" if lang == "en" else "页数", "value": str(ex.n_pages)},
              {"label": "Exhibits" if lang == "en" else "图表", "value": str(len(ex.exhibits))},
              {"label": "Claims" if lang == "en" else "论断", "value": str(len(ex.claims))}],
        data_sources_md=f"`{src}` — {ex.n_pages} pages; engine pardus.",
        appendix_rows=[], assumptions=[])

    out_dir = Path(cfg.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    html = build_html(report)
    violations = self_containment_violations(html)
    if violations:
        raise RuntimeError(f"self-containment violated: {violations[:3]}")
    html_path = out_dir / f"pardus_report_{slug}.html"
    html_path.write_text(html, encoding="utf-8")
    outputs = {"html": str(html_path)}
    if cfg.make_pdf:
        pdf_path = out_dir / f"pardus_report_{slug}.pdf"
        html_to_pdf(html_path, pdf_path, cfg.chromium_path)
        outputs["pdf"] = str(pdf_path)

    state["outputs"] = outputs
    state["report"] = report
    state["results"] = []
    state["timings"]["pdf_branch"] = round(time.time() - t0, 2)
    return state
