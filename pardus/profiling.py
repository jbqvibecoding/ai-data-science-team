"""Profile: the one-time, serial EDA pass every worker reads.

Produces a plain-dict-serializable :class:`Profile` with column schema,
role detection (time / id / target / monetary / entity), and global
correlations. This is the only serial analysis step in the pipeline.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict

import numpy as np
import pandas as pd

TARGET_NAME_HINTS = (
    "target", "label", "outcome", "churn", "diagnosis", "default", "fraud",
    "survived", "malignant", "class", "y",
)
MONETARY_HINTS = (
    "price", "charge", "cost", "revenue", "amount", "gmv", "sales", "income",
    "budget", "gross", "value", "fee", "payment",
)
DATE_NAME_HINTS = ("date", "time", "year", "month", "day", "timestamp", "period")


@dataclass
class ColumnProfile:
    name: str
    dtype: str
    role: str            # numeric | categorical | datetime | id | text | constant
    null_pct: float
    n_unique: int
    min: float | str | None = None
    max: float | str | None = None
    mean: float | None = None
    std: float | None = None
    skew: float | None = None
    samples: list = field(default_factory=list)
    coerced_numeric: bool = False


@dataclass
class Profile:
    source_path: str
    slug: str
    lang: str
    n_rows: int
    n_cols: int
    columns: dict[str, ColumnProfile] = field(default_factory=dict)
    numeric_cols: list[str] = field(default_factory=list)
    categorical_cols: list[str] = field(default_factory=list)   # low-cardinality
    datetime_cols: list[str] = field(default_factory=list)
    id_cols: list[str] = field(default_factory=list)
    text_cols: list[str] = field(default_factory=list)
    monetary_cols: list[str] = field(default_factory=list)
    binary_target: str | None = None
    binary_target_positive: str | None = None   # label treated as the positive class
    numeric_target: str | None = None
    entity_col: str | None = None               # best display name/ID column for rankings
    domains: list[str] = field(default_factory=list)  # filled by domains.detect_domains
    top_correlations: list[dict] = field(default_factory=list)  # [{a,b,pearson,spearman}]
    coercion_notes: list[str] = field(default_factory=list)
    summary_text: str = ""                       # get_dataframe_summary output (LLM layer)

    def to_dict(self) -> dict:
        d = asdict(self)
        return d

    def col(self, name: str) -> ColumnProfile:
        return self.columns[name]


def coerce_numeric_objects(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Coerce object columns that are >=90% numeric-parseable (e.g. Telco
    ``TotalCharges`` with blank strings). Returns (df, notes)."""
    notes: list[str] = []
    df = df.copy()
    for c in df.select_dtypes(include=["object", "string"]).columns:
        s = df[c].astype(str).str.strip().replace({"": None, "nan": None, "None": None})
        parsed = pd.to_numeric(s, errors="coerce")
        non_null = s.notna().sum()
        if non_null and parsed.notna().sum() / non_null >= 0.90 and parsed.nunique() > 2:
            df[c] = parsed
            notes.append(
                f"Column '{c}' arrived as text; {parsed.isna().sum() - (len(s) - non_null)}"
                f" unparseable values coerced to null and the column treated as numeric."
            )
    return df, notes


def _is_binary(s: pd.Series) -> bool:
    vals = s.dropna().unique()
    return len(vals) == 2


def _positive_label(s: pd.Series):
    """Pick the positive class of a binary column: yes/true/1/malignant-style."""
    vals = list(pd.Series(s.dropna().unique()).astype(str))
    pos_hints = ("yes", "true", "1", "malignant", "m", "positive", "churn", "default", "fraud")
    for v in vals:
        if v.strip().lower() in pos_hints:
            return v
    # numeric: larger value is positive; else minority class
    try:
        nums = sorted(float(v) for v in vals)
        return next(v for v in vals if float(v) == nums[-1])
    except ValueError:
        counts = s.value_counts()
        return str(counts.index[-1])


