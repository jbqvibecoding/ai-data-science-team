"""Domain detection — column-name signal table from domain_recipes.md §1.

Two strong signals trigger a domain. Ties -> run all triggered domains.
Nothing triggered -> D_GEN fallback.
"""

from __future__ import annotations

import re

from pardus.profiling import Profile

# Verbatim from pardus/references/domain_recipes.md §1
DOMAIN_SIGNALS: dict[str, tuple[str, ...]] = {
    "D_RE": ("price", "sqm", "sqft", "units", "rooms", "address", "zip",
             "listing_date", "price_per_sqm", "hoa", "bedrooms", "bathrooms"),
    "D_HC_DX": ("diagnosis", "malignant", "benign", "biopsy", "icd",
                "patient_id", "age"),
    "D_HC_LAB": ("hemoglobin", "creatinine", "alt", "ast", "glucose", "wbc",
                 "rbc", "bilirubin", "egfr", "hba1c", "albumin", "protein"),
    "D_FI": ("open", "high", "low", "close", "volume", "ticker", "return",
             "ret_", "vol", "sigma", "beta"),
    "D_BO": ("gross", "budget", "runtime", "genre", "release_date", "rating",
             "studio", "opening_weekend"),
    "D_EC": ("order_id", "customer_id", "sku", "basket", "cart", "gmv", "ltv",
             "churn", "cohort_month", "tenure", "subscription"),
    "D_SP": ("team", "player", "goals", "points", "season", "win", "loss",
             "elo", "ppg", "era", "ops"),
}

# Signals so short they need an exact-token match, not substring
# (avoids "alt" hitting "penalty", "vol" hitting "volume" of a film dataset, etc.)
_EXACT_ONLY = {"alt", "ast", "wbc", "rbc", "vol", "y", "era", "ops", "ppg",
               "age", "win", "loss", "open", "high", "low", "close", "beta",
               "sigma", "team", "player", "goals", "points", "season", "zip",
               "units", "rooms", "hoa", "sqm", "sqft"}


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def _tokens(s: str) -> set[str]:
    return set(re.split(r"[^a-z0-9]+", s.lower())) - {""}


def detect_domains(profile: Profile) -> list[str]:
    """Return triggered domain codes, or ["D_GEN"] when none trigger."""
    cols = list(profile.columns.keys())
    norm_cols = [_norm(c) for c in cols]
    token_sets = [_tokens(c) for c in cols]

    hits: dict[str, set[str]] = {}
    for domain, signals in DOMAIN_SIGNALS.items():
        matched: set[str] = set()
        for sig in signals:
            nsig = _norm(sig)
            for i, nc in enumerate(norm_cols):
                if sig in _EXACT_ONLY:
                    if nsig in token_sets[i] or nc == nsig:
                        matched.add(sig)
                        break
                elif nsig in nc:
                    matched.add(sig)
                    break
        if len(matched) >= 2:
            hits[domain] = matched

    # D_HC_DX requires a binary clinical target to be meaningful
    if "D_HC_DX" in hits and profile.binary_target is None:
        del hits["D_HC_DX"]

    return sorted(hits.keys()) or ["D_GEN"]
