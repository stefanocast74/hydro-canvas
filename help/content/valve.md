# Valve

Valve with a configurable opening maneuver (stroking law) and a
characteristic head-loss curve. Head loss depends on both the valve
size and flow coefficient, and the current opening y(t).

## Dialog parameters

**Hydraulics tab**

| Field | Meaning |
|---|---|
| `Valve type` (dropdown) | Picks a valve from the built-in database (see "Valve type database" below) and fills `Cv_poly` with its coefficients; the field then becomes read-only. **Custom** makes `Cv_poly` editable again (it keeps the values of the preset just left), or can be left empty to use the `Kv` model. The choice is not stored in the project: when the dialog opens, the type is recognized from the `Cv_poly` coefficients. |
| `Kv` | Head-loss coefficient at full opening (y = 1): ΔH = Kv · V² / 2g, V being the mean velocity through the valve bore. Used only when `Cv_poly` is empty. |
| `Cv_poly` | Polynomial flow coefficient as a function of opening: Cv(y) = a₁·y + a₂·y² + … Enter the coefficients separated by commas, starting from the coefficient of y (the constant term is always zero — a closed valve has zero flow capacity). Example: `2.5, 1.0` means Cv(y) = 2.5·y + 1.0·y². If this field is filled in, it takes priority over `Kv`. |
| `D [m]` | Valve bore diameter. Defines the cross section A₀ = π·D²/4 used to convert between flow Q and velocity V. Required for both the Kv and Cv_poly models. |
| `Elevation (m)` | Elevation of the valve node. |

## Valve type database

Eight typical valves are available as `Cv_poly` presets. Each is a
degree-5 polynomial Cv(y) = a₁·y + … + a₅·y⁵ fitted to the head-loss
coefficients K(y) published by Thorley (2004), converted with
Cv = 1/√K. The constant term is zero, so Cv(0) = 0 (closed valve).

| Valve type | Source | Opening y | Notes |
|---|---|---|---|
| Gate valve, circular | Thorley, Fig. 3.72 | % of travel | |
| Sluice gate, square | Thorley, Fig. 3.72 | % of travel | |
| Butterfly A | Thorley, Fig. 3.74 | θ/90° | Source curve extrapolated below ~13° |
| Butterfly B | Thorley, Fig. 3.74 | θ/90° | Source curve extrapolated below ~14° |
| Butterfly C | Thorley, Fig. 3.74 | θ/90° | Source curve extrapolated below ~16.5° |
| Ball valve, full bore | Thorley, Fig. 3.78 | θ/90° | Source data end at ~88° (K = 0.1): Cv near full opening is extrapolated |
| Diaphragm, weir type | Thorley, Fig. 3.80 | % of travel | |
| Diaphragm, straight-through | Thorley, Fig. 3.80 | % of travel | |

![Valve type database: Cv(y) and K(y)](valve_presets.png)

How to use the presets:

- **Reference area.** In the source, K refers to the velocity in the
  pipe. Set `D [m]` equal to the pipe diameter.
- **Opening.** For butterfly and ball valves y is the disc/ball
  rotation divided by 90°: the stroking law y(t) must be given as that
  fraction.
- **Accuracy.** Above 20% opening the polynomials reproduce the
  published K within about 3–11% (ball valve: up to 85°). Near closure
  the relative error on K is larger (up to ~35% at the first data
  point), where Cv is very small. Between y = 0 and the first published
  point the curve is an assumption (Cv → 0), not data.
- These are *typical* curves. When the manufacturer's data for the
  actual valve are available, enter them as **Custom**.

**Stroking Law tab**

