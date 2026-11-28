# Changelog

All notable changes to this project are recorded here. Versions follow semantic versioning.

## 0.2.0 - 2026-11-28

First release from the AIPE-Labs organisation.

### Added
- CI executes both models at their defaults through the command line on a clean Ubuntu 24.04 runner
  (transformer window with three mesh levels and the 100 kHz solves, its interleaved variant, heat sink at
  h = 25 and 80 W/m²K) and compares every scalar result with the recorded runs in `results/`
  (`scripts/compare_with_recorded.py`, 1 %). The exact ElmerCSC PPA package version is recorded.
- Analytical-limit checks, executed in CI: transformer leakage inductance against the exact 1-D solution
  (full-height winding blocks, μr = 1e6); heat-sink temperature rise against Q/(hA) at very high conductivity.
- Heat-sink summaries report the isothermal lower bound 1/(hA), the 1-D fin-theory resistance and the ratio
  of the FEM footprint resistance to it, and check the bound and the meshed convective area.
- Heat sink: `device_count` devices in a row with optional individual losses (`device_powers_W`);
  `fin_count = 0` for a plain plate.
- Command line: `--params-file`, `aipe-fieldsim describe` (parameters with defaults and units, result keys,
  exit codes), `summary_path` and the parameters in the printed JSON, a JSON error object on failure.
- `window_params_from_core_dimensions()` maps E-core outline dimensions onto the window parameters.
- Convergence tables carry `rel_change_vs_previous`.
- Documentation: `docs/agent-interface.md`, `docs/scaling.md`, a table of what each model is checked against in
  `docs/validation.md`.

### Changed
- Default mesh sizes follow the geometry: the transformer window uses a fifth of the thinner winding build on
  the coarsest level, the heat sink 1.5, 1.0 and 0.7 fin thicknesses. For the default geometries these are the
  previous sizes, and the recorded results are reproduced; **for other geometries the meshes, and therefore
  the results at a given level, differ from 0.1.0** unless `h0_window_m`, `h0_core_m` or `h_levels_m` are given.
- `aipe-fieldsim transformer` now exits with 1 when a model check fails (as `heatsink` already did).
- `aipe-fieldsim heatsink --h` no longer overrides a film coefficient from `--params-file` unless given.
- Result notes state the actual losses and footprint instead of "40 W" and "TO-247".
- Links, the manifest `repository` and the AIPE-Core schema identifier point at `AIPE-Labs`.

### Fixed
- Transformer window: winding blocks spanning the full window height (`winding_margin_m = 0`) failed with
  "geometry classification failed"; surfaces are now classified by bounding box.

### Unchanged on purpose
- Class names, constructor and `run()` signatures, parameter names, result keys and the summary schema
  identifiers (`aipe.field-simulation/model-summary/0.1`). New parameters and result keys are additions.
- The recorded runs under `results/` and `examples/*/results/` keep the package version (0.1.0), tool versions
  and run addresses they were produced with.

## 0.1.0 - 2026-10-29

Initial version: Gmsh + Elmer case runner with provenance records, four analytic benchmarks, the transformer
window and heat-sink models, the heat-sink example and the 10 kW DAB heat sink imported from AIPE-CAD-Agent.
No tag was published for this version.
