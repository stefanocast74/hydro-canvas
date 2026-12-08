# CheckValve

A standalone (non-return) check valve: it lets flow pass in the normal
forward direction and shuts to stop it reversing. What makes a check
valve worth modelling carefully is *how* it shuts — a valve that slams
closed hard on reversing flow can trigger a severe pressure surge
(water hammer). This node predicts that closure using the classical
**Thorley** deceleration method, and treats the valve as a simple
open/closed switch (no partially-open positions).

If you are new to check-valve transients, the "Physical model" section
below is written to be read top-to-bottom as a short introduction — you
don't need to know the theory in advance.

---

## A short introduction: three ways to model a check valve

Before the parameters, it helps to know where this model sits among the
alternatives. Broadly, a check valve can be represented in three ways,
from most detailed to simplest:

**(a) Full dynamic model — the disc's equation of motion.** The disc
(or flap, or plate) is treated as a real moving body: its position over
time is computed from the forces acting on it — fluid momentum pushing
it open, weight and/or spring pulling it shut, hydrodynamic torque,
friction, inertia. This is the most faithful picture, but it needs
construction data (disc mass, spring rate, geometry) that manufacturers
almost never publish. Rarely usable in practice for that reason.

**(b) Deceleration-threshold model (Thorley) — used by this node.** It
does *not* track the disc's motion. Instead it uses an experimental
correlation to predict the single quantity that matters for the surge:
the *reverse velocity at the instant of closure*. It captures the slam
without needing disc mass or spring data — a practical compromise
between (a) and (c). The rest of this page explains it.

**(c) Simple kinematic threshold.** The valve simply closes when the
flow velocity (or flow rate) drops below a fixed number, with no theory
about how hard the resulting slam is. This is what the **PumpSimp**
node's *combined* check valve does (see "Relation to the PumpSimp check
valve" below). Simple and robust, but it says nothing about surge
severity.

This node implements **(b)**.

---

## Why closure severity matters: reverse velocity and Joukowsky

When a pump trips (or any driving force is suddenly lost), the flow in
the line does not stop instantly — the liquid column has inertia, so it
decelerates, coasts through zero, and starts to run *backward*. A check
valve's job is to stop that backward flow. The danger is in the timing:
if the valve is still open when the reverse flow has built up to a high
speed, and *then* slams shut, it arrests a fast-moving column of water
almost instantaneously.

That sudden arrest is exactly the situation described by the **Joukowsky
equation** for water hammer:

**ΔH ≈ (a / g) · ΔV**

where *a* is the pressure-wave speed in the pipe, *g* gravity, and *ΔV*
the velocity change stopped by the closure. The key point: the bigger
the reverse velocity at the moment of slam, the bigger the *ΔV* wiped
out in an instant, and the bigger the pressure spike. A valve that shuts
gently, right as the flow reverses (reverse velocity ≈ 0), causes almost
no surge; a valve that lets the flow reverse to a high speed before
slamming shut can produce a damaging one. This reverse velocity at
closure is written **v_R** (or *Ur*) throughout this page, and keeping
it small is the whole point of choosing a good check valve.

---

## Thorley's insight: closure severity is set by how fast the flow decelerates

Thorley's experimental work (*Fluid Transients in Pipeline Systems*,
2004) established that, for a given valve type, the reverse velocity at
closure **v_R** is governed mainly by **how quickly the flow was
decelerating** as it approached reversal. Steeper deceleration → the
valve closes later into the reversal → higher v_R → bigger surge.

The relationship is captured on a single dimensionless chart per valve
family, plotting a dimensionless reverse velocity against a dimensionless
deceleration:

- **X (dimensionless deceleration)** = (dv/dt) · D / v_o²
- **Y (dimensionless reverse velocity)** = v_R / v_o

where *D* is the valve diameter and *v_o* is the steady velocity needed
to hold the valve fully open (the `u_o` field below). Each family's data
is fitted with a simple power law:

**Y = a · X^b**

The chart is monotonic and rising: read a higher deceleration on the
X-axis, get a higher reverse velocity on the Y-axis. Because *v_o* and
*D* are fixed properties of a given installed valve, a more severe
circuit simply moves the operating point further to the right along the
*same* curve — a higher v_R, and by Joukowsky a bigger surge, for the
very same valve.

