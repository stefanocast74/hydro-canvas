# PumpSimp

Simplified pump model: unlike `Pump` (Suter curves, four-quadrant,
read from an external curve database), PumpSimp represents the
machine with a single second-order polynomial head curve H(Q),
fitted from three points you type directly into the dialog — no
curve database, no `fsolve`. It exists for cases where a full
Suter-curve pump would be overkill: quick studies, multiple pumps in
a station where only the combined-check-valve trip behaviour
matters, or simply when you don't have (or need) a real Suter-family
curve for that machine.

It couples to the adjacent pipes through the MoC characteristics
exactly like every other node type, and follows the same general
Trip/Start transient split as `Pump` — but the flow equation itself
is always solved in closed form (a quadratic), never iteratively,
and the combined check valve (see below) is a first-class part of
the model, not an afterthought.

## Dialog parameters

**Hydraulics tab**

| Field | Meaning |
|---|---|
| `Rated Flow (m³/s)` | Nominal/rated flow `Qn` — one of the three points defining the H(Q) parabola (see "The H(Q) curve" below). |
| `Rated Head (m)` | Nominal/rated head `Hn`, paired with `Qn` as the curve's design point. |
| `Shutoff Head Hmax (m)` | Head at zero flow, `H(Q=0)`. Second of the three fit points — directly sets `a0` in the parabola. |
| `Runout Flow Qmax (m³/s)` | Flow at zero head, `Q(H=0)`. Third fit point, closes the parabola on the flow side. |
| `Best Efficiency` | Peak of the *invented* `eff(Q)` parabola used only for the diagnostic torque (see "Efficiency and torque" below) — not a measured efficiency curve. |
| `Elevation (m)` | Elevation of the pump node. |

**Mechanics tab**

| Field | Meaning |
|---|---|
| `Rated Speed (rpm)` | Reference/nameplate speed, `Nn`. |
| `Init. Speed (rpm)` | Speed at the start of the run — used directly during stabilization/constant operation (`α = Init. Speed / Rated Speed`), and as the starting point of a Start ramp. |
| `Inertia J [kg·m²]` | Lumped rotating inertia, used by the rotor equation — **only during a Trip**; ignored otherwise. |
| `Windage Coeff (-)` | Coefficient `k_windage` in the disc/windage friction torque (see "Torque clamp and windage" below). Your input, not something the app derives — set to 0 to disable. |

**Transient tab**

| Field | Meaning |
|---|---|
| `Transient Type` | Free-text field, not a dropdown — type a value starting with **1** (Trip) or **2** (Start). Same convention as `Pump`. |
| `t start (s)` | Time at which the transient begins. |
| `Speed ramp (rpm/s)` | Acceleration used by the Start ramp — only used by Transient Type 2. |

**Check Valve tab**

| Field | Meaning |
|---|---|
| `Model combined check valve` (checkbox) | Enables the binary check-valve state machine (see "Combined check valve" below). Unchecked = the pump is always transparent to reverse flow, exactly like a plain node with no protection. |
| `Fwd vel to close (m/s)` | Forward-velocity threshold below which the check valve closes. Only evaluated while open — see "Closing" below. |
| `ΔH to reopen (m)` | Head-difference threshold across the check valve required to reopen it once closed — see "Reopening" below. |

## The H(Q) curve

![PumpSimp H(Q) and eff(Q) characteristic curves at rated speed, with the three fit points and the BEP marked](pumpsimp_curves.png)

*Default dialog values (Qn=0.10 m³/s, Hn=20 m, Hmax=26 m, Qmax=0.25
m³/s, η_bep=0.7). The shaded band on the H(Q) panel marks [0, Qn/2]
— the only region a "hump" (a₁ > 0) can ever occupy, see below. The
eff(Q) panel shows the invented efficiency parabola and its floor
(5% of η_bep) — not a measured curve, see "Efficiency and torque".*

The head curve is a plain second-order polynomial, evaluated at
rated speed (α = 1):

**H(Q) = a₀ + a₁·Q + a₂·Q²**

The three coefficients come from a direct fit through the three
points you provide — no other assumption about the curve's shape:

- (0, `Hmax`) → gives **a₀ = Hmax** directly
- (`Qn`, `Hn`) → rated point
- (`Qmax`, 0) → runout point

`a₁` and `a₂` follow from solving the remaining 2×2 linear system
against the last two points.

