"""Model interface without Elmer: CLI description and errors, analytic references, window geometry classification."""
import json
import math

import pytest

from aipe_fieldsim import cli
from aipe_fieldsim.analytic import plate_fin_heatsink_resistance
from aipe_fieldsim.geometry import finned_heatsink_areas
from aipe_fieldsim.models.heatsink import HEATSINK_DEFAULTS
from aipe_fieldsim.models.transformer_window import TransformerWindowModel, window_params_from_core_dimensions


class _NoTools:
    """Stands in for ElmerTools where only the geometry or the parameters are exercised."""

    def manifest(self):
        return {}


def test_describe_lists_every_parameter_with_unit(capsys):
    assert cli.main(["describe"]) == 0
    info = json.loads(capsys.readouterr().out)
    hs, tw = info["models"]["heatsink"], info["models"]["transformer"]
    assert set(hs["parameters"]) == set(HEATSINK_DEFAULTS)
    assert hs["parameters"]["h_W_per_m2_K"] == {"default": 25.0, "unit": "W/m^2/K"}
    assert hs["parameters"]["T_ambient_K"]["unit"] == "K" and hs["parameters"]["fin_count"]["unit"] == "1"
    assert tw["parameters"]["frequency_Hz"]["unit"] == "Hz" and tw["parameters"]["I1_A"]["unit"] == "A"
    assert tw["results"]["L_leakage_primary_H"] == "H" and hs["results"]["R_th_hotspot_K_per_W"] == "K/W"
    assert cli.main(["describe", "heatsink"]) == 0
    assert json.loads(capsys.readouterr().out)["command"].startswith("aipe-fieldsim heatsink")


def test_model_commands_report_invalid_input_as_json(tmp_path, capsys):
    assert cli.main(["heatsink", "--out", str(tmp_path / "a"), "--param", "no_such_parameter=1"]) == 2
    err = json.loads(capsys.readouterr().out)
    assert err["status"] == "error" and err["error"] == "invalid_input" and "no_such_parameter" in err["message"]
    bad = tmp_path / "params.json"
    bad.write_text("[1, 2]")
    assert cli.main(["transformer", "--out", str(tmp_path / "b"), "--params-file", str(bad)]) == 2
    assert json.loads(capsys.readouterr().out)["error"] == "invalid_input"
    assert cli.main(["transformer", "--out", str(tmp_path / "c"), "--params-file", str(tmp_path / "missing.json")]) == 2
    assert json.loads(capsys.readouterr().out)["status"] == "error"


def test_params_file_then_param_overrides(tmp_path):
    f = tmp_path / "p.json"
    f.write_text(json.dumps({"fin_count": 12, "h_W_per_m2_K": 60.0}))
    args = cli.build_parser().parse_args(["heatsink", "--params-file", str(f), "--param", "fin_count=10"])
    assert cli._load_params(args) == {"fin_count": 10, "h_W_per_m2_K": 60.0}
    assert args.h is None  # --h only overrides when given


def test_plate_fin_references():
    p = dict(HEATSINK_DEFAULTS)
    areas = finned_heatsink_areas(p)
    ref = plate_fin_heatsink_resistance(areas, 25.0, 200.0, p["fin_thickness_m"], p["fin_height_m"], p["base_width_m"])
    assert ref["R_th_isothermal_limit_K_per_W"] == pytest.approx(1 / (25.0 * 0.03272), rel=1e-12)
    assert 0.95 < ref["fin_efficiency"] < 1.0
    assert ref["R_th_fin_theory_K_per_W"] > ref["R_th_isothermal_limit_K_per_W"]
    # k -> infinity: the fin theory tends to the isothermal limit
    stiff = plate_fin_heatsink_resistance(areas, 25.0, 1e9, p["fin_thickness_m"], p["fin_height_m"], p["base_width_m"])
    assert stiff["R_th_fin_theory_K_per_W"] == pytest.approx(stiff["R_th_isothermal_limit_K_per_W"], rel=1e-6)
    m = math.sqrt(25.0 * 2 * (0.06 + 0.002) / (200.0 * 0.06 * 0.002))
    assert ref["fin_parameter_mL"] == pytest.approx(m * 0.026)


