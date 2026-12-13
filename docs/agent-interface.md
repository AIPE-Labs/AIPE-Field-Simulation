# Driving the models without reading the source

The two models are available three ways; all take the same parameters and write the same `summary.json`.

| Way | Call |
| --- | --- |
| Command line | `aipe-fieldsim transformer --out OUT [--params-file FILE] [--param key=value ...]`, `aipe-fieldsim heatsink --out OUT ...` |
| Python | `aipe_fieldsim.models.TransformerWindowModel(out, params).run(harmonic=True, levels=(0, 1, 2))`, `aipe_fieldsim.models.HeatSinkModel(out, params).run(levels=(0, 1, 2))` |
| Self-description | `aipe-fieldsim describe [transformer|heatsink]` prints every parameter with default and unit, the result keys with units, the exit codes and the files written, as JSON |

`aipe-fieldsim self-test` checks an installation without Gmsh or Elmer and says what it did not check.
There is no MCP server; the command line with JSON in and JSON out is the machine interface.

## Input

A JSON object of parameter overrides. Every key carries its SI unit as a suffix (`_m`, `_K`, `_W`,
`_W_per_m2_K`, `_Hz`, `_A`, ...). Unknown keys are rejected. Anything not given keeps its default.

```json
{"N1": 18, "N2": 9, "I1_A": 14.3, "frequency_Hz": 100000,
 "centre_leg_width_m": 0.020, "window_width_m": 0.0121, "window_height_m": 0.0444,
 "outer_leg_width_m": 0.0104, "yoke_thickness_m": 0.0106, "core_depth_m": 0.0274,
 "primary_width_m": 0.004, "secondary_width_m": 0.004}
```

```sh
aipe-fieldsim transformer --params-file window.json --no-harmonic --levels 2 --out runs/my-window
aipe-fieldsim heatsink --param fin_count=12 --param device_powers_W='[18, 22]' --h 60 --out runs/my-sink
```

`window_params_from_core_dimensions()` in `aipe_fieldsim.models.transformer_window` converts the outline
dimensions of an E-core record (`length_a`, `height_b_half`, `depth_c`, `centre_leg_width`,
`window_width_total`, `window_height_half`, metres) into the six core parameters above.

## Output

Standard output is exactly one JSON object, also on failure; solver chatter goes to log files.

```json
{"model": "heatsink_3d", "status": "executed",
 "parameters": {"...": "every parameter actually used, including derived mesh sizes"},
 "results": {"T_max_K": {"value": 353.42, "unit": "K", "note": "hotspot (finest mesh)"}, "...": {}},
 "checks": [{"name": "energy_conservation", "value": 6.3e-12, "tolerance": 1e-06, "passed": true, "description": "..."}],
 "all_checks_passed": true, "timing": {"total_s": 13.4}, "summary_path": "runs/my-sink/summary.json"}
```

On failure: `{"status": "error", "error": "invalid_input" | "solver_failed" | "tool_unavailable_or_failed", "message": "..."}`.

| Exit code | Meaning |
| --- | --- |
| 0 | executed and every check passed |
| 1 | executed but a check failed, or the model did not execute |
| 2 | invalid parameters or input file |
| 3 | Gmsh, ElmerGrid or ElmerSolver missing or failed |

`OUT/summary.json` is the complete record (schema id `aipe.field-simulation/model-summary/0.1`): the object above
plus `limitations`, the convergence table (`leakage_convergence` or `convergence_T_max`, each row with
`rel_change_vs_previous`), per-level values, tool versions and evidence fragments. Each solve has its own
directory with `case.sif`, `elmersolver.log`, `results.json`, `case.json` (commands, versions, SHA-256 of every
file) and the `.vtu` fields.

Read `limitations` before using a number: it says what the model leaves out (see also
[scaling.md](scaling.md) and [limitations.md](limitations.md)).

## Result keys

Transformer window (`aipe-fieldsim describe transformer` is authoritative):

| Key | Unit | Meaning |
| --- | --- | --- |
| `L_leakage_primary_H` | H | leakage inductance referred to the primary, FEM energy on the finest mesh, depth = half the mean turn length |
| `L_leakage_primary_1d_estimate_H` | H | 1-D MMF-diagram value for the same layout |
| `L_leakage_richardson_H` | H | Richardson extrapolation (three levels needed) |
| `L_magnetising_primary_H` | H | FEM energy with the secondary open, depth = core depth |
| `L_magnetising_reluctance_estimate_H` | H | N²μ0μrA/l estimate |
| `max_B_window_T` | T | peak leakage flux density in the window at `I1_A` |
| `leakage_energy_window_fraction` | 1 | share of the leakage energy outside the core |
| `F_R_litz_proximity_estimate` | 1 | analytical strand-level proximity estimate from the static field; an approximation |
| `F_R_homogenised_block` (and `_primary`, `_secondary`), `P_ac_homogenised_W_per_m`, `P_dc_reference_W_per_m` | 1, W/m | harmonic solve with homogenised solid blocks; an indicator, not a litz or foil loss prediction; absent with `--no-harmonic` |

Heat sink (`aipe-fieldsim describe heatsink`):

| Key | Unit | Meaning |
| --- | --- | --- |
| `T_max_K`, `T_rise_hotspot_K` | K | hotspot temperature and its rise above ambient |
| `T_footprint_<i>_mean_K` | K | area-mean temperature under device *i* (one key per device) |
| `R_th_hotspot_K_per_W`, `R_th_footprint_mean_K_per_W` | K/W | resistances to ambient referred to the total loss |
| `Q_convective_W` | W | heat leaving through the convective faces; equals the total loss |
| `R_th_isothermal_limit_K_per_W` | K/W | analytic 1/(hA), lower bound of the hotspot resistance |
| `R_th_fin_theory_K_per_W` | K/W | analytic 1-D fin theory with an isothermal base |
| `R_th_footprint_vs_fin_theory_ratio` | 1 | FEM footprint resistance over fin theory; the excess is heat spreading |
