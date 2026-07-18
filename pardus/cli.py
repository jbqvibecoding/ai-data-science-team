"""Pardus CLI — `pardus run <file>`. No prompt required; none accepted."""

from __future__ import annotations

import argparse
import logging
import sys


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="pardus",
        description=("No-prompt multi-agent data-science engine. Feed it a "
                     "CSV/XLSX/Parquet (or a research PDF); receive a "
                     "14-chapter, d3-visualized HTML + PDF report."))
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="analyze a data file and ship the report")
    run.add_argument("file", help="path to the data artifact")
    run.add_argument("--out", default="pardus_output", help="output directory")
    run.add_argument("--max-workers", type=int, default=None,
                     help="physical worker processes (default: cpu count)")
    run.add_argument("--lang", choices=["auto", "en", "zh"], default="auto",
                     help="report language (default: match the source)")
    run.add_argument("--model", default=None,
                     help="optional LangChain model id for the LLM polish layer")
    run.add_argument("--no-pdf", action="store_true", help="skip PDF generation")
    run.add_argument("--seed", type=int, default=42)
    run.add_argument("--debug", action="store_true",
                     help="keep the intermediate profile/tasks/results workdir")
    run.add_argument("--timeout-per-task", type=int, default=90)
    run.add_argument("--chromium-path", default=None)
    run.add_argument("-q", "--quiet", action="store_true")

    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.WARNING if args.quiet else logging.INFO,
        format="%(message)s")

    from pardus.config import PardusConfig
    from pardus.engine import run_pipeline
    from pardus.ingest import UnsupportedInputError

    cfg = PardusConfig(
        out_dir=args.out, max_workers=args.max_workers, lang=args.lang,
        model=args.model, seed=args.seed, make_pdf=not args.no_pdf,
        debug=args.debug, timeout_per_task=args.timeout_per_task,
        chromium_path=args.chromium_path)
    try:
        state = run_pipeline(args.file, cfg)
    except (FileNotFoundError, UnsupportedInputError) as e:
        print(f"pardus: cannot read input: {e}", file=sys.stderr)
        return 2
    except Exception as e:
        if "print-to-pdf" in str(e) or "Chromium" in str(e):
            print(f"pardus: {e}", file=sys.stderr)
            return 3
        raise

    outs = state.get("outputs", {})
    n_ok = sum(r.status == "ok" for r in state.get("results", []))
    n_charts = (sum(len(c.figures) for c in state["report"].chapters)
                if state.get("report") else 0)
    print(f"\nReport shipped. {n_ok} analyses, {n_charts} figures.")
    for k, v in outs.items():
        print(f"  {k}: {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