| Field | Meaning |
|---|---|
| `Stroking Law` (dropdown) | Shape of the opening maneuver y(t): **linear**, **power**, **sigmoid**, or **table** (arbitrary maneuver, see "y(t)" tab below). |
| `Exponent N [-]` | Exponent of the valve's own head-loss characteristic at partial opening: **K(y) = Kv / yᴺ**. This is a property of the valve type itself, **not** of the maneuver — it applies regardless of which stroking law is selected. Used only in the Kv model; in the Cv_poly model the opening dependence is fully described by the polynomial. |
| `T_start [s]` | Time at which the maneuver begins. |
| `T_stroke [s]` | Duration of the maneuver. |
| `y(to) [-]` | Valve opening before/at the start of the maneuver (0 = closed, 1 = fully open). |
| `y(t1) [-]` | Valve opening at the end of the maneuver. |
| `Exponent M [-]` | Shape parameter for the **power** and **sigmoid** maneuvers — see formula below the table. Not used by **linear** or **table**. |

Let τ = (t − T_start) / T_stroke ∈ [0, 1] be the normalized maneuver
time, and *s* the normalized progress (0 → 1). Depending on the
selected law:

- **power**: s = τᴹ (M defaults to 1 → linear ramp)
- **sigmoid**: s = 1 / (1 + e^(−M·(τ − 0.5))) — an S-shaped curve
  (the "logistic function", the same shape that gives this law its
  name) — rescaled so that s(0) = 0
  and s(1) = 1 exactly (M defaults to 10; a higher M gives a
  steeper, more abrupt transition)

The opening is then y(t) = y(to) + (y(t1) − y(to)) · s.

The three predefined shapes (linear / power / sigmoid) compared on
the same normalized opening axis:

![Valve stroking laws](valvestroke.png)

**y(t) tab**

Arbitrary (*t*, *y*) table, used only when `Stroking Law = table`.
The opening at any simulation time is obtained by interpolating this
table.

## Physical model

The valve is modelled as a local, quasi-steady head loss between the
upstream and downstream pipe ends:

**H_up − H_dn = Rv(y) · Qv · |Qv|**

where *Qv* is the flow through the valve and *Rv(y)* is the effective
resistance at the current opening *y*. Two models are available,
selected automatically based on whether `Cv_poly` is filled in:

**Kv model** (default, `Cv_poly` empty):

*Rv(y) = Kv / (2 · g · A₀² · yᴺ)*, with *A₀ = π·D²/4*

The resistance grows as the valve closes (y → 0), following the
`Exponent N` characteristic.

**Cv_poly model** (`Cv_poly` filled in):

The flow coefficient at the current opening is evaluated from the
polynomial:

*Cv(y) = a₁·y + a₂·y² + …*

From the definition *Qv = A₀ · Cv(y) · √(2 · g · ΔH)*, the
equivalent resistance is:

*Rv(y) = 1 / (2 · g · A₀² · Cv(y)²)*, with *A₀ = π·D²/4*

which is the Kv model with an equivalent loss coefficient
*K(y) = 1/Cv(y)²* (the value saved as `k` in the results). The
reference area is the one defined by `D [m]` in both models. In this
model `Kv` and `Exponent N` are ignored — the full opening dependence
is captured by the polynomial.

**Assumptions**

- The valve has no dynamics of its own: y(t) is a prescribed input,
  not computed from forces/torques.
- The head-loss law is quadratic in Qv and symmetric in sign — the
  same relationship also governs backflow (Qv < 0) through the
  valve.
- No cavitation or choked-flow limit is modelled — ΔH follows the
  quadratic law at any opening down to full closure.
- The opening y is never allowed to reach exactly zero: it is
  floored at 1e-6 to avoid singularities. In the Cv_poly model,
  Cv(y) is additionally floored at 1e-8. In practice a "fully
  closed" valve has a very large but finite resistance rather than
  an infinite one.

## References

- Thorley, A. R. D. (2004). *Fluid Transients in Pipeline Systems: A
  Guide to the Control and Suppression of Fluid Transients in Liquids
  in Closed Conduits*, 2nd ed. London: Professional Engineering
  Publishing. ISBN 978-1-86058-405-3. Figs. 3.72 (gate and sluice
  valves), 3.74 (butterfly valves), 3.78 (ball valves), 3.80 (diaphragm
  valves).
