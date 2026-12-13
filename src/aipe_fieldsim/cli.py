"""Command line interface: ``aipe-fieldsim``."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .elmer import jsonable


def _parse_params(items):
    params = {}
    for item in items or []:
        if "=" not in item:
            raise SystemExit(f"--param expects key=value, got {item!r}")
        key, value = item.split("=", 1)
        try:
            params[key] = json.loads(value)
        except json.JSONDecodeError:
            params[key] = value
    return params


def _load_params(args) -> dict:
    """Parameters from ``--params-file`` (a JSON object), then ``--param key=value`` overrides."""
    params = {}
    if getattr(args, "params_file", None):
        loaded = json.loads(Path(args.params_file).read_text(encoding="utf-8"))
        if not isinstance(loaded, dict):
            raise ValueError(f"{args.params_file} must contain a JSON object of parameter names and values")
        params.update(loaded)
    params.update(_parse_params(args.param))
    return params


_UNIT_SUFFIXES = [("_W_per_m2_K", "W/m^2/K"), ("_W_per_m_K", "W/m/K"), ("_J_per_kg_K", "J/kg/K"), ("_kg_per_m3", "kg/m^3"),
                  ("_S_per_m", "S/m"), ("_Hz", "Hz"), ("_K", "K"), ("_A", "A"), ("_W", "W"), ("_m", "m")]


def _unit_of(name: str) -> str:
    for suffix, unit in _UNIT_SUFFIXES:
        if name.endswith(suffix):
            return unit
    return "1"


def describe() -> dict:
    """Machine-readable description of the models: parameters with defaults and units, result keys, files written."""
    from .models.base import MODEL_SUMMARY_SCHEMA
    from .models.heatsink import HEATSINK_DEFAULTS, HeatSinkModel
    from .models.transformer_window import TransformerWindowModel

    def params_of(defaults):
        return {k: {"default": v, "unit": _unit_of(k)} for k, v in defaults.items()}

    tw_defaults = TransformerWindowModel.default_params(TransformerWindowModel.__new__(TransformerWindowModel))
    derived = "null = derived from the geometry: "
    common = {
        "input": "JSON object of parameter overrides via --params-file FILE and/or repeated --param key=value (JSON values, SI units)",
        "stdout": "one JSON object: model, status, parameters, results {key: {value, unit, note}}, checks [{name, value, tolerance, "
                  "passed, description}], all_checks_passed, timing, summary_path; nothing else is printed on stdout",
        "exit_codes": {"0": "executed and every check passed", "1": "executed but a check failed, or the model did not execute",
                       "2": "invalid parameters or input file", "3": "Gmsh, ElmerGrid or ElmerSolver missing or failed"},
        "summary_schema": MODEL_SUMMARY_SCHEMA,
        "files": "OUT/summary.json (complete record), OUT/<case>/case.json, case.sif, elmersolver.log, results.json, *.vtu, *.png",
    }
    return {
        "package": "aipe-fieldsim", "version": __version__,
        "models": {
            "transformer": {"command": "aipe-fieldsim transformer --out OUT [--interleave] [--no-harmonic] [--levels N]",
                            "python": "aipe_fieldsim.models.TransformerWindowModel(out, params).run(harmonic=True, levels=(0, 1, 2))",
                            "title": TransformerWindowModel.title, "parameters": params_of(tw_defaults),
                            "parameter_notes": {
                                "h0_window_m": derived + "min(primary_width_m, secondary_width_m)/5; halved on every further mesh level",
                                "h0_core_m": derived + "2 * h0_window_m",
                                "I1_A": "peak primary current", "interleaved": "true = P/2 - S - P/2 instead of P - S"},
                            "results": TransformerWindowModel.RESULT_UNITS, **common},
            "heatsink": {"command": "aipe-fieldsim heatsink --out OUT [--h H] [--levels N]",
                         "python": "aipe_fieldsim.models.HeatSinkModel(out, params).run(levels=(0, 1, 2))",
                         "title": HeatSinkModel.title, "parameters": params_of(HEATSINK_DEFAULTS),
                         "parameter_notes": {
                             "h_levels_m": derived + "1.5, 1.0 and 0.7 fin thicknesses (list, one maximum element size per mesh level)",
                             "device_count": "devices in a row along the base length, pitch 2 * footprint_offset_m, centred",
                             "device_powers_W": "null = device_power_W for every device; else a list with one loss per device",
                             "fin_count": "0 = plain plate (e.g. a cold plate represented by h_W_per_m2_K on its top face)",
                             "h_W_per_m2_K": "supplied uniform film coefficient; not computed by this package"},
                         "result_notes": "one T_footprint_<i>_mean_K per device; the listed keys are those of the default two devices",
                         "results": HeatSinkModel.RESULT_UNITS, **common},
        },
        "documentation": "docs/agent-interface.md",
    }


def cmd_describe(args) -> int:
    info = describe()
    if args.model:
        info = info["models"][args.model]
    print(json.dumps(jsonable(info), indent=2))
    return 0


def _print_model(summary: dict, workdir: Path) -> None:
    keys = ("model", "status", "status_note", "parameters", "results", "checks", "all_checks_passed", "timing")
    out = {k: summary[k] for k in keys if k in summary}
    out["summary_path"] = str(Path(workdir) / "summary.json")
    print(json.dumps(jsonable(out), indent=2))


def cmd_doctor(args) -> int:
    from .tools import qualify_all, tool_manifest

    if args.qualify:
        manifest = qualify_all(Path(args.qualify))
    else:
        manifest = tool_manifest()
    if args.json:
        print(json.dumps(jsonable(manifest), indent=2))
    else:
        for key in ("elmersolver", "elmergrid", "gmsh"):
            info = manifest[key]
            state = "found" if info["found"] else "MISSING"
            print(f"{info['name']:<28} {state:<8} version={info.get('version')} source={info.get('source')} path={info.get('path')}")
            for note in info.get("notes", []):
                print(f"    note: {note}")
        py = manifest["python"]
        print(f"{'Python':<28} found    version={py['version']} packages={py['packages']}")
        if "qualification" in manifest:
            for key, res in manifest["qualification"].items():
                print(f"qualification {key}: {'PASSED' if res.get('passed') else 'FAILED'} - {res.get('test')} {res.get('error', '')}")
        print("OpenFOAM (CFD): not integrated - see docs/jobs/openfoam-heatsink-cfd-job.md for the blocked job specification")
    ok = manifest["elmersolver"]["found"] and manifest["elmergrid"]["found"] and manifest["gmsh"]["found"]
    if "qualification" in manifest:
        ok = ok and all(r.get("passed") for r in manifest["qualification"].values())
    return 0 if ok else 1


def cmd_benchmark(args) -> int:
    from .benchmarks import ALIASES, REGISTRY, get_benchmark
    from .elmer import ElmerTools

    names = list(REGISTRY) if args.name == "all" else [ALIASES.get(args.name, args.name)]
    tools = ElmerTools.discover()
    params = _parse_params(args.param)
    levels = list(range(args.levels))
    rc = 0
    for name in names:
        cls = get_benchmark(name)
        bench = cls(Path(args.out) / name, params=params if len(names) == 1 else None, tools=tools, plots=not args.no_plots)
        print(f"[{name}] running levels {levels} in {bench.workdir} ...", flush=True)
        summary = bench.run(levels)
        for comp in summary["comparisons"]:
            err = comp["rel_error_finest"]
            err_text = f"{100 * err:.3g} %" if err is not None else "(no analytic value)"
            print(f"  {comp['quantity']:<40} analytic={comp['analytic']!s:<24} fem={comp['fem_finest']:<24.10g} error={err_text}")
        for ch in summary["checks"]:
            print(f"  check {ch['name']:<40} {ch['value']:.3e} (tol {ch['tolerance']:.1e}) {'ok' if ch['passed'] else 'FAILED'}")
            rc = rc or (0 if ch["passed"] else 2)
        print(f"  total {summary['timing']['total_s']} s; summary: {bench.workdir / 'summary.json'}")
    return rc


def cmd_transformer(args) -> int:
    from .models.transformer_window import TransformerWindowModel

    params = _load_params(args)
    if args.interleave:
        params["interleaved"] = True
    model = TransformerWindowModel(Path(args.out), params=params, plots=not args.no_plots)
    summary = model.run(harmonic=not args.no_harmonic, levels=list(range(args.levels)))
    _print_model(summary, model.workdir)
    return 0 if summary.get("status") == "executed" and summary.get("all_checks_passed", True) else 1


def cmd_heatsink(args) -> int:
    from .models.heatsink import HeatSinkModel

    params = _load_params(args)
    if args.h is not None:
        params["h_W_per_m2_K"] = args.h
    model = HeatSinkModel(Path(args.out), params=params, plots=not args.no_plots)
    summary = model.run(levels=list(range(args.levels)))
    _print_model(summary, model.workdir)
    return 0 if summary.get("status") == "executed" and summary.get("all_checks_passed", True) else 1


def cmd_self_test(args) -> int:
    from .selftest import run_self_test

    return 0 if run_self_test() == 0 else 1


def cmd_report(args) -> int:
    from .report import write_results

    path = write_results(Path(args.runs), Path(args.out))
    print(f"wrote {path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="aipe-fieldsim", description="Gmsh + Elmer FEM field-simulation workflows with analytic benchmarks")
    p.add_argument("--version", action="version", version=f"aipe-fieldsim {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    d = sub.add_parser("doctor", help="locate Gmsh/ElmerSolver/ElmerGrid and report versions; --qualify runs tiny known-answer cases")
    d.add_argument("--qualify", metavar="DIR", help="directory for the qualification cases")
    d.add_argument("--json", action="store_true")
    d.set_defaults(func=cmd_doctor)

    b = sub.add_parser("benchmark", help="run an analytic benchmark with a mesh-convergence study")
    b.add_argument("name", help="slab | coax | skin | fin | all (or full names)")
    b.add_argument("--out", default="runs/benchmarks")
    b.add_argument("--levels", type=int, default=3, help="number of refinement levels (default 3)")
    b.add_argument("--param", action="append", help="override a parameter, key=value (JSON value), single benchmark only")
    b.add_argument("--no-plots", action="store_true")
    b.set_defaults(func=cmd_benchmark)

    t = sub.add_parser("transformer", help="2-D E-core transformer window: leakage/magnetising inductance and homogenised AC loss factor")
    t.add_argument("--out", default="runs/transformer")
    t.add_argument("--interleave", action="store_true", help="P-S-P interleaved winding arrangement")
    t.add_argument("--no-harmonic", action="store_true", help="skip the 100 kHz harmonic solve")
    t.add_argument("--levels", type=int, default=3, help="mesh refinement levels for the magnetostatic solves (default 3)")
    t.add_argument("--params-file", metavar="FILE", help="JSON object of parameter overrides (see: aipe-fieldsim describe transformer)")
    t.add_argument("--param", action="append", help="override a parameter, key=value (JSON value); applied after --params-file")
    t.add_argument("--no-plots", action="store_true")
    t.set_defaults(func=cmd_transformer)

    hs = sub.add_parser("heatsink", help="3-D finned heat sink with two TO-247 sources and a convective film coefficient")
    hs.add_argument("--out", default="runs/heatsink")
    hs.add_argument("--h", type=float, default=None, help="film coefficient W/m^2/K (default 25; typical 25 natural, 80 forced air); "
                    "overrides h_W_per_m2_K from --params-file")
    hs.add_argument("--levels", type=int, default=3, help="mesh refinement levels (default 3: 3 mm, 2 mm, 1.4 mm)")
    hs.add_argument("--params-file", metavar="FILE", help="JSON object of parameter overrides (see: aipe-fieldsim describe heatsink)")
    hs.add_argument("--param", action="append", help="override a parameter, key=value (JSON value); applied after --params-file")
    hs.add_argument("--no-plots", action="store_true")
    hs.set_defaults(func=cmd_heatsink)

    ds = sub.add_parser("describe", help="print the models' parameters (defaults, units), result keys and output files as JSON")
    ds.add_argument("model", nargs="?", choices=["transformer", "heatsink"])
    ds.set_defaults(func=cmd_describe)

    st = sub.add_parser("self-test", help="check the installation without Gmsh or Elmer: closed-form solutions against the recorded "
                        "FEM results shipped with the package; writes nothing into the current directory")
    st.set_defaults(func=cmd_self_test)

    r = sub.add_parser("report", help="collect summary.json files into results/benchmarks.md")
    r.add_argument("--runs", default="runs")
    r.add_argument("--out", default="results")
    r.set_defaults(func=cmd_report)
    return p


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command not in ("transformer", "heatsink"):
        return args.func(args)
    # The model commands print exactly one JSON object on stdout, also when they fail.
    from .elmer import ElmerCaseError

    def fail(code: int, kind: str, exc: BaseException) -> int:
        message = exc.args[0] if isinstance(exc, KeyError) and exc.args else str(exc)
        print(json.dumps({"status": "error", "error": kind, "message": str(message)}, indent=2))
        return code

    try:
        return args.func(args)
    except (KeyError, ValueError, FileNotFoundError) as exc:  # json.JSONDecodeError is a ValueError
        return fail(2, "invalid_input", exc)
    except ElmerCaseError as exc:
        return fail(3, "solver_failed", exc)
    except RuntimeError as exc:
        return fail(3, "tool_unavailable_or_failed", exc)


if __name__ == "__main__":
    sys.exit(main())
