# AIPE — Field Simulation

[![Tests](https://github.com/AIPE-Labs/AIPE-Field-Simulation/actions/workflows/tests.yml/badge.svg)](https://github.com/AIPE-Labs/AIPE-Field-Simulation/actions/workflows/tests.yml)

AIPE Field Simulation is the open-source finite-element workflow of **AI for Power Engineering** and the
intended multiphysics simulation orchestrator of the AIPE ecosystem. The Python package `aipe_fieldsim`
drives Gmsh (meshing), ElmerGrid (mesh conversion) and ElmerSolver (finite elements) for the thermal,
magnetostatic and eddy-current problems of power-electronics design. Every solve is recorded as an auditable
case directory with tool versions, commands, SHA-256 hashes and AIPE-Core style evidence. Within AIPE it is
the solver-backed check on analytical estimates; results are verified against closed-form solutions, not
against measurements. It needs nothing else from AIPE: the two models below run from this repository alone.

## Features

- Separate stages for geometry and meshing, materials, physics and boundary conditions, solver execution, and
  post-processing; Gmsh + Elmer is the first backend ([architecture](docs/architecture.md))
- Locates and qualifies Gmsh, ElmerGrid and ElmerSolver and records their versions
- Renders explicit Elmer input files: materials, sources and boundary conditions are visible in `case.sif`
- Parses `SaveScalars`/`SaveLine` output and `.vtu` fields with numpy and re-integrates them as a
  consistency check
- Four analytically verifiable benchmarks (conduction slab, coaxial magnetostatics, 100 kHz skin effect,
  3-D fin) with mesh-convergence studies
- Two parametric models: a 2-D E-core transformer window (leakage and magnetising inductance) and a 3-D finned
  heat sink with any number of devices in a row, each checked against an analytical limit and by mesh refinement
- JSON in, JSON out on the command line, with `aipe-fieldsim describe` listing every parameter, unit and result
  key ([agent interface](docs/agent-interface.md))
- STEP import from AIPE-CAD-Agent: bodies are mapped by CAD product name and checked against the CAD metadata
- Every quantity in SI with units, provenance fields and `review_status: unreviewed`

## Installation

Python 3.10 or newer plus numpy. Gmsh comes from PyPI through the `mesh` extra; on Linux it also needs the
system OpenGL/X11 client libraries. Elmer FEM is a portable download on Windows and comes from the ElmerCSC
PPA on Ubuntu 20.04-24.04. Tool versions, download channels, licences and the discovery order are in
[docs/development.md](docs/development.md).

```sh
python -m pip install -e ".[mesh,plots,dev]"
aipe-fieldsim self-test                       # needs neither Gmsh nor Elmer: closed forms against the recorded FEM results
aipe-fieldsim doctor --qualify runs/qualify   # locate the tools and run known-answer Gmsh and Elmer cases
```

Without a checkout, one line installs a release:

```sh
python -m pip install "aipe-fieldsim[mesh,plots] @ git+https://github.com/AIPE-Labs/AIPE-Field-Simulation@v0.3.0"
```

On Ubuntu 22.04 or 24.04 the complete installation is (this is what CI does on a clean machine):

```sh
sudo apt-get install -y libglu1-mesa libxcursor1 libxft2 libxinerama1 libxrender1   # needed by the Gmsh wheel
sudo add-apt-repository -y ppa:elmer-csc-ubuntu/elmer-csc-ppa
sudo apt-get update && sudo apt-get install -y elmerfem-csc                          # ElmerSolver, ElmerGrid
```

## Usage

### A transformer window on its own

```sh
aipe-fieldsim describe transformer                       # every parameter with default and unit, as JSON
aipe-fieldsim transformer --out runs/transformer         # default E-core, 21:10 turns, 20 A peak, 100 kHz
aipe-fieldsim transformer --no-harmonic --levels 2 --out runs/my-window \
    --param N1=18 --param N2=9 --param I1_A=14.3 --param window_width_m=0.0121 --param window_height_m=0.0444
```

Prints one JSON object with the leakage inductance (FEM and 1-D estimate), the magnetising inductance, the
peak window flux density and the checks; `runs/my-window/summary.json` is the full record. The default run
takes about 100 s on a GitHub-hosted runner (three mesh levels plus four 100 kHz solves); with `--no-harmonic`
about 12 s.

### A heat sink on its own

```sh
aipe-fieldsim describe heatsink
aipe-fieldsim heatsink --h 25 --out runs/heatsink_h25    # two 20 W devices, natural-convection film coefficient
aipe-fieldsim heatsink --h 60 --out runs/my-sink --param fin_count=12 --param fin_height_m=0.04 \
    --param device_count=3 --param footprint_offset_m=0.015 --param 'device_powers_W=[18, 25, 18]'
```

Prints the hotspot and per-device temperatures, the thermal resistances, the analytic bounds they are checked
against and the energy balance. The film coefficient is your input; this package does not compute it.

### Everything else

```sh
aipe-fieldsim benchmark all --out runs/benchmarks        # four analytic benchmarks, three refinement levels each
pytest                                                   # unit tests; solver tests skip cleanly without Gmsh/Elmer
```

Parameters can also come from a JSON file (`--params-file`). The exit code is 0 only when the model executed
and every check passed. `runs/` is git-ignored; `results/` holds the recorded runs of October 2026 (Windows 11,
Elmer 9.0), which CI re-executes and compares on every push.

## Example

[`examples/heatsink_to247`](examples/heatsink_to247/README.md) is a complete engineering example: a finned
aluminium heat sink carrying two 20 W TO-247 devices. One command goes from engineering inputs through Gmsh
geometry and mesh and Elmer FEM on three mesh levels to verification checks, 3-D temperature figures and a
Markdown report:

```sh
python examples/heatsink_to247/run_example.py                  # needs Gmsh and Elmer
python examples/heatsink_to247/run_example.py --geometry-only  # Gmsh only
```

[`examples/dab_10kw_heatsink`](examples/dab_10kw_heatsink/README.md) applies the same chain to a real AIPE design.
It takes the 10 kW DAB primary half-bridge heat sink that AIPE-CAD-Agent produced, imports its STEP model into
Gmsh, and uses AIPE-Thermal-Design's device-loss model. The result is junction temperatures from a self-consistent
electrothermal solution (78 °C at the nominal forced-air film coefficient), plus a sweep over the cooling.

CI executes both examples on every push. The committed outputs in each example's `results/` folder name the run
that produced them.

## Project Information

- Version: 0.3.0 (`pyproject.toml`, package `aipe-fieldsim`); see the [changelog](CHANGELOG.md)
- Status: Prototype (`aipe.yaml`: `experimental` / `prototype`; package classifier
  `Development Status :: 3 - Alpha`). CI runs the unit tests on Python 3.10-3.13 and executes the solver
  tests, both models at their defaults and both examples with Gmsh 4.15.2 and Elmer 26.2 on Ubuntu 24.04.
- Developer: Fulong Li
- Organisation: Spirit Connect / AIPE Labs
- License: MIT ([LICENSE](LICENSE)) for the code in this repository. Gmsh (GPL-2.0-or-later) and Elmer FEM
  (GPL-2.0-or-later; `elmersolver` library parts LGPL-2.1) are called, not redistributed; obtain them from
  the official channels in [docs/development.md](docs/development.md) and respect their licences when
  redistributing binaries.

## Documentation

- [Installation, external tools, tests and CI](docs/development.md)
- [Architecture](docs/architecture.md): simulation stages, AIPE integration points, tool discovery, case directory
- [Benchmarks and verification](docs/validation.md), including what each model is checked against · [complete tables](results/benchmarks.md)
- [Models](docs/models.md): transformer window and heat sink · [driving them from a script or an agent](docs/agent-interface.md)
- [From a few kilowatts to over a hundred](docs/scaling.md): which assumptions hold at 3 kW and at 100 kW
- Examples: [heat sink with two TO-247 devices](examples/heatsink_to247/README.md) · [10 kW DAB heat sink from AIPE-CAD-Agent](examples/dab_10kw_heatsink/README.md)
- [Limitations](docs/limitations.md) · [OpenFOAM job specification](docs/jobs/openfoam-heatsink-cfd-job.md)
- [Capability manifest](aipe.yaml), Registry id `aipe.field-simulation`
