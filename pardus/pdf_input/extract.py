"""Research-PDF extraction: sections, exhibits, numeric claims."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class PdfExtract:
    path: str
    n_pages: int = 0
    sections: list = field(default_factory=list)   # [{page, heading}]
    exhibits: list = field(default_factory=list)   # [{page, label, caption}]
    claims: list = field(default_factory=list)     # [{page, sentence, numbers}]
    lang: str = "en"
    full_text: str = ""


_HEADING = re.compile(r"^([A-Z][A-Za-z ,&\-]{8,80}|[一-鿿][一-鿿：、0-9 ]{3,40})$")
_EXHIBIT = re.compile(r"(Exhibit|Figure|Table|图表|图|表)\s*([0-9]{1,3})[:.]?\s*(.{0,120})")
_NUMBER = re.compile(r"[-+]?\d[\d,]*\.?\d*\s*(?:%|bp|bps|万亿|亿|万|trillion|billion|million|k)?")
_CJK = re.compile(r"[一-鿿]")


def extract_pdf(path: str | Path) -> PdfExtract:
    from pypdf import PdfReader
    reader = PdfReader(str(path))
    ex = PdfExtract(path=str(path), n_pages=len(reader.pages))
    texts = []
    for pno, page in enumerate(reader.pages, 1):
        text = page.extract_text() or ""
        texts.append(text)
        for line in text.splitlines():
            s = line.strip()
            if 8 <= len(s) <= 90 and _HEADING.match(s):
                ex.sections.append({"page": pno, "heading": s})
            m = _EXHIBIT.search(s)
            if m:
                ex.exhibits.append({"page": pno,
                                    "label": f"{m.group(1)} {m.group(2)}",
                                    "caption": m.group(3).strip()})
        # numeric claims: sentences with >= 2 quantities
        for sent in re.split(r"(?<=[.!?。！？])\s+", text):
            sent = " ".join(sent.split())
            if len(sent) < 30 or len(sent) > 400:
                continue
            nums = [n.strip() for n in _NUMBER.findall(sent) if any(c.isdigit() for c in n)]
            if len(nums) >= 2:
                ex.claims.append({"page": pno, "sentence": sent, "numbers": nums[:8]})
    ex.full_text = "\n".join(texts)
    letters = [c for c in ex.full_text if c.isalpha()]
    if letters:
        ex.lang = "zh" if sum(1 for c in letters if _CJK.match(c)) / len(letters) > 0.15 else "en"
    # dedupe exhibits by label
    seen, uniq = set(), []
    for e in ex.exhibits:
        if e["label"] not in seen:
            seen.add(e["label"])
            uniq.append(e)
    ex.exhibits = uniq
    ex.claims = ex.claims[:120]
    return ex
