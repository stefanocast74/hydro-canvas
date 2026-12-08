# Pump

Centrifugal pump, represented through dimensionless Suter curves
(covering all four operating quadrants, not just normal pumping)
and coupled to the adjacent pipes through the MoC characteristics,
same as the other node types. Unlike the Turbine, there is no
governor here: speed is either a fixed value, an externally
prescribed ramp, or left to run freely under pure rotational inertia
after a trip — never actively regulated.

## Dialog parameters

**Hydraulics tab**

| Field | Meaning |
|---|---|
| `Rated Flow (m³/s)` | Reference flow `Qn`, used to make flow dimensionless (`v = Q/Qn`) in the Suter-curve equations. |
| `Rated Head (m)` | Reference head `Hn`. |
| `Best Efficiency` | Used only to size the reference power/torque (`Pn`, `Tn`) — same role as `Efficiency` on the Turbine, no effect on the transient hydraulics themselves. |
| `Specific speed Ns` | Selects which Suter curve family is read from the curve database — see "Specific speed" below. Typed directly by you, **not** recomputed automatically from Rated Flow/Head/Speed if you change them later. |
| `Elevation (m)` | Elevation of the pump node. |

**Mechanics tab**

| Field | Meaning |
|---|---|
| `Rated Speed (rpm)` | Reference/nameplate speed, `Nn`. |
| `Init. Speed (rpm)` | Speed at the start of the run — used directly (steady operation) and as the starting point of the startup ramp. |
| `Inertia J [kg·m²]` | Lumped rotating inertia (pump + motor), used in the rotating-mass equation during a trip. |

**Transient tab**

| Field | Meaning |
|---|---|
| `Transient Type` | Free-text field, not a dropdown — type a value starting with **1** (trip / loss of drive) or **2** (startup ramp). See "Transient types" below. |
| `t start (s)` | Time at which the transient begins. |
| `Speed ramp (rpm/s)` | Acceleration used by the startup ramp — only used by Transient Type 2. |

## Specific speed

The general definition of specific speed (metric convention, `N` in
rpm, `Q` in m³/s, `H` in m):

**Ns = N · √Q / H^(3/4)**

evaluated at the pump's best-efficiency point. This value is what
selects which pair of characteristic curves gets read from the
curve database (see below) — make sure the convention you compute
`Ns` with matches the one used to build that database; specific
speed is defined with several different unit conventions across the
industry, and mixing them silently picks the wrong curve family.

## The Suter-curve database (pumpcurves.xlsx)

Unlike the Turbine's hill chart (one `.xlsx` file per node, chosen
per project), the pump curves come from a single, fixed-name file,
**pumpcurves.xlsx**, shared by every Pump node. It contains two
worksheets, `WH` and `WB` — these are what get called F_H(θ) and
F_T(θ) later in this page — structured as:

- **columns** — a discrete set of `Ns` values (the different
 specific-speed curve families available).
- **rows** — 89 values, corresponding position-by-position to the
 fixed internal angle grid θ = 0 → 2π (no explicit θ column is
 read; row order alone defines it).

