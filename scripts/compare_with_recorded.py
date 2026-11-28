"""Compare freshly executed model summaries with the recorded runs in ``results/``.

Usage: python scripts/compare_with_recorded.py RUNS_DIR [--tolerance 0.01] [--json OUT] [--markdown OUT]

For every ``RUNS_DIR/<name>/summary.json`` that has a recorded counterpart ``results/<name>/summary.json`` the
scalar results are compared. The recorded runs were made on Windows 11 with Elmer 9.0; a fresh run on another
operating system, Elmer build and mesh must reproduce them within the tolerance (default 1 %). Exit code 1 on a
difference above the tolerance, a failed model check or a run that did not execute. This is a regression check
between two executions of the same model, not a validation against measurement.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# mesh-dependent or run-dependent quantities that are reported but not compared
SKIP = {"harmonic_unit_solves"}
# the homogenised 100 kHz loss factor is resolved with ~2.5 elements per skin depth (indicator-level accuracy)
LOOSE = {"F_R_homogenised_block": 0.05, "F_R_homogenised_primary": 0.05, "F_R_homogenised_secondary": 0.05,
         "P_ac_homogenised_W_per_m": 0.05}


def compare(run: dict, recorded: dict, tolerance: float) -> list[dict]:
    rows = []
    for key, rec in recorded["results"].items():
        if key in SKIP or key not in run["results"]:
            continue
        new, old = run["results"][key]["value"], rec["value"]
        rel = abs(new - old) / abs(old) if old else abs(new)
        tol = LOOSE.get(key, tolerance)
        rows.append({"quantity": key, "unit": rec.get("unit"), "recorded": old, "executed": new, "rel_difference": rel,
                     "tolerance": tol, "passed": rel <= tol})
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("runs")
    ap.add_argument("--tolerance", type=float, default=0.01)
    ap.add_argument("--json", help="write the comparison as JSON")
    ap.add_argument("--markdown", help="append a summary table to this file (e.g. $GITHUB_STEP_SUMMARY)")
    args = ap.parse_args(argv)
    report, ok, found = {}, True, 0
    for summary_path in sorted(Path(args.runs).glob("*/summary.json")):
        name = summary_path.parent.name
        recorded_path = ROOT / "results" / name / "summary.json"
        if not recorded_path.is_file():
            continue
        found += 1
        run = json.loads(summary_path.read_text(encoding="utf-8"))
        recorded = json.loads(recorded_path.read_text(encoding="utf-8"))
        if "results" not in run or "results" not in recorded:  # benchmark summaries carry comparisons, not results
            found -= 1
            continue
        rows = compare(run, recorded, args.tolerance)
        failed_checks = [c["name"] for c in run.get("checks", []) if not c["passed"]]
        executed = run.get("status") == "executed"
        report[name] = {"status": run.get("status"), "failed_checks": failed_checks, "timing": run.get("timing"),
                        "tools": {k: v.get("version") for k, v in run.get("tools", {}).items() if isinstance(v, dict)},
                        "recorded_tools": {k: v.get("version") for k, v in recorded.get("tools", {}).items() if isinstance(v, dict)},
                        "comparison": rows}
        print(f"[{name}] status={run.get('status')} total {run.get('timing', {}).get('total_s')} s, failed checks: {failed_checks or 'none'}")
        for r in rows:
            print(f"  {r['quantity']:<40} recorded={r['recorded']:<14.8g} executed={r['executed']:<14.8g} "
                  f"diff={r['rel_difference']:.2e} (tol {r['tolerance']:.0e}) {'ok' if r['passed'] else 'FAILED'}")
        ok = ok and executed and not failed_checks and all(r["passed"] for r in rows)
    if not found:
        print(f"no summary.json under {args.runs} has a recorded counterpart in results/", file=sys.stderr)
        return 1
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=2), encoding="utf-8")
    if args.markdown:
        lines = ["## Models executed and compared with the recorded runs", "",
                 "| Model run | Status | Wall time [s] | Failed checks | Largest difference from the recorded run | Elmer |",
                 "| --- | --- | --- | --- | --- | --- |"]
        for name, r in report.items():
            worst = max(r["comparison"], key=lambda c: c["rel_difference"] / c["tolerance"])
            lines.append(f"| {name} | {r['status']} | {(r['timing'] or {}).get('total_s')} | {', '.join(r['failed_checks']) or 'none'} | "
                         f"{worst['rel_difference']:.1e} in {worst['quantity']} (limit {worst['tolerance']:.0e}) | "
                         f"{r['tools'].get('elmersolver')} (recorded: {r['recorded_tools'].get('elmersolver')}) |")
        with open(args.markdown, "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    print("timing " + json.dumps({name: (r["timing"] or {}).get("total_s") for name, r in report.items()}))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