### The deceleration is a property of the *circuit*, not the valve

This is worth stressing, because it is easy to assume the valve controls
its own closure. It does not. The rate at which the flow decelerates
after a trip is imposed by the **inertia of the whole system** — the
pipe lengths, the wave speed, the mass of the liquid column, the layout.
The valve *experiences* that deceleration; it does not set it. The same
valve placed in two different plants sees two different decelerations and
closes with two different severities; two identical valves in two
different circuits behave differently. That is exactly why the chart is a
property *of the valve family*, read *against the deceleration the
circuit delivers*.

![Two circuits, two decelerations, two reverse velocities at closure](checkvalve_ur_comparison.png)

*Same valve, two circuits. The gentler deceleration (blue) lets the flow
reverse only slightly before the valve closes — small v_R, mild surge.
The steeper deceleration (red) drives the flow to a much higher reverse
velocity before closure — large v_R, severe surge. The valve is
identical in both; only the circuit differs.*

### The six valve families

The six predefined families, from most slam-prone (steepest curve) to
most benign ("non-slam", flattest curve), are shown below. A swing check
with a heavy disc and a long travel closes slowly and lets the flow
reverse a lot before sealing — the worst case. A nozzle / spring-loaded
check has a short travel and a fast spring return, sealing almost at the
instant of reversal — the "non-slam" ideal.

| Family | Closing spring | `a` | `b` |
|---|---|---|---|
| Swing | — | 3.2239 | 0.7585 |
| Ball | — | 1.3892 | 0.7246 |
| Split Disc (weak) | weak | 1.1359 | 0.9122 |
| Split Disc (strong) | strong | 0.7730 | 1.2306 |
| Nozzle (weak) | weak | 0.3153 | 1.4750 |
| Nozzle (strong) | strong | 0.0969 | 1.3539 |

**What "weak" and "strong" mean.** Split Disc (dual-plate) and Nozzle
valves close with the help of a spring, and Thorley gives data for the
same valve type fitted with a weaker or a stronger spring. *(weak)* and
*(strong)* refer to that spring, not to the valve body. A stronger
spring pushes the disc onto its seat sooner, so the flow has less time
to build up a reverse velocity: for the same deceleration the
*(strong)* curve gives a lower v_R, and a milder surge, than the
*(weak)* one. If you know the valve type but not its spring, the
*(weak)* family is the conservative choice.

![The six check-valve families, Y = a·X^b, each over its measured range](checkvalve_families.png)

