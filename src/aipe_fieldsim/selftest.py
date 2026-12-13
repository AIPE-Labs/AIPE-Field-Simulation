"""``aipe-fieldsim self-test``: what can be checked after installation, without Gmsh or Elmer.

The test evaluates the closed-form solutions of this package and compares them with the finite-element
results of the recorded runs shipped in :mod:`aipe_fieldsim.recorded`. It writes nothing into the current
directory (a temporary directory is used and removed), uses no network, and exits non-zero when a value
differs. Without ElmerSolver and Gmsh it does NOT execute any finite-element solve; it says so.
"""
from __future__ import annotations

import hashlib
import json
import tempfile
from importlib import resources
from pathlib import Path

from . import __version__

# largest relative difference between the recorded FEM value (finest mesh) and the closed form, per benchmark
BENCHMARK_LIMITS = {"slab_convection": 1e-5, "coax_magnetostatic": 5e-3, "skin_depth_slab": 1e-3, "fin_3d_conduction": 1e-3}
BENCHMARK_CLASSES = {"slab_convection": "SlabBenchmark", "coax_magnetostatic": "CoaxBenchmark",
                     "skin_depth_slab": "SkinDepthBenchmark", "fin_3d_conduction": "FinBenchmark"}


class _NoTools:
    """Stands in for the Elmer tool record: the self-test only evaluates formulas and layouts."""

    def manifest(self) -> dict:
        return {}


def _rel(a: float, b: float) -> float:
    return abs(a - b) / abs(b) if b else abs(a)


def _load(name: str) -> tuple[dict, bytes]:
    raw = resources.files("aipe_fieldsim.recorded").joinpath(name).read_bytes()
    return json.loads(raw.decode("utf-8")), raw


