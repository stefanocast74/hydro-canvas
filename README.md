# Hydro-Canvas

**Hydro-Canvas** is a desktop application for the numerical simulation of
hydraulic transients — water hammer and mass oscillation — in pipe networks,
based on the Method of Characteristics (MOC).

The network is drawn on a canvas: place nodes, connect them with pipes,
set their properties, then mesh, compute the steady state and run the
transient. Results are shown as time series and as hydraulic grade line
(HGL) envelopes.

## Components

- **Reservoirs and storage:** water tank, surge tank (constant or variable
  cross-section, throttle orifice, optional water-column inertia), air vessel
- **Valves:** control valve with stroking laws (linear, power, sigmoid,
  table) and Cv presets, check valve (dynamic closure characteristic),
  pressure relief valve
- **Machines:** centrifugal pump (Suter curves), simplified pump (parabolic
  H(Q) with optional check valve), Francis turbine with governor
- **Junctions** with external inflow/outflow

The built-in manual (*Help → Manual*) describes every component and
includes seven worked case studies.

## Download (Windows)

A ready-to-run Windows build is attached to each
[release](https://github.com/stefanocast74/hydro-canvas/releases).
Unzip it into a user folder (e.g. `Documents\Hydro-Canvas`) and run
`Hydro-Canvas.exe`. No installation and no Python are required.

## Running from source

Requires Python 3.10 or later.

```
pip install -r requirements.txt
python hydraulic_canvas.py
```

## Reporting problems

Bug reports and feature requests are welcome on the
[Issues](https://github.com/stefanocast74/hydro-canvas/issues) page.

## Disclaimer

Hydro-Canvas is provided "as is", without warranty of any kind (see the
license). Simulation results must be checked by a qualified engineer: they
are not a substitute for professional judgement or for verification
against applicable standards and codes.

## License

Copyright © 2026 Stefano Castagnoli.
Released under the [MIT License](LICENSE).
Third-party components and their licenses are listed in
[THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).
