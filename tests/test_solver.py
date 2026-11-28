"""End-to-end tests that execute Gmsh, ElmerGrid and ElmerSolver (marker: solver).

They run the coarsest level of each benchmark plus small instances of the two DAB models and are
skipped automatically when the tools are not found (see conftest.py).
"""
import json

import pytest

pytestmark = pytest.mark.solver


def _comparison(summary, quantity):
    return next(c for c in summary["comparisons"] if c["quantity"] == quantity)


def test_elmer_qualification(solver_tools, tmp_path):
    from aipe_fieldsim.tools import qualify_elmer

    result = qualify_elmer(tmp_path)
    assert result["passed"], result
    record = json.loads((tmp_path / "elmer-qualification" / "case.json").read_text())
    assert record["tools"]["elmersolver"]["version"]
    assert any(a["path"] == "case.sif" for a in record["artifacts"])
    assert record["mesh"]["boundaries"]["4"]["bbox_max"][0] == 0.0  # side 4 is the left edge x = 0


def test_slab_benchmark_coarse(solver_tools, tmp_path):
    from aipe_fieldsim.benchmarks import SlabBenchmark

    summary = SlabBenchmark(tmp_path, tools=solver_tools, plots=False).run(levels=(0,))
    assert _comparison(summary, "T_face_K")["rel_error_finest"] < 1e-8
    assert _comparison(summary, "Q_convective_W_per_m")["rel_error_finest"] < 1e-8
    assert _comparison(summary, "Q_dirichlet_W_per_m")["rel_error_finest"] < 1e-8
    assert summary["all_checks_passed"]
    assert (tmp_path / "summary.json").is_file()


def test_skin_depth_benchmark_coarse(solver_tools, tmp_path):
    from aipe_fieldsim.benchmarks import SkinDepthBenchmark

    summary = SkinDepthBenchmark(tmp_path, tools=solver_tools, plots=False).run(levels=(0,))
    assert _comparison(summary, "loss_per_depth_W_per_m")["rel_error_finest"] < 5e-3
    assert _comparison(summary, "J_surface_A_per_m2")["rel_error_finest"] < 1e-6
    assert summary["all_checks_passed"]


def test_coax_benchmark_coarse(solver_tools, tmp_path):
    from aipe_fieldsim.benchmarks import CoaxBenchmark

    summary = CoaxBenchmark(tmp_path, tools=solver_tools, plots=False).run(levels=(0,))
    assert _comparison(summary, "L_per_length_H_per_m")["rel_error_finest"] < 0.05
    assert summary["all_checks_passed"]


def test_fin_benchmark_coarse(solver_tools, tmp_path):
    from aipe_fieldsim.benchmarks import FinBenchmark

    summary = FinBenchmark(tmp_path, tools=solver_tools, plots=False).run(levels=(0,))
    assert _comparison(summary, "heat_rate_W")["rel_error_finest"] < 0.02
    assert _comparison(summary, "T_tip_K")["rel_error_finest"] < 1e-3
    assert summary["all_checks_passed"]


def test_heatsink_model_small(solver_tools, tmp_path):
    from aipe_fieldsim.models import HeatSinkModel

    model = HeatSinkModel(tmp_path, params={"h_levels_m": [4.0e-3], "fin_count": 4, "base_length_m": 60e-3}, tools=solver_tools, plots=False)
    summary = model.run(levels=(0,))
    assert summary["status"] == "executed"
    checks = {c["name"]: c for c in summary["checks"]}
    assert checks["energy_conservation"]["passed"]
    assert checks["footprint_area"]["passed"]
    assert summary["results"]["Q_convective_W"]["value"] == pytest.approx(40.0, rel=1e-6)
    assert summary["results"]["T_max_K"]["value"] > 300.0


def test_transformer_model_static_quick(solver_tools, tmp_path):
    from aipe_fieldsim.models import TransformerWindowModel

    model = TransformerWindowModel(tmp_path, params={"h0_core_m": 4e-3, "h0_window_m": 2e-3}, tools=solver_tools, plots=False)
    summary = model.run(harmonic=False, levels=(0,))
    assert summary["status"] == "executed"
    checks = {c["name"]: c for c in summary["checks"]}
    assert checks["ampere_turn_balance_right_window"]["passed"]
    assert checks["primary_block_current"]["passed"]
    fem = summary["results"]["L_leakage_primary_H"]["value"]
    est = summary["results"]["L_leakage_primary_1d_estimate_H"]["value"]
    assert abs(fem - est) / est < 0.5  # same order of magnitude as the 1-D MMF estimate
    assert summary["results"]["L_magnetising_primary_H"]["value"] > fem


def test_cad_heatsink_model_coarse(solver_tools, tmp_path):
    from pathlib import Path

    from aipe_fieldsim.models import CadHeatSinkModel

    cad = Path(__file__).resolve().parents[1] / "examples" / "dab_10kw_heatsink" / "cad"
    params = {"step_file": str(cad / "dab_heatsink.step"), "metadata_file": str(cad / "dab_heatsink.metadata.json"),
              "device_loss_W": {"Q1": 15.0, "Q2": 15.0}, "mesh_levels_m": [[6e-3, 2e-3, 0.6e-3]]}
    summary = CadHeatSinkModel(tmp_path, params=params, tools=solver_tools, plots=False).run(levels=(0,))
    checks = {c["name"]: c for c in summary["checks"]}
    assert all(c["passed"] for c in checks.values()), checks
    assert summary["results"]["Q_convective_W"]["value"] == pytest.approx(30.0, rel=1e-6)
    assert summary["results"]["T_case_Q1_mean_K"]["value"] > 313.15