At runtime, the app takes the pump's `Specific speed Ns` and finds
the two nearest `Ns` columns in the file, linearly interpolating
between them (or using the nearest one directly if `Ns` falls
outside the file's range). The result is one F_H(θ) and one F_T(θ)
curve, cached for the whole run.

Every column in the database comes from a published source: Brown &
Rogers (1980), Wylie & Streeter (1993) or Thorley (2004). The table
below gives the source of each column. See "References" at the end of
this page.

**Interpolating between two adjacent curves is supported, but not
recommended.** The curve families in this database typically come
from different sources/machines, not from a single consistent
sweep of specific speeds — two neighbouring columns can behave
quite differently in shape, not just in a smoothly-varying
parameter. A linear blend between them does not necessarily
represent any real pump. Whenever possible, set `Specific speed Ns`
to a value that actually exists as a column in `pumpcurves.xlsx`,
rather than a value that falls between two of them.

The `Ns` values currently available in `pumpcurves.xlsx` (same 18
columns on both the `WH` and `WB` sheets). The same list, with the
same references, is in the `Sources` sheet of the file.

| Ns (SI) | Label in the source | Reference | Notes |
|---|---|---|---|
| 15.7 | Ns 810 (US) | Brown & Rogers (1980), App. 1 | Field tests (Southern Nevada). Published only for θ ≈ 50°–225°; outside that range the curve is an extension, not measured data. |
| 20.5 | Ns 1060 (US) | Brown & Rogers (1980), App. 1 | Set by Kittredge. Labelled 29.1 in earlier versions. |
| 22.1 | Ns 1140 (US) | Brown & Rogers (1980), App. 1 | Manufacturer's data. |
| 34.9 | Ns 1800 (US) | Wylie & Streeter (1993), Fig. 6-2 | Same pump as Brown & Rogers' Hollander 1270 and Thorley's Kn 0.46. |
| 37.4 | Ns 1935 (US) | Brown & Rogers (1980), App. 1 | Set by Kittredge. |
| 41.8 | Kn 0.79 | Thorley (2004), Fig. 3.43 | |
| 64.0 | Kn 1.21 | Thorley (2004), Fig. 3.43 | |
| 72.0 | Kn 1.36 | Thorley (2004), Fig. 3.43 | Labelled 71.9 in earlier versions. |
| 76.2 | Kn 1.44 | Thorley (2004), Fig. 3.43 | Labelled 76.1 in earlier versions. |
| 85.2 | Kn 1.61 | Thorley (2004), Fig. 3.43 | Same pump as Brown & Rogers' Ns 4400 (US), manufacturer's data. Labelled 85.1 in earlier versions. |
| 96.9 | Kn 1.83 | Thorley (2004), Fig. 3.43 | Labelled 97.0 in earlier versions. |
| 100.6 | Kn 1.90 | Thorley (2004), Fig. 3.44 | |
| 122.8 | Kn 2.32 | Thorley (2004), Fig. 3.44 | |
| 131.3 | Kn 2.48 | Thorley (2004), Fig. 3.44 | |
| 134.4 | Kn 2.54 | Thorley (2004), Fig. 3.44 | |
| 147.0 | Ns 7600 (US) | Wylie & Streeter (1993), Fig. 6-2 | Same pump as Brown & Rogers' Hollander 7600 and Thorley's Kn 2.74. |
| 169.4 | Kn 3.20 | Thorley (2004), Fig. 3.44 | |
| 261.0 | Ns 13,500 (US) | Wylie & Streeter (1993), Fig. 6-2 | Same pump as Brown & Rogers' Hollander 13,500 and Thorley's Kn 4.94. |

How the source labels were converted to the SI `Ns` used here:

- **US units** (N in rpm, Q in US gpm, H in ft):
  Ns(SI) = Ns(US) / 51.64.
- **Thorley's shape number** Kn = ω·√Q / (g·H)^(3/4), with ω in rad/s:
  Ns(SI) = (60/2π) · 9.81^(3/4) · Kn = 52.93 · Kn.

Thorley tabulates the curves in a different form, so his data were
converted before being added. His angle is measured as tan⁻¹(α/q)
(θ here = 270° − θ Thorley), his functions are the square root of the
ones used here (F = W·|W|), and his tables use 5° steps, resampled
linearly onto the 89-point grid. At the rated point the exact value
1/√2 replaces the printed 0.71, so that F_H = F_T = 0.5 at θ = 225°.
Of the 14 pumps in Thorley's tables, the three that are already in
the database from Wylie & Streeter (Kn 0.46, 2.74 and 4.94) were not
added a second time.

The transcription of Thorley's tables and the script that builds
`pumpcurves.xlsx` are in the `tools` folder.

Columns removed in the November 2026 revision, because no published
source could be found for them: 20.0, 32.9, 105.0, 209.3 and 261.6.
Column 25.0 was also removed: it was a copy of the Ns 34.9 column with
a few values transcribed wrongly.

## Dimensionless characteristic curves

The whole four-quadrant behaviour (pumping, energy dissipation,
turbine action, reverse-speed dissipation) is captured with four
dimensionless variables and two characteristic functions:

![Suter curves for three specific speeds, head function and torque function against the angle, with the four operating zones](pump_suter_curves_zones.png)

*Each coloured curve is one specific speed `Ns`; the pump's own `Ns`
picks (by interpolation) the equivalent curve from `pumpcurves.xlsx`.
The lower panel marks out the four zones by the sign of flow and
speed: normal pumping, energy dissipation, turbine operation, and
dissipation under reverse speed — the same single curve covers all
of them, which is the point of using the Suter formulation instead
of a normal pump curve valid only near the rated point.*

![Definitions of dimensionless flow, head, speed and torque, the angle theta, and the two characteristic functions F_H and F_T](pump_suter_curves_equations.png)

*This is the notation used from here on. Note that the two `.xlsx`
worksheets themselves are named `WH` and `WB`, not `F_H` and `F_T` —
keep that in mind when you open the file directly.*

At every step, the app solves for the dimensionless flow that
satisfies, simultaneously: the MoC characteristics of the two
adjacent pipes, and the pump's own head curve at the current
operating angle:

**Hp_characteristics(φ) = Hn · F_H(θ) · (α² + φ²)**, with
θ = π + atan2(φ, α)

Once solved, torque follows directly from the same angle, without a
second solve:

**T = Tn · F_T(θ) · (α² + φ²)**

## Rotating-mass equation (trip only)

Used only during Transient Type 1 (see below). With no driving
torque left once the pump has tripped, the rotor decelerates purely
under its own hydraulic torque and inertia:

**J · dω/dt = −T_hydraulic**

discretized with an explicit Euler step over the macro-step 2Δt,
using the previous step's angle and torque to update speed first,
then re-solving the flow at the new speed:

**α_new = α_old − (60 · Tn · 2Δt)/(2π · J · Nn) · (α_old² + φ_old²) · F_T(θ_old)**

## Transient types

**Type 1 — trip (loss of drive)**: models the motor/drive
disconnecting at `t start`. From then on there is no more driving
torque, and speed is **not** prescribed — it is computed every step
from the rotating-mass equation above, decelerating (or, if the flow
reverses enough, running backward) purely under the combination of
inertia and whatever hydraulic torque the Suter curve gives at the
current operating point. This is the pump-side equivalent of the
Turbine's "Shutdown" full load rejection.

**Type 2 — startup ramp**: speed is fully prescribed, not computed —
a linear ramp from `Init. Speed` to `Rated Speed` at the rate given
by `Speed ramp (rpm/s)`, clamped once Rated Speed is reached. No
rotating-mass integration happens in this mode at all; `alpha(t)` is
a known input to the flow-solving equation at every step, not an
unknown.

## Assumptions

- A single lumped inertia `J` represents the whole rotating train
 (pump + motor), same simplification as the Turbine.
- No governor or speed-control loop exists for the Pump: speed is
 either fixed, externally ramped, or free-running under pure
 inertia — never actively corrected toward a target.
- The curve database interpolates only between the discrete `Ns`
 columns present in `pumpcurves.xlsx`; the θ grid itself (89 points,
 0 to 2π) is fixed and assumed to already match every column in the
 file — there is no runtime check or re-interpolation onto a
 different θ grid.
- `Specific speed Ns` is entered by hand and is not kept in sync
 automatically if you later change Rated Flow, Rated Head, or
 Rated Speed.

## References

- Brown, R. J., & Rogers, D. C. (1980). Development of Pump
  Characteristics from Field Tests. *ASME Journal of Mechanical
  Design*, 102(4), 807–817. doi:10.1115/1.3254826 — Appendix 1,
  source of the Ns 15.7, 20.5, 22.1 and 37.4 columns (numerical data
  only).
- Wylie, E. B., & Streeter, V. L. (1993). *Fluid Transients in
  Systems*. Prentice Hall — Suter representation of the pump
  characteristics and the pump boundary condition; Fig. 6-2, source
  of the Ns 34.9, 147 and 261 columns (Ns = 1800, 7600 and 13,500 in
  US units, tabulated at intervals of π/44).
- Thorley, A. R. D. (2004). *Fluid Transients in Pipeline Systems*
  (2nd ed.). Professional Engineering Publishing — Figs. 3.43 and
  3.44, tabulated four-quadrant data for 14 pumps with shape numbers
  from 0.46 to 4.94 (collected by Thorley & Chaudhry, 1996); source of
  the Ns 41.8, 64.0, 72.0, 76.2, 85.2, 96.9, 100.6, 122.8, 131.3, 134.4
  and 169.4 columns (numerical data only).

See also *References* in the General Guide.
