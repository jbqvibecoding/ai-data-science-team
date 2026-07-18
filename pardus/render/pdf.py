"""HTML → PDF via headless Chromium (no playwright dependency)."""

from __future__ import annotations

import glob
import shutil
import subprocess
from pathlib import Path


class PdfError(RuntimeError):
    pass


def find_chromium(override: str | None = None) -> str | None:
    if override:
        return override
    for pattern in ("/opt/pw-browsers/chromium*/chrome-linux/chrome",
                    "/opt/pw-browsers/chromium*/chrome-linux/headless_shell"):
        hits = sorted(glob.glob(pattern))
        if hits:
            return hits[-1]
    for name in ("chromium", "chromium-browser", "google-chrome", "chrome"):
        path = shutil.which(name)
        if path:
            return path
    return None


def html_to_pdf(html_path: Path, pdf_path: Path,
                chromium: str | None = None, timeout: int = 180) -> None:
    binary = find_chromium(chromium)
    if not binary:
        raise PdfError(
            "No Chromium/Chrome found. Install one, set --chromium-path, or "
            "re-run with --no-pdf to accept HTML-only output.")
    cmd = [
        binary, "--headless", "--no-sandbox", "--disable-gpu",
        "--force-device-scale-factor=1", "--hide-scrollbars",
        "--no-pdf-header-footer", "--virtual-time-budget=20000",
        f"--print-to-pdf={pdf_path}", Path(html_path).resolve().as_uri(),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0 or not pdf_path.exists() or pdf_path.stat().st_size < 1000:
        raise PdfError(f"chromium print-to-pdf failed (rc={proc.returncode}): "
                       f"{(proc.stderr or '')[-400:]}")
