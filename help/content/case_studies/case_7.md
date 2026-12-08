# Case 7 — Pump Trip with Check-Valve Closure

This case study shows a pump trip on a short pumping line protected
by a check valve on the pump discharge. The point of interest is the
check valve itself: when the pump trips, the flow decelerates,
reverses, and the check valve shuts to stop the backflow. The closure
is modelled with the Thorley deceleration method (see the CheckValve
help page). The water-hammer oscillation trapped between the closed
valve and the delivery reservoir is checked against the closed-form
pipe period 4L/a.

## Layout

A supply reservoir feeds a pump, which discharges through a check
valve into a delivery reservoir at higher elevation. Three short-to-
medium pipes connect them: a short suction line P1, a short discharge
stub P2 between the pump and the check valve, and a long delivery line
P3 from the check valve to the upper reservoir. The transient is a
pump trip: motor power is lost at t = 1 s and the pump decelerates
under hydraulic reaction alone.

![Layout of the pumping line: supply reservoir, pump, check valve node, and delivery reservoir, connected by pipes P1, P2 and P3](case_7_layout.png)

Key parameters:

| Element | Parameter | Value |
|---|---|---|
| Supply reservoir | Level | 3 m.asl |
| Delivery reservoir | Level | 90 m.asl |
| Pipes P1, P2, P3 | Diameter | 0.2027 m |
| Pipe P1 (suction) | Length | 3 m |
| Pipe P2 (pump → check) | Length | 3 m |
| Pipe P3 (check → delivery) | Length | 300 m |
| All pipes | Wave speed | 1290 m/s |
| Pump | Rated flow | 0.044 m³/s |
| Pump | Rated head | 93.13 m |
| Pump | Rated / initial speed | 1760 rpm |
| Pump | Best efficiency | 0.90 |
| Pump | Specific speed Ns | 15.7 |
| Pump | Inertia | 1.05 kg·m² |
| Pump | Trip time | 1.0 s |
| Check valve | Bore diameter D | 0.2027 m |
| Check valve | Open head-loss coeff. Kv_open | 1.0 |
| Check valve | u_o (full-open velocity) | 0.05 m/s |
| Check valve | Family | Nozzle (weak) |
| Check valve | Curve coefficients a, b | 0.3153, 1.475 |
| Check valve | Deceleration window | 0.1 s |

## Modeling notes

The pump is modelled with full four-quadrant Suter curves. Its check
valve here is **not** the pump's own combined check valve, but a
separate standalone `CheckValve` node on the discharge stub P2 — this
is the node under test. The pump's built-in check option is therefore
disabled, so that reverse flow is stopped by the standalone valve
alone.

The check valve is set to the **Nozzle (weak)** family, a comparatively
non-slam characteristic, with a low full-open velocity `u_o = 0.05
m/s`. With these settings the Thorley method predicts a gentle closure:
the valve seals at a very small reverse velocity rather than slamming
shut at a high one. This is visible in the results below, where the
valve closes at a reverse velocity of only about `Ur = 0.02 m/s`.

The two short pipes (P1, P2, each 3 m) resolve the pump and valve
boundaries with negligible added inertia; the long delivery line P3
(300 m) is what carries the water-hammer wave that develops once the
valve has shut and the flow is trapped between the closed valve and the
delivery reservoir.

Keep in mind what this model leaves out (see the CheckValve help
page): the disc is not tracked, the valve stays fully open until the
flow reverses, and the closure severity comes from an experimental
curve. A force-balance model of the disc, which can start closing
while the flow is still forward, would give a somewhat different
closure instant.

## Results

Reproducing these plots follows the usual workflow: mesh, then
stabilization with an accepted steady state, then the transient run —
see *Workflow* and *Plot results*.

### Flow through the check valve

![Flow through the check valve after pump trip](case_7_flow.png)

The flow holds steady until the trip at 1 s, decelerates as the pump
loses speed, and reaches zero at about 2 s, where the check valve
closes and holds the flow at zero for the rest of the run. The closure
is marked by the dashed line (`close Ur = 0.02`): the valve sealed at a
very low reverse velocity — the gentle, non-slam closure expected from
the Nozzle (weak) family.

### Head downstream of the check valve (delivery side, P3 inlet)

![Head just downstream of the check valve after closure](case_7_head_downstream.png)

Downstream of the valve, the closed valve and the delivery reservoir
trap the water column of P3 between them, and it oscillates as a
classic water-hammer standing wave around the reservoir's fixed level
(the flat red line), with a slow decay.

**Check against the closed-form period.** For a pipe closed at one end
and connected to a reservoir at the other, the period of the
oscillation is T = 4L/a = 4 · 300 / 1290 ≈ 0.93 s. The computed signal
shows about nine full cycles between 2 s and 10 s, i.e. a period of
roughly 0.9 s, in agreement with this value.

### Head upstream of the check valve (pump side, P2 outlet)

![Head just upstream of the check valve after closure](case_7_head_upstream.png)

Upstream of the valve, on the pump side, the picture is different: once
the valve shuts, this branch is isolated from the delivery line, and
the head decays smoothly from about 95 m toward the supply-side static
level as the trapped energy dissipates, with a burst of high-frequency
oscillation in the short stub P2 right after closure. The two head
signals (H upstream at the pump, H downstream at the check valve)
coincide almost exactly, as they should while the short stub P2
carries little loss.

## References

- Thorley, A. R. D. (2004). *Fluid Transients in Pipeline Systems*
  (2nd ed.). Professional Engineering Publishing — check valve
  deceleration method.
- Brown, R. J., & Rogers, D. C. (1980). Development of Pump
  Characteristics from Field Tests. *ASME Journal of Mechanical
  Design*, 102(4), 807–817 — pump characteristics (Ns = 15.7).
