# From a few kilowatts to over a hundred: what the models assume

The two models were written for the 10 kW, 100 kHz dual-active-bridge example. Every dimension, material
property, current, frequency and loss is a parameter, and since version 0.2.0 the default mesh sizes follow the
geometry. What does not scale is the *construction* each model assumes. This page lists those assumptions and
what happens at 3 kW and at 100 kW. Nothing on this page has been compared with a measurement.

Only the geometry of the 3 kW-class and 100 kW-class cases below is exercised by tests (`tests/test_models_interface.py`
builds and classifies them in Gmsh); they have not been solved, and no result for them is claimed.

## Transformer window (`TransformerWindowModel`)

| Assumption | Fine at 10 kW | At about 3 kW | At about 100 kW |
| --- | --- | --- | --- |
| E-type shell core cut through the centre leg; windings concentric on the centre leg, side by side across the window width | E, ETD, PQ with wound litz | holds for wound parts; **planar transformers do not fit**: PCB or stamped layers are stacked along the window height, so the leakage field runs the other way | holds for shell-type cores; **core-type (UU, cut C-cores with a winding on each leg) is not represented** |
| 2-D planar slice; energies scaled by half the mean turn length (leakage) and by the core depth (magnetising) | error from end turns not quantified | round centre legs (ETD, PQ, RM) would be better served by an axisymmetric model | large insulation distances and long end turns make the 3-D part of the leakage larger; not quantified |
| Each winding is a rectangle of uniform current density | litz | litz, or a few solid turns (not resolved individually) | **foil, copper tube and busbar windings are not uniform**: their leakage and loss depend on the turn-level current distribution |
| Core is linear with constant relative permeability; no air gap | ferrite, ungapped DAB transformer | same; **no gapped parts** (inductors, flyback, integrated magnetising inductance) | nanocrystalline and amorphous cores are a parameter change (μr); saturation and core loss are still not modelled |
| Winding loss: analytical strand-level proximity estimate, valid for strand diameter well below the skin depth | 0.1 mm strands at 100 kHz (δ = 0.21 mm) | same, higher frequencies need thinner strands (at 500 kHz δ = 0.09 mm) | at 5-20 kHz with foil or solid conductors the estimate does not apply; the homogenised-block factor is an indicator only |
| Two windings, one primary block and one secondary block, or P/2-S-P/2 | yes | yes | multi-section and multi-winding arrangements are not available |

What is cheap to change is done: full-height winding blocks no longer break the meshing, layout errors say what
does not fit, and mesh sizes follow the winding build.

## Heat sink (`HeatSinkModel`)

| Assumption | Fine at 10 kW | At about 3 kW | At about 100 kW |
| --- | --- | --- | --- |
| Extruded plate-fin sink, uniform film coefficient *h* supplied by the caller | forced air, *h* from a correlation | natural convection or a small fan; radiation, which matters in natural convection, is not modelled | forced air on large sinks: *h* varies strongly along the flow and the air heats up, so a single *h* is optimistic; **liquid cooling**: use `fin_count = 0` with *h* of the cold plate on the top face, which ignores the channel layout and the coolant temperature rise |
| Devices are rectangles of uniform heat flux on the flat side; no package, thermal interface or insulation layer | TO-247 through an insulating pad (the pad is in `CadHeatSinkModel`, not here) | surface-mount devices cooled through the board or from the top: **the board and its vias are not modelled** | power modules: baseplate size is a parameter, **die-level spreading inside the module is not modelled**; use the module's own junction-to-case resistance |
| Devices in one row, equal pitch, same footprint (`device_count`, individual losses with `device_powers_W`) | two devices | one or two | several modules in a row; two rows or mixed sizes need the CAD route |
| Steady state, constant conductivity | yes | yes | no thermal transient (overload, fault) |

`CadHeatSinkModel` takes the geometry from a STEP file instead and therefore does not share the layout limits,
but it expects the body naming of AIPE-CAD-Agent (`body`, `<device>.pad`, `<device>.tab`).

## Proposals, in the order they would widen the range

1. **Axisymmetric transformer window** (Elmer `Axi Symmetric`) for round centre legs: removes the mean-turn-length
   scaling for ETD, PQ and RM cores and for the pot-like region of planar cores. Small change to the existing model.
2. **Winding described as a list of rectangles with turns and current**, instead of the two fixed arrangements:
   covers planar stacks (layers along the height), multi-section interleaving and windings on both legs.
3. **Centre-leg air gap** as a parameter: inductors and gapped transformers; gives an analytic limit for the
   magnetising inductance, which today is only compared with a reluctance estimate.
4. **Individually resolved turns with Elmer's circuit coupling** for foil and solid conductors: the only way to a
   loss number at 100 kW; the homogenised block should then be removed.
5. **Film coefficient and coolant temperature as functions of position** on the heat sink, fed from a duct
   correlation (AIPE-Thermal-Design) before any CFD.
6. **Heat-sink sources as a list of rectangles** with position, size and loss, plus an optional interface layer.
7. CFD (the OpenFOAM job in [jobs/openfoam-heatsink-cfd-job.md](jobs/openfoam-heatsink-cfd-job.md)) remains unexecuted.