*The experimental points behind these curves are taken from Thorley
(2004), Fig. 3.91. Each curve is drawn only across the range of
deceleration for which experimental data exists for that family (see "Working outside the
measured range" below). You can also select **Custom** and enter your
own `a` and `b` if you have characteristic data for a specific valve
that isn't one of the six.*

### Why the valve closes only in reverse flow

In this model the valve is treated as fully open right up until the flow
reverses, and closure is only ever triggered **once the flow has gone
negative** (started to run backward). The physical reasoning: as long as
flow is still moving forward — even while decelerating — the
hydrodynamic thrust of the fluid (the same force that keeps the disc off
its seat when open) holds the disc open against its weight and spring. A
passive disc cannot be pushed shut by the fluid while the fluid is still
holding it open. Only when the flow stops and reverses does the force
change sign and let the disc complete its travel.

**Is "closes only in reverse" a law of nature, or a limit of this
model?** It is a limit of *this* model, and a deliberate one. In the
full dynamic model (a), a real disc actually begins to close *partially*
while the flow is still forward but decelerating — that early-closure
phase genuinely exists. Thorley's method does not represent it: it
assumes a fully-open disc until reversal, then predicts v_R at closure.
Importantly, this simplification errs on the *safe* side — by ignoring
the head start of early closure, it if anything slightly over-estimates
the reverse velocity reached, never under-estimates it. It is the price
paid for not needing the disc's mass and spring data.

---

## Relation to the PumpSimp check valve

This standalone CheckValve should not be confused with the *combined*
check valve built into the **PumpSimp** node. They are different models
for different jobs:

| | **PumpSimp** combined check | **CheckValve** (this node) |
|---|---|---|
| Model type | (c) simple kinematic threshold | (b) Thorley deceleration |
| Closing trigger | forward velocity drops below a fixed `Fwd vel to close` | reverse velocity reaches the Thorley-predicted v_R |
| Predicts surge severity? | No — just open/closed | Yes — that is the whole point |
| Head loss when open | None (fully transparent) | Optional `Kv_open` |
| Reopening | Yes (`ΔH to reopen`) | No — closure is permanent for the run |

The PumpSimp check exists to capture the *combined pump + check* trip
behaviour of a pumping station simply and robustly; it is not trying to
estimate slam severity. This node is the one to use when the check
valve's own closure surge is what you care about. The two are entirely
independent — modelling one has no effect on the other.

---

## Dialog parameters

**Hydraulics tab**

| Field | Meaning |
|---|---|
| `D [m]` | Valve bore diameter. Sets the cross-section A = π·D²/4 used to convert between the flow Q and the velocity v = Q/A. This velocity is what the closure logic and the Thorley normalisation both use. |
| `Kv_open [-]` | Head-loss coefficient while the valve is open: ΔH = Kv_open · v² / 2g. The default 0 means a fully transparent valve (no loss when open). Set it to a catalogue value if the open valve's own resistance matters. |
| `Elevation (m)` | Elevation of the valve node. |

**Dynamic closure tab**

| Field | Meaning |
|---|---|
| `Valve family` (dropdown) | Selects the Thorley characteristic curve: one of the six predefined families, or **Custom** to enter your own coefficients. |
| `cv_a`, `cv_b` | The two coefficients of the closure curve Y = a·X^b. For a predefined family they are filled in automatically and shown read-only; with **Custom** selected they become editable. |
| `u_o [m/s]` | The steady forward velocity that just holds the valve fully open — *v_o* in the formulas above. It normalises **both** axes of the Thorley chart, so it is required, not optional. Physically it is a property of the valve (the point at which hydrodynamic thrust balances the disc's weight/spring). |
| `decel_window [s]` | The time window used to estimate the flow's deceleration at reversal — see "How the deceleration is measured" below. Leave at 0 for the simplest behaviour (gentle closure at reversal). |

---

## How this model is implemented

This section is what you actually need to know to drive the node — the
theory above becomes a few concrete runtime choices.

### The valve is an open/closed switch, and closure is permanent

There are no intermediate disc positions: the valve is either fully open
(flow governed by `Kv_open`) or fully closed (flow forced to zero, both
connected pipes reflecting like a dead end). Once it closes during a
transient, **it stays closed for the rest of that run** — it does not
reopen. This mirrors how the reference method treats it: the Thorley
chart describes a single major closure
event, not repeated cycling. If your scenario genuinely needs the valve
to reopen (e.g. a pump restart later in the same run), model that as a
separate run starting from the reopened state.

### How the deceleration is measured (`decel_window`)

The closure trigger needs a value for the flow's deceleration dv/dt. This
is estimated as a **secant** (an average slope), not an instantaneous
derivative — an instantaneous derivative would be far too noisy in a real
transient, where reflections make the velocity wobble from step to step.
A secant over a sensible interval is both smoother and closer to the way
the Thorley chart was originally calibrated (a single characteristic
deceleration per event).

`decel_window` is that interval. At the moment the flow reverses, the
model looks back `decel_window` seconds and measures the average slope of
the velocity over that window:

**dv/dt ≈ (v_window_start − v_reverse) / decel_window**

- A **larger** `decel_window` averages over more of the deceleration
  ramp — smoother, but blurs a short sharp event.
- A **smaller** `decel_window` looks only at the moments just before
  reversal, which is usually the steepest part of the ramp — this tends
  to read a *higher* deceleration, giving a higher predicted v_R and a
  more conservative (worse-case) closure. It is a deliberate knob, not a
  bug.
- `decel_window = 0` is a special, gentle case: with no window to measure
  a deceleration, the model simply closes the valve right at reversal
  (v_R ≈ 0, minimal surge). Use it when you don't want the deceleration
  estimate to drive the result.

This corresponds to the "deceleration calculation interval" discussed
in Lang et al. (2024).

### Working outside the measured range (extrapolation)

Each family's curve Y = a·X^b is a fit to experimental data that only
covers a certain range of deceleration — up to some maximum X. Beyond
that range, the power law still produces a number, but that number is a
pure mathematical extrapolation with no experimental backing. Trusting it
blindly is dangerous: for the steep (slam-prone) families the
extrapolated curve shoots up so fast that it predicts reverse velocities
no real pipe could ever reach — which would make the valve, absurdly,
*never* close.

So the model does **not** extrapolate the curve past the measured range.
If a transient is severe enough to drive the deceleration beyond a
family's data, the predicted reverse velocity is held at the last
experimentally-supported value rather than continued upward along the
fit. The closure still happens, at a physically reachable reverse
velocity, and the run continues. (Some tools instead stop the run
entirely and ask you to pick a different valve type; this node takes the
softer route of continuing, but flags that it is working at the edge of
the data — see the closure event log.) For a **Custom** family, which has
no measured data of its own, a single global deceleration limit is used
for this purpose.

### Closure event log

When the valve closes, the event is reported (with the time, the reverse
velocity, and the deceleration that triggered it) so you can see exactly
when and why it shut, rather than having to infer it from the flow going
to zero on the plot.

---

## Physical model (summary)

Between the upstream and downstream pipe ends, the valve is solved from
the two pipe MoC characteristics together with its current state:

**Open** — a quasi-steady head loss, quadratic in the flow:

**H_up − H_dn = Rv · Q_v · |Q_v|**,  with  Rv = Kv_open / (2·g·A²)

(the transparent default Kv_open = 0 reduces this to H_up = H_dn, no
loss). At every step, while open and once the flow has reversed, the
deceleration is estimated and the Thorley curve gives the reverse-
velocity threshold v_R; if the actual reverse velocity has reached v_R,
the valve switches to closed.

**Closed** — the flow is forced to zero and the two pipes decouple, each
reflecting like a dead end (total reflection). The state is then held
closed for the remainder of the run.

---

## Assumptions

- **Binary state, no disc dynamics.** The valve is open or closed, with
  no intermediate positions and no equation of motion for the disc. The
  closure severity comes entirely from the empirical Thorley curve, not
  from disc mass/spring/inertia (which is exactly the data this method
  avoids needing).
- **Closes only on reversed flow, and only once.** Closure is triggered
  in reverse flow only, and is permanent for the run — no reopening, no
  cycling. The real early-partial-closure phase before reversal is not
  modelled; this errs on the conservative side.
- **The deceleration is the circuit's, read at reversal.** dv/dt is an
  average (secant) over `decel_window`, measured at the moment of
  reversal — it reflects the system inertia, not the valve.
- **No extrapolation beyond measured data.** Outside a family's
  experimental deceleration range the predicted reverse velocity is held
  at the last supported value rather than extrapolated; the run continues
  and flags the condition.
- **Everything is valve-referenced.** D, u_o and the velocity v = Q/A all
  refer to the valve bore. If the valve and the adjacent pipe differ in
  diameter, this is a modelling choice to be aware of (some references
  normalise on the upstream *pipe* instead).
- **Quasi-steady open loss, no cavitation.** While open, the head loss
  follows the quadratic law with no cavitation or choked-flow limit
  modelled.

## References

- Thorley, A. R. D. (2004). *Fluid Transients in Pipeline Systems*
  (2nd ed.). Professional Engineering Publishing — deceleration
  method, dimensionless axes X and Y; Fig. 3.91, source of the
  experimental points for the six valve families, including the
  weak/strong spring variants of the Split Disc and Nozzle valves.
- Lang, S., Schreuder, J., Witte, D., & Dudley, M. (2024). A Review of
  Check Valves in Unsteady Flow: Behavior, Analysis, and Design.
  *Proceedings of the ASME 2024 Pressure Vessels and Piping
  Conference*, PVP2024-122657 — theoretical background: the three
  modelling approaches (a), (b), (c) and the deceleration calculation
  interval. No curves or data are taken from this paper.

The coefficients `a` and `b` of the six predefined families are
power-law fits made for Hydro-Canvas to points digitized from Thorley
(2004), Fig. 3.91; the curves in the figure above are drawn from those
fits. Only the numerical data are used; the figure itself is not
reproduced.

See also *References* in the General Guide.