**This fit does not automatically guarantee a monotonically
decreasing curve.** If `Hmax` is too close to `Hn` relative to how
far `Qmax` is from `Qn`, the parabola can develop a local maximum
("hump") near Q = 0 instead of falling monotonically from shutoff.
The condition for a monotone curve (no hump, `a₁ ≤ 0`) is:

**Hmax / Hn ≥ (Qmax/Qn)² / ((Qmax/Qn)² − 1)**

The app does not block a non-monotone fit — when present, the hump
stays confined to the interval [0, Qn/2] and can never reach or
extend past the rated point (a direct consequence of the parabola
being symmetric about its own vertex). Use the **Plot** button in
the dialog footer to check the fit visually — it flags `a₁ > 0`
explicitly — before saving.

## Speed scaling (α) and homologous head

Away from rated speed, the curve is scaled with the standard pump
affinity/homology relation, using the dimensionless speed
**α = N / Nn**:

**H(Q, α) = a₀·α² + a₁·α·Q + a₂·Q²** (Q ≥ 0)

For **Q < 0** (reverse flow through the pump — relevant right before
the check valve closes), the quadratic term is dropped and the curve
continues as the tangent line at the origin instead:

**H(Q, α) = a₀·α² + a₁·α·Q** (Q < 0)

This is a deliberate simplification, not a physical branch of the
homologous curve — PumpSimp has no reverse-flow data (unlike the
Suter curves used by `Pump`), so the tangent is simply the least
arbitrary way to extend the curve into a region it was never really
designed to represent, valid only for the brief transient right
before the check valve shuts.

### Solving for Q — closed form, no `fsolve`

At every step, `Q` is found in closed form. Substituting the pump
curve into the two pipe characteristics gives, for Q ≥ 0, a plain
quadratic:

**a₂·Q² + (a₁·α − C_sum)·Q + (a₀·α² − HCM + HCP) = 0**

where `HCP`/`HCM` are the two pipe characteristics and `C_sum` is
the sum of their `C` coefficients — the same characteristic-equation
building blocks used by every other node type (see the Pipe help
page). The physically meaningful, non-negative root closest to the
previous step's flow is kept; if no non-negative root exists, the
solver falls back to the Q < 0 tangent-line branch instead (a plain
linear equation). No iteration and no initial guess are needed —
unlike `Pump`'s Suter curves or `Turbine`'s hill chart, both of
which require `fsolve`.

## Efficiency and torque (diagnostic only)

PumpSimp has no real efficiency curve or torque curve — only the
single `Best Efficiency` value at the rated point is known. To still
report a torque (needed by the rotor equation during a Trip, and
useful on its own for plotting), the app **invents** a parabola for
efficiency, centred on the rated point and scaled the same
homologous way as the head curve:

**eff(Q, α) = η_bep · [1 − ((Q/α − Qn)/Qn)²]**, clipped to
[5% · η_bep, η_bep]

From there, torque follows from power balance:

**P_hydraulic = ρ·g·Q·H**, **P_absorbed = P_hydraulic / eff**,
**Torque = P_absorbed / ω**, with **ω = 2π·N / 60**

**Treat Torque (and the underlying `eff(Q)`) as diagnostic, not a
real machine curve** — it exists to drive the rotor equation during
a Trip and to give a plausible-looking value to plot, not because
the pump has a known efficiency map. The **Plot** button shows this
`eff(Q)` curve alongside H(Q) precisely so the approximation stays
visible, not hidden.

### Torque clamp and windage

Two additional, purely numerical/physical corrections are applied to
the raw torque above before it is used anywhere:

- **Clamp** — away from the homologous curve's valid region (small
  α), `eff(Q,α)` can collapse toward its floor while `ω` is also
  small; the two amplifications compound and can produce
  non-physical torque spikes. Torque is clamped to **±3 · Tn**
  (`Tn` computed the classical way, `Pn / ω_n`, independent of this
  invented `eff(Q,α)`) before being used anywhere, including the
  rotor equation below.
