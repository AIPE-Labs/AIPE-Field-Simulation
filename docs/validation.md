# Executed benchmarks and what "verified" means

> A meshed geometry is not a completed simulation. A mesh only becomes a result once a physics
> formulation, materials, boundary conditions and sources are applied, the solver converges, the
> relevant quantities are extracted, and the discretisation error is quantified by refinement and - where
> possible - by comparison with an independent (analytic) solution. Every artifact in this repository that
> claims a number carries those steps in its `case.json` / `summary.json`.

## Executed benchmarks (Windows 11, Gmsh 4.15.2, Elmer 9.0, 2026-10-21)

All numbers below were produced by real Gmsh/ElmerGrid/ElmerSolver executions; the complete tables with all
levels are in [`results/benchmarks.md`](../results/benchmarks.md) and the per-benchmark `summary.json` files.
"Error" is the relative error of the finest level against the closed-form value; "order" is the observed
convergence order from the three levels.

| Benchmark | Quantity | Analytic | FEM (finest level) | Rel. error | Mesh levels (bulk elements) | Order |
| --- | --- | --- | --- | --- | --- | --- |
| (a) Slab, 1-D conduction with generation, T0 at x=0, convection at x=L (ElmerGrid quads) | T at convective face | 324.146341 K | 324.146341 K | 1.3e-11 % | 20 / 80 / 320 | nodally exact |
| | T_max (interior, interpolated) | 324.153629 K | 324.152058 K | 4.9e-4 % | | 2.2 |
| | Heat flow out of convective face, h(∫T dA − T∞A) | 34.1463415 W/m | 34.1463415 W/m | 1.0e-10 % | | - |
| | Heat flow through Dirichlet face (nodal loads) | 1965.85366 W/m | 1965.85366 W/m | 1.7e-10 % | | - |
| | Energy balance Σ(nodal loads) + Q_gen | 0 | 1.0e-12 (relative) | - | | - |
| (b) Coaxial conductor, 2-D magnetostatics (Gmsh triangles, Elmer MgDyn2D) | Inductance per length L' (from energy) | 2.465453e-7 H/m | 2.461438e-7 H/m | 0.163 % | 1168 / 4437 / 17228 | 1.96 |
| | B_phi at mid-gap r = 3.5 mm | 0.0571429 T | 0.0571092 T | 0.059 % | | 2.36 |
| | B_phi(r) profile RMS error (relative to max) | 0 | 0.22 % | - | | 1.6 |
| (c) Copper slab skin effect, 100 kHz, 2-D harmonic (Gmsh quads, MgDyn2DHarmonic) | Skin depth δ (analytic input) | 0.20898 mm | - | - | 125 / 250 / 500 | - |
| | Eddy loss per unit depth P' | 0.243505003 W/m | 0.243557247 W/m | 0.0215 % | | 2.00 |
| | \|J_z\| at the surface | 3.64424748e7 A/m² | 3.64424748e7 A/m² | 1.1e-10 % | | - |
| | \|J_z(x)\| profile RMS error (relative to max) | 0 | 6.8e-5 | - | | 2.0 |
| (d) 3-D rectangular fin, 1 x 50 x 40 mm, h = 25 W/m²K (Gmsh tetrahedra, HeatSolve) | Fin heat rate (Robin integral) | 4.28110165 W (1-D fin theory) | 4.28100845 W | 0.0022 % | 4291 / 15678 / 91227 | 3-D vs 1-D estimate |
| | Tip temperature | 337.18244 K | 337.15101 K | 0.0093 % | | |
| | Fin efficiency | 0.827266 | 0.827248 | 0.0022 % | | |

Consistency checks executed alongside (all passed): slab Robin flux equals nodal loads (1.5e-12); coax inner and
shell current integrals from the VTU elemental current density (6.4e-4 and 6.3e-7 relative, within the
inscribed-polygon area deficit h²/(6a²)); Elmer CalcFields energy equals the independent numpy integral of
½|∇A_z|²/μ0 over the VTU triangles (3.5e-13); skin loss from the elemental Joule heating equals the solver's
`eddy current power` (1.8e-14) and the element-averaged |J|²/(2σ) sum agrees within the quadrature tolerance;
fin convective area equals the geometric area (1.4e-12) and the VTU boundary integral equals SaveScalars (9e-12).

Notes on convergence: the slab problem has a quadratic exact solution, so linear elements are nodally exact
(errors are solver tolerance); only the interpolated interior maximum shows O(h²). The coax and skin
benchmarks show clean second-order convergence. The fin comparison is against a 1-D estimate (Biot number
6e-5): the remaining 0.002-0.009 % is the 3-D-versus-1-D difference, not discretisation error (the 3-D FEM
levels differ from each other by less than 6e-5).

Run times (this workstation, serial): slab 1.0 s, coax 1.6 s, skin 1.0 s, fin 9.6 s for all three levels each
(ElmerSolver wall time 0.1-1.2 s per level; the rest is meshing, conversion, parsing and plotting).

The DAB-relevant models (2-D transformer window, 3-D heat sink) and their executed results are documented in
[models.md](models.md).

## What each model is checked against

