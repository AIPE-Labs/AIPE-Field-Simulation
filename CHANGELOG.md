# Changelog

All notable changes to this project are recorded here. Versions follow semantic versioning.

## 0.3.0 - 2026-12-13

### Added
- `aipe-fieldsim self-test`: checks an installation without Gmsh or Elmer. It verifies the checksums of the
  recorded runs now shipped inside the package (`aipe_fieldsim.recorded`, byte-identical copies of
  `results/*/summary.json`), recomputes the closed-form solutions and compares them with the recorded
  finite-element values, and states that no solve was executed. With Gmsh and Elmer present it also runs the two
  known-answer cases in a temporary directory. It writes nothing into the current directory and exits non-zero on a
  difference.
- `aipe.yaml` declares how to start (`quickstart`: install line, requirements, self-test, first command) and three
  `tasks`, for the AIPE-Registry task index.
- CI: the manifest is validated with AIPE-Registry v0.3.4, alone and together with AIPE-Core's manifest; a job
  builds the wheel, installs it into a clean environment and runs the declared self-test and first command from an
  empty directory without Elmer.
- `.github/workflows/release.yml`: after the tests succeed for a push to `main`, a version that has a changelog
  section and no tag yet is tagged (`v<version>`) and released with that section as notes. It never moves or
  deletes a tag. Releases no longer need hand work.

### Found while writing the self-test
- The FEM footprint resistance of the default heat sink exceeds 1-D fin theory by 0.068 K/W at h = 25 and by
  0.067 K/W at h = 80 W/m²K: the heat-spreading resistance of the base is independent of the film coefficient,
  so the *ratio* to fin theory grows with h (1.05 and 1.16). `docs/validation.md` says so now.

## History rewrite - 2026-12-09

The history of this repository was rewritten on 2026-12-09 to remove a personal file-system path from recorded
result files (`results/benchmarks.md` and the `results/*/summary.json` files): the user-name segment of that path
now reads `user`. Nothing else changed: code, numbers, commit subjects, authors and dates are the same, and the
tip differs from the old tip in 17 lines of 9 files. Every commit id changed. The tag `v0.2.0` was moved to the
equivalent rewritten commit: old `8c095c4b86af401ffaaf90324ee03cb42bc73371`, new
`6ef9a1736a16c966231c0aeafd5836a425002394`. All old and new ids are listed in
[docs/history-rewrite-2026-12-commit-map.txt](docs/history-rewrite-2026-12-commit-map.txt). The commit ids stored
inside `examples/*/results/example_summary.json` are the ids the recorded CI runs executed at and are left as
recorded; their `PROVENANCE.md` files give the new ids. Clones and forks made before that date carry the old
history.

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