- **Windage** — at Q = 0 (check valve closed), hydraulic power is
  exactly zero, so the raw torque above is exactly zero too — which
  would leave the rotor frozen forever at whatever speed it had when
  the check valve shut. That is not physical: a pump spinning in
  still water still loses speed to disc/windage friction. A
  speed-dependent resistive term is added on top, always opposing
  rotation:

  **T_windage = k_windage · Tn · α · |α|**

  `k_windage` is the **`Windage Coeff (-)` field** on the Mechanics
  tab — **not** a value the app decides for you. The quadratic shape
  (typical of viscous/turbulent disc friction) is a modelling
  assumption; the coefficient itself is entirely your input, sized
  for the machine you're modelling. Set it to **0 to disable
  windage entirely** (the rotor then stays frozen once the check
  valve isolates it from the flow, as it would without this term at
  all). The dialog default (0.02, roughly 2% of `Tn` at rated speed)
  is only a convenience starting point, not a recommended or
  validated value — the clamp factor (3) remains a fixed internal
  constant, but the windage coefficient is not.

## Transient types

**Type 1 — Trip**: no driving torque from `t start` onward — the
rotor decelerates under the rotating-mass equation, the same
governing equation used by `Pump`'s trip:

**J · dω/dt = −Torque**

discretized explicitly over the macro-step 2Δt, using the previous
step's torque (already clamped, and already including windage) to
update speed first, then re-solving the flow at the new speed — the
same order of operations as `Pump`.

**Type 2 — Start**: speed is fully prescribed, not computed — a
linear ramp from `Init. Speed` to `Rated Speed` at the rate given by
`Speed ramp (rpm/s)`, clamped once Rated Speed is reached. No rotor
integration happens in this mode at all.

Neither Transient Type includes any provision for a downstream valve
opening on its own during Start — if you want to model a pump
starting against a closed downstream line, add a separate `Valve`
node after the pump and give it its own opening law. PumpSimp only
models the pump and its own check valve, not whatever is downstream
of it.

## Combined check valve

An optional binary state machine (open/closed, no intermediate
positions), modelled after the classical "combined check valve and
pump" idea used in waterhammer literature — but here, unlike the
classical version, the check valve has **no head loss of its own**
when open: it is fully transparent, and only its state (whether flow
is allowed at all) matters.

**Closing**: while open, the valve closes once the forward velocity
(`Q / area` of the discharge pipe) drops below `Fwd vel to close`.
This is only evaluated while the state is `open`, and — importantly
— **only during a Trip or steady/constant operation, never during a
Start**: right at the beginning of a startup ramp, flow is still
building up from near zero, so a low forward velocity there is
completely normal and must not be mistaken for the onset of reverse
flow. Disabling this check during Start also matches how classical
references treat pump start-up: the check valve is present but not
modelled as actively slamming shut during a controlled start.

**Closed**: `Q` is forced to exactly zero for the entire step —
nothing is solved; the pump curve is simply not consulted at all
while closed.

**Reopening**: evaluated every step while closed, in both Trip and
Start alike — a restart after a Trip must still be able to push the
check back open once it builds enough head. The valve reopens once
the head immediately upstream of it exceeds the head immediately
downstream by more than `ΔH to reopen`:

- **H_upstream = H_suction + a₀·α²** — the shutoff head the pump
  would produce at Q = 0, at the current speed
- **H_downstream = H_discharge_pipe** — the discharge pipe's own
  characteristic, independent of the pump

**dH = H_upstream − H_downstream > ΔH to reopen ⟹ reopen**

Because the check valve has no head loss when open, upstream and
downstream immediately coincide again the moment it reopens, in the
same step the pump curve goes back to being solved normally.

## Assumptions

- The H(Q) curve is a single second-order polynomial at rated speed,
  scaled with the standard affinity/homology relation for α ≠ 1 —
  not a Suter-type curve, and not valid across all four operating
  quadrants the way `Pump`'s curves are.
- `eff(Q)` (and therefore Torque) is an invented parabola anchored
  only at the rated point — never a measured curve. Treat any
  Torque/efficiency plot from this node as illustrative, not as
  machine data.
- The check valve has zero head loss when open — it only ever blocks
  or allows flow, it never throttles it. If a real, lossy check
  valve matters to your study, model it as a separate `Valve` node
  instead.
- No governor, no speed-control loop: speed is either fixed
  (constant α), a prescribed ramp (Start), or free-running under
  pure inertia plus windage (Trip) — never actively regulated, same
  philosophy as `Pump`.
- A pump starting against a closed downstream line is *not* modelled
  automatically — that is the modeller's responsibility, using a
  separate `Valve` node with its own opening law (see "Transient
  types" above).