def build_profile(df: pd.DataFrame, source_path: str, slug: str, lang: str) -> tuple[pd.DataFrame, Profile]:
    """Build the shared profile. Returns (possibly-coerced df, Profile)."""
    df, notes = coerce_numeric_objects(df)

    # Try parsing datetime-looking object columns
    for c in df.select_dtypes(include=["object", "string"]).columns:
        lname = c.lower()
        if any(h in lname for h in DATE_NAME_HINTS):
            parsed = pd.to_datetime(df[c], errors="coerce", format="mixed")
            if parsed.notna().mean() >= 0.90:
                df[c] = parsed
                notes.append(f"Column '{c}' parsed as datetime.")

    prof = Profile(
        source_path=str(source_path), slug=slug, lang=lang,
        n_rows=int(df.shape[0]), n_cols=int(df.shape[1]),
        coercion_notes=notes,
    )

    n = len(df)
    for c in df.columns:
        s = df[c]
        null_pct = float(s.isna().mean())
        nun = int(s.nunique(dropna=True))
        dtype = str(s.dtype)
        role = "categorical"
        cp = ColumnProfile(name=c, dtype=dtype, role=role, null_pct=null_pct, n_unique=nun)

        if nun <= 1:
            cp.role = "constant"
        elif pd.api.types.is_datetime64_any_dtype(s):
            cp.role = "datetime"
            cp.min, cp.max = str(s.min()), str(s.max())
        elif pd.api.types.is_numeric_dtype(s):
            # numeric-coded binary flags stay categorical (e.g. SeniorCitizen 0/1)
            if nun == 2:
                cp.role = "categorical"
            else:
                cp.role = "numeric"
                desc = s.describe()
                cp.min, cp.max = float(desc["min"]), float(desc["max"])
                cp.mean, cp.std = float(desc["mean"]), float(desc.get("std") or 0.0)
                cp.skew = float(s.skew()) if n > 2 else 0.0
        else:
            if nun == n and n > 20:
                cp.role = "id"
            elif nun > max(50, 0.5 * n):
                cp.role = "text"
            else:
                cp.role = "categorical"
        cp.samples = [str(v) for v in s.dropna().unique()[:5]]
        cp.coerced_numeric = any(f"'{c}'" in note for note in notes)
        prof.columns[c] = cp

    prof.numeric_cols = [c for c, cp in prof.columns.items() if cp.role == "numeric"]
    prof.categorical_cols = [c for c, cp in prof.columns.items() if cp.role == "categorical"]
    prof.datetime_cols = [c for c, cp in prof.columns.items() if cp.role == "datetime"]
    prof.id_cols = [c for c, cp in prof.columns.items() if cp.role == "id"]
    prof.text_cols = [c for c, cp in prof.columns.items() if cp.role == "text"]
    prof.monetary_cols = [
        c for c in prof.numeric_cols
        if any(h in c.lower() for h in MONETARY_HINTS)
    ]

    # --- target candidates ---
    def name_score(c: str) -> int:
        lname = re.sub(r"[^a-z0-9]", "", c.lower())
        # single-letter hints ("y") need exact equality, not substring
        return max((len(h) for h in TARGET_NAME_HINTS
                    if (h == lname if len(h) <= 2 else h in lname)), default=0)

    binary_cands = [
        c for c in df.columns
        if prof.columns[c].role == "categorical" and _is_binary(df[c])
    ]
    binary_cands.sort(key=name_score, reverse=True)
    if binary_cands and name_score(binary_cands[0]) > 0:
        prof.binary_target = binary_cands[0]
        prof.binary_target_positive = str(_positive_label(df[prof.binary_target]))

    numeric_cands = sorted(prof.numeric_cols, key=name_score, reverse=True)
    if numeric_cands and name_score(numeric_cands[0]) > 0:
        prof.numeric_target = numeric_cands[0]

    # entity column: an id col, else the highest-cardinality categorical
    if prof.id_cols:
        prof.entity_col = prof.id_cols[0]
    elif prof.categorical_cols:
        prof.entity_col = max(prof.categorical_cols, key=lambda c: prof.columns[c].n_unique)

    # --- global correlations (top |pearson|) ---
    num = df[prof.numeric_cols]
    if len(prof.numeric_cols) >= 2:
        pear = num.corr(numeric_only=True)
        spear = num.corr(method="spearman", numeric_only=True)
        pairs = []
        cols = list(pear.columns)
        for i in range(len(cols)):
            for j in range(i + 1, len(cols)):
                p = pear.iloc[i, j]
                if pd.isna(p):
                    continue
                pairs.append({
                    "a": cols[i], "b": cols[j],
                    "pearson": round(float(p), 4),
                    "spearman": round(float(spear.iloc[i, j]), 4),
                })
        pairs.sort(key=lambda d: abs(d["pearson"]), reverse=True)
        prof.top_correlations = pairs[:40]

    # summary text via the upstream library (best-effort; LLM layer consumes it)
    try:
        from ai_data_science_team.tools.dataframe import get_dataframe_summary
        prof.summary_text = get_dataframe_summary(df, n_sample=10)[0]
    except Exception:
        prof.summary_text = ""

    return df, prof