def test_transformer_leakage_analytic_limit(solver_tools, tmp_path):
    """Analytic limit: winding blocks over the full window height and a highly permeable core.

    The window walls are then flux-normal boundaries, the leakage field is exactly one-dimensional
    (H_y(x) = F(x)/h_w) and the 1-D MMF-diagram formula is the exact solution of the 2-D problem, so the FEM
    leakage inductance must converge to it (both use the same depth scaling, which this test does not check).
    """
    from aipe_fieldsim.models import TransformerWindowModel

    model = TransformerWindowModel(tmp_path, params={"winding_margin_m": 0.0, "mu_r_core": 1.0e6}, tools=solver_tools, plots=False)
    summary = model.run(harmonic=False, levels=(0, 1))
    assert summary["all_checks_passed"], summary["checks"]
    fem = summary["results"]["L_leakage_primary_H"]["value"]
    exact = summary["results"]["L_leakage_primary_1d_estimate_H"]["value"]
    levels = summary["leakage_convergence"]
    errors = [abs(row["value"] - exact) / exact for row in levels]
    assert errors[-1] < 5e-3, (fem, exact, errors)
    assert errors[-1] < errors[0]  # refinement moves the FEM value towards the closed form
    assert summary["results"]["leakage_energy_window_fraction"]["value"] > 0.9999
    assert set(summary["results"]) <= set(TransformerWindowModel.RESULT_UNITS)


def test_heatsink_isothermal_analytic_limit(solver_tools, tmp_path):
    """Analytic limit: with a very high conductivity the sink is isothermal and T - T_amb = Q/(h A) exactly."""
    from aipe_fieldsim.geometry import finned_heatsink_areas
    from aipe_fieldsim.models import HeatSinkModel

    params = {"k_W_per_m_K": 2.0e4, "h_levels_m": [4.0e-3], "h_W_per_m2_K": 25.0, "device_power_W": 12.5}
    model = HeatSinkModel(tmp_path, params=params, tools=solver_tools, plots=False)
    summary = model.run(levels=(0,))
    assert summary["all_checks_passed"], summary["checks"]
    area = finned_heatsink_areas(model.params)["convective_m2"]
    exact_rise = 2 * 12.5 / (25.0 * area)
    assert summary["results"]["T_rise_hotspot_K"]["value"] == pytest.approx(exact_rise, rel=2e-3)
    assert summary["results"]["R_th_hotspot_K_per_W"]["value"] >= summary["results"]["R_th_isothermal_limit_K_per_W"]["value"]
    assert set(summary["results"]) == set(HeatSinkModel.RESULT_UNITS)


def test_heatsink_default_brackets_analytic_references(solver_tools, tmp_path):
    """At aluminium conductivity the FEM footprint resistance lies above 1-D fin theory by the spreading resistance."""
    from aipe_fieldsim.models import HeatSinkModel

    summary = HeatSinkModel(tmp_path, params={"h_levels_m": [3.0e-3]}, tools=solver_tools, plots=False).run(levels=(0,))
    r = {k: v["value"] for k, v in summary["results"].items()}
    assert r["R_th_isothermal_limit_K_per_W"] < r["R_th_fin_theory_K_per_W"] < r["R_th_footprint_mean_K_per_W"] <= r["R_th_hotspot_K_per_W"]
    assert 1.0 < r["R_th_footprint_vs_fin_theory_ratio"] < 1.15


def test_heatsink_three_unequal_devices_and_plain_plate(solver_tools, tmp_path):
    """More than two devices with different losses, and a plate without fins: energy is conserved and the area matches."""
    from aipe_fieldsim.models import HeatSinkModel

    params = {"device_count": 3, "footprint_offset_m": 15e-3, "device_powers_W": [10.0, 30.0, 20.0], "h_levels_m": [4.0e-3]}
    summary = HeatSinkModel(tmp_path / "three", params=params, tools=solver_tools, plots=False).run(levels=(0,))
    assert summary["all_checks_passed"], summary["checks"]
    r = {k: v["value"] for k, v in summary["results"].items()}
    assert r["Q_convective_W"] == pytest.approx(60.0, rel=1e-6)
    assert r["T_footprint_2_mean_K"] > r["T_footprint_3_mean_K"] > r["T_footprint_1_mean_K"]  # ordered as the losses

    plate = {"fin_count": 0, "h_W_per_m2_K": 2000.0, "base_thickness_m": 10e-3, "device_power_W": 150.0}
    summary = HeatSinkModel(tmp_path / "plate", params=plate, tools=solver_tools, plots=False).run(levels=(0,))
    assert summary["all_checks_passed"], summary["checks"]
    assert summary["results"]["Q_convective_W"]["value"] == pytest.approx(300.0, rel=1e-6)
