"""Self-contained HTML renderer.

Everything is inlined: d3, d3-sankey, the pardus components, CSS, fonts
(base64 woff2) and every figure's data as one JSON payload. The output
renders with zero network access — no CDN links (pardus-skill.md §8).
"""

from __future__ import annotations

import base64
import json
import re
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

import pardus
from pardus.synthesis.model import Report
from pardus.synthesis.strings import UI

ASSETS = Path(__file__).parent / "assets"
TEMPLATES = Path(__file__).parent / "templates"

_FONT_FILES = [
    ("Inter", 400, "inter-latin-400-normal.woff2"),
    ("Inter", 500, "inter-latin-500-normal.woff2"),
    ("Inter", 600, "inter-latin-600-normal.woff2"),
    ("Inter", 700, "inter-latin-700-normal.woff2"),
    ("JetBrains Mono", 400, "jetbrains-mono-latin-400-normal.woff2"),
    ("JetBrains Mono", 500, "jetbrains-mono-latin-500-normal.woff2"),
]


def _font_css() -> str:
    rules = []
    for family, weight, fname in _FONT_FILES:
        path = ASSETS / "fonts" / fname
        if not path.exists():
            continue  # degrade to the system stack declared in pardus.css
        b64 = base64.b64encode(path.read_bytes()).decode()
        rules.append(
            f"@font-face{{font-family:'{family}';font-style:normal;"
            f"font-weight:{weight};font-display:swap;"
            f"src:url(data:font/woff2;base64,{b64}) format('woff2');}}")
    return "\n".join(rules)


_MD_BOLD = re.compile(r"\*\*(.+?)\*\*", re.S)
_MD_EM = re.compile(r"(?<!\*)\*([^*\n]+)\*(?!\*)")
_MD_CODE = re.compile(r"`([^`]+)`")


def _md_to_html(md: str) -> str:
    """Tiny markdown subset: bold / italic / code / lists / paragraphs."""
    import html as _h
    out_blocks = []
    for block in md.split("\n\n"):
        block = block.strip()
        if not block:
            continue
        esc = _h.escape(block, quote=False)
        esc = _MD_BOLD.sub(r"<strong>\1</strong>", esc)
        esc = _MD_EM.sub(r"<em>\1</em>", esc)
        esc = _MD_CODE.sub(r"<code>\1</code>", esc)
        lines = esc.split("\n")
        if all(re.match(r"^(\d+\.|-)\s", ln) for ln in lines):
            items = "".join(f"<li>{ln}</li>"
                            for ln in (re.sub(r"^(\d+\.|-)\s*", "", l2) for l2 in lines))
            tag = "ol" if lines[0][0].isdigit() else "ul"
            out_blocks.append(f"<{tag}>{items}</{tag}>")
        else:
            out_blocks.append("<p>" + "<br>".join(lines) + "</p>")
    return "\n".join(out_blocks)


def _json_sanitize(obj):
    """Round-trip through json with NaN/Inf scrubbed to null."""
    import math

    def default(o):
        try:
            import numpy as np
            if isinstance(o, (np.integer,)):
                return int(o)
            if isinstance(o, (np.floating,)):
                return float(o)
            if isinstance(o, np.ndarray):
                return o.tolist()
        except ImportError:
            pass
        return str(o)

    text = json.dumps(obj, ensure_ascii=False, default=default)
    # scrub NaN/Infinity tokens that json.dumps happily emits
    text = re.sub(r"\bNaN\b", "null", text)
    text = re.sub(r"-?\bInfinity\b", "null", text)
    json.loads(text)  # validate
    return text


def build_html(report: Report) -> str:
    ui = UI[report.lang]
    env = Environment(loader=FileSystemLoader(TEMPLATES),
                      autoescape=select_autoescape(["html"]))
    tpl = env.get_template("report.html.j2")

    figures_payload = []
    for fig in report.all_figures():
        figures_payload.append({
            "id": fig.id, "component": fig.component, "title": fig.title,
            "takeaway": fig.takeaway, "source": fig.source,
            "money_chart": fig.money_chart,
            "data": fig.data, "options": fig.options,
        })
    payload = {"figures": figures_payload, "lang": report.lang,
               "exhibitLabel": ui["exhibit_a"]}

    chapters_view = []
    for ch in report.chapters:
        chapters_view.append(type("ChapterView", (), {
            "num": ch.num, "title": ch.title,
            "body_html": Markup(_md_to_html(ch.body_md)) if ch.body_md else "",
            "figures": ch.figures,
            "html_extra": Markup(ch.html_extra) if ch.html_extra else "",
        })())
    report_view = type("ReportView", (), {
        "lang": report.lang, "title": report.title, "subtitle": report.subtitle,
        "chapters": chapters_view, "kpis": report.kpis,
        "appendix_rows": [type("Row", (), r)() for r in report.appendix_rows],
        "assumptions": report.assumptions,
    })()

    html = tpl.render(
        report=report_view,
        ui=ui,
        version=pardus.__version__,
        font_css=Markup(_font_css()),
        pardus_css=Markup((ASSETS / "pardus.css").read_text()),
        d3_js=Markup((ASSETS / "d3.v7.min.js").read_text()),
        sankey_js=Markup((ASSETS / "d3-sankey.min.js").read_text()),
        components_js=Markup((ASSETS / "pardus_components.js").read_text()),
        payload_json=Markup(_json_sanitize(payload)),
        data_sources_html=Markup(_md_to_html(report.data_sources_md)),
    )
    return html


def self_containment_violations(html: str) -> list[str]:
    """The pardus-skill contract: no external fetches at render time."""
    bad = []
    for pat in (r"<script[^>]+src=", r"<link[^>]+href=", r"url\(\s*['\"]?https?:"):
        for m in re.finditer(pat, html):
            bad.append(m.group(0))
    return bad