def test_window_params_from_core_dimensions(tmp_path):
    # E 65/32/27 outline (assembled pair), metres
    dims = {"length_a": 65e-3, "height_b_half": 32.8e-3, "depth_c": 27.4e-3, "centre_leg_width": 20e-3,
            "window_width_total": 44.2e-3, "window_height_half": 22.2e-3}
    params = window_params_from_core_dimensions(dims)
    assert params["window_width_m"] == pytest.approx(12.1e-3) and params["window_height_m"] == pytest.approx(44.4e-3)
    assert params["outer_leg_width_m"] == pytest.approx(10.4e-3) and params["yoke_thickness_m"] == pytest.approx(10.6e-3)
    model = TransformerWindowModel(tmp_path, params={**params, "primary_width_m": 4e-3, "secondary_width_m": 4e-3}, tools=_NoTools())
    assert model._layout()["window_r"]["xmax"] == pytest.approx(22.1e-3)
    with pytest.raises(ValueError, match="non-positive"):
        window_params_from_core_dimensions({**dims, "window_width_total": 10e-3})


def test_window_layout_errors(tmp_path):
    with pytest.raises(ValueError, match="do not fit"):
        TransformerWindowModel(tmp_path, params={"primary_width_m": 12e-3, "secondary_width_m": 12e-3}, tools=_NoTools())._layout()
    with pytest.raises(ValueError, match="no winding height"):
        TransformerWindowModel(tmp_path, params={"winding_margin_m": 20e-3}, tools=_NoTools())._layout()


@pytest.mark.mesh
@pytest.mark.parametrize("params", [
    {},
    {"interleaved": True},
    {"winding_margin_m": 0.0},  # blocks span the full window height: the window air is cut into separate strips
    {"winding_margin_m": 0.0, "interleaved": True},
    {"winding_margin_m": 0.0, "clearance_centre_m": 0.0, "insulation_gap_m": 0.0, "primary_width_m": 10e-3, "secondary_width_m": 10e-3},
    # a small 3 kW-class window and a large 100 kW-class window (dimensions only; see docs/scaling.md)
    {"centre_leg_width_m": 12e-3, "outer_leg_width_m": 6e-3, "yoke_thickness_m": 6e-3, "window_width_m": 9e-3, "window_height_m": 26e-3,
     "primary_width_m": 2.5e-3, "secondary_width_m": 2.5e-3, "clearance_centre_m": 1e-3, "insulation_gap_m": 0.5e-3, "winding_margin_m": 1e-3,
     "air_margin_m": 4e-3},
    {"centre_leg_width_m": 70e-3, "outer_leg_width_m": 35e-3, "yoke_thickness_m": 35e-3, "window_width_m": 60e-3, "window_height_m": 150e-3,
     "primary_width_m": 18e-3, "secondary_width_m": 18e-3, "clearance_centre_m": 5e-3, "insulation_gap_m": 8e-3, "winding_margin_m": 8e-3,
     "air_margin_m": 20e-3},
])
def test_window_mesh_classifies_every_region(tmp_path, params):
    model = TransformerWindowModel(tmp_path, params=params, tools=_NoTools(), plots=False)
    scale = model.params["window_width_m"] / 20e-3
    stats = model._write_mesh(tmp_path / "window.msh", 4e-3 * scale, 2e-3 * scale)
    blocks = 6 if model.params["interleaved"] else 4
    assert len(stats["physical"]) == 2 + blocks and stats["elements"] > 500
    assert {"core", "air", "pri0_r", "pri0_l", "sec0_r", "sec0_l"} <= set(stats["physical"])


