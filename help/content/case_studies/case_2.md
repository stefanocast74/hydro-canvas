# Case 2 — Mass Oscillation in a Surge Tank

This case study reproduces a mass oscillation transient in a surge
tank, used here as a validation exercise against a case originally
presented in Nicolet, Prenat, Avellan, Sapin & Simond (2001), *A New
Tool for the Simulation of Dynamic Behaviour of Hydroelectric Power
Plants*, IAHR Symposium on Hydraulic Machinery and Systems, while
introducing the simulation software SIMSEN.

## Layout

An upstream and a downstream reservoir, with a static head difference
of 700 m, are connected by a pressurized power tunnel, a surge tank,
a penstock, and a throttling valve at the downstream end. The valve
closes following a power-law stroking law and triggers the transient.

![Layout of the power tunnel, surge tank, penstock and throttle valve, with pipe and valve parameters](case_2_layout.png)

Key parameters:

| Element | Parameter | Value |
|---|---|---|
| Power tunnel | Length | 5000 m |
| Power tunnel | Diameter | 3.57 m |
| Power tunnel | Wave speed | 1100 m/s |
| Penstock | Length | 1100 m |
| Penstock | Diameter | 2.52 m |
| Penstock | Wave speed | 1100 m/s |
| Surge tank | Cross-sectional area | 38.48 m² |
| Surge tank | Throttle | none |
| Throttle valve | Loss coefficient K | 368 |
| Throttle valve | Closure law | power, exponent 0.75 |
| Throttle valve | Closure time | 2.1 s |
| Upstream reservoir | Level | 700 m.asl |
| Downstream reservoir | Level | 0 m.asl |

The surge tank is not equipped with a throttling device: in the model
this is represented by setting the orifice area equal to the tank
area and both inlet/outlet loss coefficients to zero, rather than by
a restrictive orifice.

## Modeling notes

The reference case includes a second valve at the head of the
penstock that stays fully open for the whole transient and does not
affect the result; it is omitted here for simplicity. Two short
connector pipes present in the reference geometry (about 22 m each)
are likewise not modeled as separate pipe elements: the surge tank
sits directly at the tunnel/penstock junction, and the connection
from the throttle valve to the downstream reservoir uses a short,
essentially frictionless pipe. Given their length relative to the
5000 m tunnel and 1100 m penstock, the effect of these simplifications
on the transient is expected to be negligible.

## Results

The plots below show the surge tank water level and the flow entering
or leaving the tank through the throttle, obtained from a Transient
run following the workflow described in *Workflow* (mesh, then
stabilization with an accepted steady state, then the transient run).
See *Plot results* for how to reproduce these plots.

![Surge tank water level over time, rising from about 699 m to a peak of about 734 m near 70 seconds, then declining](case_2_level.png)

![Flow through the surge tank throttle over time, oscillating with a slowly varying envelope](case_2_flow.png)

The level rises by about 35 m above the initial value, reaching its
peak roughly a quarter-period into the transient. Both figures are
consistent with the closed-form estimates for surge amplitude and
oscillation period obtained from the tunnel length, tunnel
cross-section, and surge tank area, and with the corresponding results
reported in Nicolet et al. (2001), cited above.

## References

- Nicolet, C., Prenat, J.-E., Avellan, F., Sapin, A., & Simond, J.-J.
  (2001). A New Tool for the Simulation of Dynamic Behaviour of
  Hydroelectric Power Plants. IAHR Symposium on Hydraulic Machinery and
  Systems.

Results attributed to SIMSEN were obtained by the authors of the cited
paper with their software. SIMSEN is a trademark of its respective
owner; Hydro-Canvas is not affiliated with it.