| Model | Analytical limit | Mesh convergence | Other executed checks | Published case | Measurement |
| --- | --- | --- | --- | --- | --- |
| Transformer window, leakage inductance | **Yes, since 0.2.0.** With the winding blocks over the full window height and μr = 1e6 the leakage field is exactly one-dimensional, so the 1-D MMF-diagram formula is the exact solution of the 2-D problem. `test_transformer_leakage_analytic_limit` requires agreement within 0.5 % on the second mesh level and an error that falls with refinement. This checks the field solution, sources and energy integral; it does **not** check the scaling by half the mean turn length. | Three levels, observed order 2.0, Richardson value reported | ampere-turn balance, Elmer energy = numpy energy, block current integral | none | none |
| Transformer window, magnetising inductance | No. Compared only with the reluctance estimate N²μ0μrA/l, which is 16 % lower for the default core; the difference is not resolved into corner and path-length effects. | Not studied (solved on the finest leakage mesh only) | Elmer energy = numpy energy | none | none |
| Transformer window, winding loss factors | The harmonic solver itself is verified by the skin-depth benchmark (c). The homogenised-block factor and the strand-level estimate have no reference: they are approximations and are labelled as such. | Not studied | block currents enforced to 1e-6 | none | none |
| Heat sink (`HeatSinkModel`) | **Yes, since 0.2.0.** With k = 2e4 W/m/K the sink is isothermal and the temperature rise must equal Q/(hA); `test_heatsink_isothermal_analytic_limit` requires 0.2 %. At aluminium conductivity every run reports the rigorous lower bound 1/(hA) and the 1-D fin-theory resistance; the FEM footprint resistance of the default sink lies 0.068 K/W above fin theory at h = 25 W/m²K and 0.067 K/W at h = 80 W/m²K (ratios 1.05 and 1.16): the excess is heat spreading in the base, which fin theory omits and which does not depend on h. The 3-D fin benchmark (d) verifies conduction with convection on the same element type. | Three levels; hotspot rise changes by 0.06 % between the two finest | energy conservation (1e-6), independent boundary integral from the VTU, footprint and convective areas against closed form | none | none |
| Heat sink from CAD (`CadHeatSinkModel`) | No direct limit; linearity in the loss is checked. | Three levels in the example | energy conservation, volumes and areas against the CAD metadata | none | none |

The film coefficient of both heat-sink models is an input. No result here says whether a given fan or coolant
flow produces that coefficient.

## Re-execution in continuous integration (Ubuntu 24.04, Elmer 26.2, Gmsh 4.15.2)

The tables above are the recorded Windows runs. Independently, every push re-executes on GitHub Actions: the
Elmer known-answer qualification (T_max = 305 K), the coarsest level of all four benchmarks and small instances
of both models with the tolerances in `tests/test_solver.py`, and the complete heat-sink example
([`examples/heatsink_to247`](../examples/heatsink_to247/README.md)) on all three mesh levels. The example
compares itself with the recorded `results/heatsink_h25` run and fails if the hotspot temperature rise differs by
more than 1 %. On a different OS, Elmer build and mesh (21983 vs 22010 tetrahedra on the coarsest level) the
difference was 7.6e-5. The example's committed outputs carry the CI run that produced them.

Since 0.2.0 the same job also runs both models at their defaults through the command line and compares every
scalar result with the recorded runs (`scripts/compare_with_recorded.py`, 1 %). In run
[46186843607](https://github.com/AIPE-Labs/AIPE-Field-Simulation/actions/runs/46186843607) (Ubuntu 24.04,
Elmer 26.2 from the ElmerCSC PPA, Gmsh 4.15.2) the transformer window reproduced the Windows / Elmer 9.0 values
to rounding error (the 2-D mesh is identical and the solver is direct), and the heat sink agreed within 1.6e-4
(the tetrahedral mesh differs slightly between platforms). The transformer run with all three levels and the
harmonic solves took 101 s on the hosted runner, the interleaved static run 12 s. This is agreement between
two executions of the same model, which guards against platform and version drift; it is not validation.

## What "verified" means here, and what it does not

- Verification = the FEM reproduces closed-form solutions with recorded relative error and observed convergence
  order; consistency checks (energy balance, current integrals, independent re-integration of the VTU data)
  guard the pipeline (mesh conversion, boundary numbering, parsers).
- It is **not** validation against measurements. No transformer or heat-sink measurement exists in this repository.
- Every physical quantity is reported in SI with units next to it; provenance fields follow
  `AIPE-Core/docs/metadata.md` (evidence kinds `analytical`/`simulation`/`assumption`, actual run timestamps,
  tool attribution `{id, version, name}`, artifacts with SHA-256, `review_status: unreviewed`).

## Reproducing the benchmarks

```bash
aipe-fieldsim benchmark all --out runs/benchmarks        # (a)-(d) above, 3 refinement levels each, ~15 s
aipe-fieldsim benchmark skin --levels 4 --param nx0=20   # override parameters (JSON values)
aipe-fieldsim report --runs runs --out results           # Markdown tables + curated JSON/PNG copies
```

Benchmarks and models write `summary.json` (parameters, analytic references, FEM values, relative errors,
convergence tables, consistency checks, timing, AIPE-Core style evidence fragments with RFC 3339 timestamps,
versioned tool attribution and hashed artifacts). `runs/` is git-ignored (hundreds of MB of VTU files);
curated copies live in `results/` (`results/benchmarks.md` is generated by `aipe-fieldsim report`).