def test_mesh_sizes_follow_the_geometry_unless_given(tmp_path):
    from aipe_fieldsim.models.heatsink import HeatSinkModel

    tw = TransformerWindowModel(tmp_path, tools=_NoTools())
    assert (tw.params["h0_window_m"], tw.params["h0_core_m"]) == (1.0e-3, 2.0e-3)  # the values of the recorded runs
    small = TransformerWindowModel(tmp_path, params={"primary_width_m": 2e-3, "secondary_width_m": 3e-3}, tools=_NoTools())
    assert small.params["h0_window_m"] == pytest.approx(0.4e-3) and small.params["h0_core_m"] == pytest.approx(0.8e-3)
    given = TransformerWindowModel(tmp_path, params={"h0_window_m": 2e-3}, tools=_NoTools())
    assert (given.params["h0_window_m"], given.params["h0_core_m"]) == (2e-3, 4e-3)
    hs = HeatSinkModel(tmp_path, tools=_NoTools())
    assert hs.params["h_levels_m"] == [3.0e-3, 2.0e-3, 1.4e-3]  # the values of the recorded runs
    assert HeatSinkModel(tmp_path, params={"fin_thickness_m": 1e-3}, tools=_NoTools()).params["h_levels_m"] == [1.5e-3, 1.0e-3, 0.7e-3]
    assert HeatSinkModel(tmp_path, params={"fin_count": 0}, tools=_NoTools()).params["h_levels_m"][1] == pytest.approx(3.0e-3)


def test_device_powers_and_footprint_positions(tmp_path):
    from aipe_fieldsim.geometry import footprint_centres
    from aipe_fieldsim.models.heatsink import HeatSinkModel

    assert footprint_centres(HEATSINK_DEFAULTS) == pytest.approx([30e-3, 70e-3])  # unchanged two-device layout
    three = {**HEATSINK_DEFAULTS, "device_count": 3, "footprint_offset_m": 15e-3}
    assert footprint_centres(three) == pytest.approx([20e-3, 50e-3, 80e-3])
    with pytest.raises(ValueError, match="do not fit"):
        footprint_centres({**HEATSINK_DEFAULTS, "device_count": 4})
    with pytest.raises(ValueError, match="overlap"):
        footprint_centres({**HEATSINK_DEFAULTS, "footprint_offset_m": 5e-3})
    model = HeatSinkModel(tmp_path, params={"device_count": 3, "footprint_offset_m": 15e-3, "device_powers_W": [10.0, 30.0, 20.0]}, tools=_NoTools())
    assert model.device_powers() == [10.0, 30.0, 20.0]
    bcs = model.problem().describe()["boundary_conditions"]
    assert [b["name"] for b in bcs] == ["footprint_1", "footprint_2", "footprint_3", "convective", "bottom_adiabatic"]
    assert bcs[1]["flux_W_per_m2"] == pytest.approx(30.0 / (16e-3 * 21e-3))
    with pytest.raises(ValueError, match="device_powers_W has 2 values"):
        HeatSinkModel(tmp_path, params={"device_count": 3, "footprint_offset_m": 15e-3, "device_powers_W": [1.0, 2.0]}, tools=_NoTools()).device_powers()


@pytest.mark.mesh
@pytest.mark.parametrize("overrides", [
    {"device_count": 1},
    {"device_count": 3, "footprint_offset_m": 15e-3},
    {"fin_count": 0},  # plain plate
    # a 100 kW-class sink: 300 x 200 mm base, 30 fins of 3 x 60 mm, three 62 x 106 mm module baseplates
    {"base_length_m": 0.3, "base_width_m": 0.2, "base_thickness_m": 15e-3, "fin_count": 30, "fin_thickness_m": 3e-3, "fin_height_m": 60e-3,
     "device_count": 3, "footprint_length_m": 62e-3, "footprint_width_m": 106e-3, "footprint_offset_m": 45e-3},
])
def test_heatsink_geometry_variants(overrides):
    from aipe_fieldsim.geometry import finned_heatsink
    from aipe_fieldsim.meshing import gmsh_session

    p = {**HEATSINK_DEFAULTS, **overrides}
    expected = finned_heatsink_areas(p)
    with gmsh_session("heatsink-variants") as gmsh:
        ids = finned_heatsink(gmsh, p)["boundaries"]

        def mass(name):
            return sum(gmsh.model.occ.getMass(2, e) for e in gmsh.model.getEntitiesForPhysicalGroup(2, ids[name]))

        assert list(ids) == [f"footprint_{i}" for i in range(1, p["device_count"] + 1)] + ["convective", "bottom"]
        for i in range(1, p["device_count"] + 1):
            assert mass(f"footprint_{i}") == pytest.approx(expected["footprint_m2"], rel=1e-9)
        assert mass("convective") == pytest.approx(expected["convective_m2"], rel=1e-9)
        assert mass("bottom") == pytest.approx(expected["bottom_uncovered_m2"], rel=1e-9)
