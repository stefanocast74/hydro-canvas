# Case 5 — Partial Load Rejection and Governor Tuning

This case study reproduces a partial load rejection on a reaction
turbine under governor control, used as a validation exercise against
a benchmark problem in Wylie, E.B., & Streeter, V.L. (1993), *Fluid
Transients in Systems*, Prentice Hall, chapter 7-3.

## Layout

A single reservoir feeds the turbine through a pressurized conduit;
the turbine discharges to a downstream reservoir at a fixed tailrace
level.

Key parameters:

| Element | Parameter | Value |
|---|---|---|
| Upstream reservoir | Level | 80 m.asl |
| Downstream reservoir | Level | 0 m.asl |
| Penstock | Length | 125 m |
| Penstock | Diameter | 5.48 m |
| Penstock | Wave speed | 1250 m/s |
| Turbine | Rated flow | 114.0 m³/s |
| Turbine | Rated head | 82 m |
| Turbine | Rated speed | 200 rpm |
| Turbine | Inertia | 1,496,000 kg·m² |
| Turbine | Characteristic curves | specific speed Nq ≈ 78 |

The plant data below — reservoir levels, penstock, and turbine
ratings — is the same used for this turbine in the previous case
study; it comes from that source rather than being digitized fresh
from the book here.

The unit starts at 61.7 MW. The disturbance is a step reduction of
the generator torque equal to 20% of the rated torque, applied as a
short ramp rather than instantaneously. At the plant's rated
efficiency and flow, 20% of rated power is about 17 MW, which taken
from 61.7 MW lands close to the 44.8 MW final load reported in the
source — consistent with the source's partial load rejection from
61.7 MW to 44.8 MW.

## Modeling notes

The short conduit connecting the turbine to the downstream reservoir
is modeled with a larger diameter and no friction, to attach the
turbine to a fixed-head boundary with negligible additional loss,
rather than representing a physical pipe from the source.

The turbine's reference diameter is not known from the source; a
value of 1 m was adopted as a convention, and the turbine's unit
curves (N11, Q11, T11) were built consistent with that choice.

Unlike a full load rejection, here the wicket gate opening is not
imposed directly: it is computed from the governor's differential
equation, driven by the torque step described above. An explicit
opening-vs-time table is still present in the input file, left over
from how a full rejection is set up, but it plays no role in this
case — the governor response determines the gate opening instead.

## Governor tuning

The governor response depends on three time constants, all in
seconds — servo time Tg, dashpot reset time Tr, and temporary droop
time Td — plus the permanent droop, assumed zero here.

Tuning follows the guidance in P. Kundur, *Power System Stability and
Control*, based on two characteristic times of the plant, both also
in seconds:

- **Tw**, the water starting time of the penstock, Tw = L·V /
  (g·H) — the time needed to accelerate the water column in the
  conduit from rest to its operating velocity V under head H.
- **Tm**, the mechanical starting time of the rotating masses
  (turbine and generator), Tm = J·ω² / P — the time needed to
  accelerate them from standstill to rated speed under rated power,
  where J is the unit's inertia, ω is the rated angular speed in
  rad/s, and P is the rated power.

From these, Kundur's guidance gives:

- Tg = 0.15 – 0.2 s
- Tr = Tw·(5 − 0.5·(Tw − 1))
- Td = (Tw / Tm)·[2.3 − 0.15·(Tw − 1)]

Applying this to the plant's own Tw and Tm gives the governor
parameters used in the model: Tg = 0.15 s, Tr = 3.05 s, Td = 0.18 s,
with permanent droop set to zero.

The source's own governor uses a different model structure than this
app's, so its parameters are not directly transferable here — the
values above come from applying Kundur's tuning approach to this
plant, not from matching the source's governor parameters one for
one.

## Results

The plot below shows this model's dimensionless response — head,
speed, and gate/flow-related variables — for the partial load
rejection.

![This model's dimensionless response to partial load rejection: head, speed, gate and flow variables over time](case_5_result.png)

The reference result, Figure 7.12 from Wylie & Streeter, is shown
below for comparison, redrawn from digitized data.

![Reference dimensionless response to partial load rejection, redrawn from data digitized from Wylie and Streeter, Figure 7.12](case_5_reference.png)

The two curves match closely: the trough and subsequent peak in the
flow and gate variables occur at similar times and magnitudes, and
the head and speed variables follow the same gentle oscillation
around their steady values. Unlike the full load rejection case, no
spurious oscillation appears here.

## References

- Wylie, E. B., & Streeter, V. L. (1993). *Fluid Transients in
  Systems*. Prentice Hall.
- Kundur, P. (1994). *Power System Stability and Control*.
  McGraw-Hill.
