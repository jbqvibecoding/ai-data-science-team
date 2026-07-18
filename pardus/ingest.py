"""Ingest: load a data artifact, derive its slug, detect report language.

Supported tabular inputs: .csv, .tsv, .xlsx, .xls, .parquet, .json.
Research-style PDFs are routed to :mod:`pardus.pdf_input` by the engine.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date
from pathlib import Path

import pandas as pd

TABULAR_EXTS = {".csv", ".tsv", ".xlsx", ".xls", ".parquet", ".json"}
PDF_EXTS = {".pdf"}

_CJK_RE = re.compile(r"[一-鿿㐀-䶿]")


class UnsupportedInputError(ValueError):
    pass


def input_kind(path: str | Path) -> str:
    ext = Path(path).suffix.lower()
    if ext in TABULAR_EXTS:
        return "tabular"
    if ext in PDF_EXTS:
        return "pdf"
    raise UnsupportedInputError(f"Unsupported input type: {ext!r} ({path})")


def load_tabular(path: str | Path) -> pd.DataFrame:
    """Load any supported tabular file into a DataFrame."""
    p = Path(path)
    ext = p.suffix.lower()
    if ext == ".csv":
        df = pd.read_csv(p)
    elif ext == ".tsv":
        df = pd.read_csv(p, sep="\t")
    elif ext in (".xlsx", ".xls"):
        df = pd.read_excel(p)
    elif ext == ".parquet":
        df = pd.read_parquet(p)
    elif ext == ".json":
        df = pd.read_json(p)
    else:  # pragma: no cover - guarded by input_kind
        raise UnsupportedInputError(f"Unsupported tabular type: {ext!r}")
    if df.shape[0] == 0 or df.shape[1] == 0:
        raise UnsupportedInputError(f"{p.name}: file loaded but contains no data")
    return df


def slugify(path: str | Path) -> str:
    """`pardus_report_<slug>_<YYYYMMDD>` slug from the input filename."""
    stem = Path(path).stem
    stem = unicodedata.normalize("NFKD", stem)
    slug = re.sub(r"[^A-Za-z0-9一-鿿]+", "_", stem).strip("_").lower()
    return f"{slug or 'dataset'}_{date.today().strftime('%Y%m%d')}"


def detect_language(df: pd.DataFrame, sample_rows: int = 200) -> str:
    """Report language matches source language: CJK-share > 0.15 -> zh, else en."""
    text = " ".join(str(c) for c in df.columns)
    obj_cols = df.select_dtypes(include=["object", "string"]).columns[:10]
    if len(obj_cols):
        sample = df[obj_cols].head(sample_rows).astype(str)
        text += " " + " ".join(sample.to_numpy().ravel().tolist()[:2000])
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return "en"
    cjk = sum(1 for ch in letters if _CJK_RE.match(ch))
    return "zh" if cjk / len(letters) > 0.15 else "en"