def run_self_test(echo=print) -> int:
    """Run all checks, report through ``echo`` and return the number of failed checks."""
    failures = 0
    count = 0

    def check(ok: bool, text: str) -> None:
        nonlocal failures, count
        count += 1
        failures += 0 if ok else 1
        echo(f"  {'ok  ' if ok else 'FAIL'} {text}")

    echo(f"aipe-fieldsim {__version__} self-test (writes nothing into the current directory; no network)")
    sums, _ = _load("SHA256SUMS.json")
    recorded = {}
    echo("Recorded runs shipped with the package (Windows 11, Gmsh 4.15.2, Elmer 9.0, 2026-10-21):")
    for name, expected in sums.items():
        data, raw = _load(name)
        recorded[name[:-5]] = data
        check(hashlib.sha256(raw).hexdigest() == expected, f"{name}: SHA-256 matches the stored checksum")
    check(len(recorded) == 8, f"{len(recorded)} recorded summaries present (8 expected)")

    with tempfile.TemporaryDirectory(prefix="aipe-fieldsim-selftest-") as tmp:
        from . import benchmarks
        from .analytic import plate_fin_heatsink_resistance
        from .geometry import finned_heatsink_areas
        from .models.heatsink import HeatSinkModel
        from .models.transformer_window import TransformerWindowModel
        from .analytic import leakage_from_mmf_profile

        echo("Closed-form solutions recomputed now and compared with the recorded FEM values:")
        for name, cls_name in BENCHMARK_CLASSES.items():
            rec = recorded[name]
            bench = getattr(benchmarks, cls_name)(Path(tmp) / name, params=rec["parameters"], tools=_NoTools(), plots=False)
            analytic = bench.analytic()
            keys = {fem_key: akey for fem_key, _unit, akey in bench.comparisons()}
            for comp in rec["comparisons"]:
                akey = keys.get(comp["quantity"])
                if akey is None or comp["analytic"] is None:
                    continue
                now = float(analytic[akey]["value"])
                check(_rel(now, comp["analytic"]) <= 1e-9 and comp["rel_error_finest"] <= BENCHMARK_LIMITS[name],
                      f"{name}.{comp['quantity']}: closed form {now:.9g} (recorded {comp['analytic']:.9g}), "
                      f"recorded FEM {comp['fem_finest']:.9g}, difference {comp['rel_error_finest']:.1e} "
                      f"(limit {BENCHMARK_LIMITS[name]:.0e})")

        for name in ("transformer", "transformer_interleaved"):
            rec = recorded[name]
            model = TransformerWindowModel(Path(tmp) / name, params=rec["parameters"], tools=_NoTools(), plots=False)
            lay, p = model._layout(), model.params
            i1 = p["I1_A"]
            i2 = -i1 * p["N1"] / p["N2"]
            blocks, x_prev = [], p["centre_leg_width_m"] / 2
            for b in lay["blocks"]:
                if b["xmin"] > x_prev:
                    blocks.append((b["xmin"] - x_prev, 0.0))
                blocks.append((b["xmax"] - b["xmin"], b["turns"] * (i1 if b["winding"] == "pri" else i2)))
                x_prev = b["xmax"]
            est = leakage_from_mmf_profile(blocks, model._mean_turn_length(), lay["block_height"], i1)["L_leakage_H"]
            res = {k: v["value"] for k, v in rec["results"].items()}
            check(_rel(est, res["L_leakage_primary_1d_estimate_H"]) <= 1e-9,
                  f"{name}: 1-D leakage estimate {est:.6g} H equals the recorded estimate")
            diff = _rel(res["L_leakage_primary_H"], est)
            check(diff <= 0.10, f"{name}: recorded FEM leakage {res['L_leakage_primary_H']:.6g} H is within 10 % of the 1-D estimate "
                                f"({100 * diff:.1f} %; the estimate ignores fringing)")
            check(rec["all_checks_passed"] is True, f"{name}: every check of the recorded run passed")

        spreading = {}
        for name in ("heatsink_h25", "heatsink_h80"):
            rec = recorded[name]
            params = {k: v for k, v in rec["parameters"].items()}
            model = HeatSinkModel(Path(tmp) / name, params=params, tools=_NoTools(), plots=False)
            p = model.params
            ref = plate_fin_heatsink_resistance(finned_heatsink_areas(p), p["h_W_per_m2_K"], p["k_W_per_m_K"], p["fin_thickness_m"],
                                                p["fin_height_m"], p["base_width_m"], bottom_convective=p["bottom_convective"])
            res = {k: v["value"] for k, v in rec["results"].items()}
            check(_rel(res["convective_area_m2"], ref["convective_area_m2"]) <= 1e-9,
                  f"{name}: recorded convective area equals the closed-form area {ref['convective_area_m2']:.6g} m^2")
            check(_rel(res["Q_convective_W"], sum(model.device_powers())) <= 1e-6,
                  f"{name}: recorded heat out {res['Q_convective_W']:.6f} W equals the injected loss")
            lower, fin = ref["R_th_isothermal_limit_K_per_W"], ref["R_th_fin_theory_K_per_W"]
            spreading[name] = res["R_th_footprint_mean_K_per_W"] - fin
            check(lower < fin < res["R_th_footprint_mean_K_per_W"] <= res["R_th_hotspot_K_per_W"],
                  f"{name}: 1/(hA) = {lower:.4f} < fin theory {fin:.4f} < recorded FEM footprint {res['R_th_footprint_mean_K_per_W']:.4f} "
                  f"<= hotspot {res['R_th_hotspot_K_per_W']:.4f} K/W")
        a, b = spreading["heatsink_h25"], spreading["heatsink_h80"]
        check(_rel(a, b) <= 0.10, f"heat sink: FEM footprint resistance minus fin theory (heat spreading in the base, which fin theory omits) "
                                  f"is {a:.4f} K/W at h = 25 and {b:.4f} K/W at h = 80 W/m^2/K: independent of h within 10 %")

        from .tools import find_elmer, find_gmsh, qualify_all

        gmsh = find_gmsh()
        solver, grid = find_elmer()
        echo("External tools:")
        echo(f"  Gmsh python module: {'found ' + str(gmsh.version) if gmsh.found else 'not available (' + '; '.join(gmsh.notes)[:120] + ')'}")
        echo(f"  ElmerSolver: {'found ' + str(solver.version) if solver.found else 'not found'}; "
             f"ElmerGrid: {'found ' + str(grid.version) if grid.found else 'not found'}")
        fem_executed = False
        if gmsh.found and solver.found and grid.found:
            manifest = qualify_all(Path(tmp) / "qualify")
            for key, result in manifest["qualification"].items():
                check(bool(result.get("passed")), f"known-answer case executed with {key}: {result.get('test')} {result.get('error', '')}")
            fem_executed = True

    echo(f"{count - failures} of {count} checks passed.")
    echo("A pass shows: the package is installed with its recorded data intact, the closed-form solutions evaluate to the recorded "
         "values, and the recorded finite-element results agree with them within the stated limits.")
    if fem_executed:
        echo("It also executed one small Gmsh mesh and one small Elmer solve with a known answer. It did not run the models; "
             "use 'aipe-fieldsim benchmark all' for the mesh-convergence studies.")
    else:
        echo("It does NOT show that a finite-element solve works on this machine: no mesh was generated and no solver was run, "
             "because Gmsh and/or Elmer are not available here. Install them and run 'aipe-fieldsim doctor --qualify DIR'.")
    return failures
