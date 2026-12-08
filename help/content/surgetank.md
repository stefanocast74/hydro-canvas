# Surge Tank

Constant cross-section surge tank (or variable-section, via table),
with a throttle orifice at the base. Water column inertia is **not**
modelled in the current version.

## Dialog parameters

**General tab**

| Field | Meaning |
|---|---|
| `A_tank (m²)` | Tank cross section. Set to **0** to switch to a variable section — the app then reads the A(z) table from the "A(z)" tab instead of using a constant value. |
| `A_orif (m²)` | Throttle (orifice) cross section, at the base of the tank. |
| `K_in (-)` | Head-loss coefficient for flow **entering** the tank (tank filling). |
| `K_out (-)` | Head-loss coefficient for flow **leaving** the tank (tank emptying). Independent from `K_in`, so the throttle can be modelled as asymmetric. |
| `Elevation (m)` | Elevation of the throttle (referred to as *Zo* in the equations below). |
| `Compute Water Column Inertia` (checkbox) | **Not yet implemented** — reserved for a future version. Leave unchecked; enabling it currently stops the simulation with an error. |

**A(z) tab**

Elevation/area table, used only when `A_tank = 0`. Each row is a
(*z*, *A*) pair; the tank area at any level is obtained by
interpolating this table.

## Physical model

The oscillating water level *Z* inside the tank is related to the
head *H* at the base by the throttle head-loss relationship:

**Z = H − R · Qp · |Qp|**

where:

- *Qp* is the flow through the throttle (positive = entering the tank).
- *R* is the throttle resistance, computed from the dialog parameters as

  &nbsp;&nbsp;*R = K / (2 · g · A_orif²)*

  using `K_in` when the tank is filling (*Qp* > 0) and `K_out` when
  it is emptying (*Qp* < 0) — the resistance therefore switches
  automatically with the flow direction.

**Assumptions**

- No head loss between the tank connection and the adjacent pipe
  nodes (the tank head equals the pipe head at the junction).
- No overflow: the tank is modelled as having infinite height.
- Water column inertia in the throttle/riser is neglected (see the
  note on the "Compute Water Column Inertia" checkbox above).
- With a constant section, `A_tank` is used directly; with a
  variable section (`A_tank = 0`), the effective area is taken from
  the A(z) table at the current water level.
