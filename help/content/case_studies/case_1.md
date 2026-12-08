# Case 1 — Reservoir–Pipe–Valve Water Hammer Transient

This case study reproduces a water hammer transient triggered by the
closure of a valve at the downstream end of a single pipe, used here
as a validation exercise from Nicolet, Prenat, Avellan, Sapin &
Simond (2001), *A New Tool for the Simulation of Dynamic Behaviour of
Hydroelectric Power Plants*, IAHR Symposium on Hydraulic Machinery
and Systems — the same reference used in *Case 2* for the surge tank
case, applied here to a different validation case from the same
paper.

## Layout

A single reservoir feeds a pipe that ends in a valve, discharging
into a second, fixed-level reservoir. Closing the valve generates a
pressure surge that propagates and reflects along the pipe.

![Layout of the reservoir, pipe and valve, with pipe, valve and closure-law parameters](case_1_layout.png)

Key parameters:

| Element | Parameter | Value |
|---|---|---|
| Upstream reservoir | Level | 150 m.asl |
| Downstream reservoir | Level | 0 m.asl |
| Pipe | Length | 600 m |
| Pipe | Diameter | 0.5 m |
| Pipe | Wave speed | 1200 m/s |
| Valve | Loss coefficient Ko | 476 |
| Valve | Closure law | power, exponent 0.75 |
| Valve | Closure time | 2.1 s |

## Modeling notes

The connection from the valve to the downstream reservoir is modeled
with a short, large-diameter pipe offering negligible resistance,
used only to attach the valve to a fixed-head boundary rather than to
represent a real physical pipe segment.

The friction factor shown on the layout diagram is an independent
reference value; the roughness actually used by the model is entered
as a Manning coefficient, consistent with how pipe friction is always
represented in this app — see *Pipe* for how that coefficient enters
the friction term.

## Results

The plots below compare the flow at the upstream reservoir and the
head at the valve inlet, computed here, with the corresponding curves
from Nicolet et al. (2001), redrawn from digitized data, which in turn compare their SIMSEN
software against a Method-of-Characteristics solution. Reproducing
these plots follows the same workflow as in *Case 2*: mesh, then
stabilization with an accepted steady state, then the transient run
— see *Workflow* and *Plot results*.

![Flow at the upstream reservoir over time: this model on the left, the reference paper's SIMSEN and Method-of-Characteristics curves on the right](case_1_flow_comparison.png)

![Head at the valve inlet over time: this model on the left, the reference paper's SIMSEN and Method-of-Characteristics curves on the right](case_1_head_comparison.png)

Both quantities show the same overall waveform and the same timing of
peaks and troughs as the reference curves, including the secondary
oscillation following the initial pressure surge.

The exact input parameters for this case could not be cross-checked
against the original text of Nicolet et al. (2001), since that paper
was not available; the values above come from the model built for
this comparison and the plots reproduce the comparison as supplied.

## References

- Nicolet, C., Prenat, J.-E., Avellan, F., Sapin, A., & Simond, J.-J.
  (2001). A New Tool for the Simulation of Dynamic Behaviour of
  Hydroelectric Power Plants. IAHR Symposium on Hydraulic Machinery and
  Systems.

Results attributed to SIMSEN were obtained by the authors of the cited
paper with their software. SIMSEN is a trademark of its respective
owner; Hydro-Canvas is not affiliated with it.
