# Case 3 — Full Load Rejection: G. M. Shrum Generating Station

This case study reproduces a full load rejection transient on a
reaction turbine, used here as a validation exercise against field
measurements and computed results reported for Unit 4 of the G. M.
Shrum Generating Station in Chaudhry, H., *Applied Hydraulic
Transients*, Table 5.2.

## Layout

An upstream reservoir feeds the turbine through a pressurized
conduit; the turbine discharges to a downstream reservoir at a fixed
tailrace level. The transient is triggered by a load rejection: the
wicket gates close following a prescribed opening-vs-time law, with
no governor action.

Key parameters:

| Element | Parameter | Value |
|---|---|---|
| Upstream reservoir | Level | 671 m.asl |
| Downstream reservoir | Level | 503.2 m.asl |
| Turbine | Rated flow | 164 m³/s |
| Turbine | Rated head | 152.4 m |
| Turbine | Rated speed | 150 rpm |
| Turbine | Runner diameter | 4.86 m |
| Turbine | Inertia | 9.27 × 10⁶ kg·m² |
| Turbine | Initial gate opening | 0.48 |
| Turbine | Gate fully closed at | about 7.5 s after rejection |

The wicket gate closure is imposed directly as an opening-vs-time
table rather than through governor dynamics — this matches the top
plot in the results below, where the modeled gate opening is fit
closely to the measured curve by construction.

## Modeling notes

The source data lists two consecutive conduit segments of the same
diameter (207 m and 78 m long, at slightly different wave speeds).
In this model they are combined into a single 285 m pipe, with the
Mesh step correcting the target wave speed to the value actually used
— see *Pipe* for how target and actual wave speed differ. The short
segment connecting the turbine to the downstream reservoir is a
large-diameter, low-friction pipe used only to attach the turbine to
a fixed-head boundary, not a physical conduit from the source data.

Governor settings reported alongside the source data (dashpot time
constant, droop, self-regulation) are not used in this case, since
the closure law is imposed directly rather than computed by a
governor model.

The turbine characteristic curves used in this model are not the
ones used to produce the source's measured and computed results —
the source does not publish them, so a generic hill chart for a
comparable turbine is used instead. This is not a like-for-like
comparison: quantities driven directly by the imposed gate opening,
such as the initial pressure surge, are largely unaffected, but
anything depending on the turbine's actual torque and flow response
away from the rated point, such as speed after the peak, can diverge
from the source purely because of the different characteristic
curves, independently of anything else in the model.

## Results

The plots below compare wicket gate opening, pressure head upstream
of the turbine, and turbine speed, against the measured and computed
curves reported in the source, redrawn from digitized data. Reproducing them follows the same
workflow as the other case studies: mesh, then stabilization with an
accepted steady state, then the transient run — see *Workflow* and
*Plot results*.

![Wicket gate opening, pressure head, and turbine speed after load rejection, comparing measured data, the source's computed curve, and this model's result](case_3_comparison.png)

Wicket gate opening and the initial pressure and speed response match
the measured and computed curves closely. From about 6 seconds after
the rejection onward, once the gates are essentially closed, the
computed pressure head here develops an oscillation not present in
the measured or source-computed curves; the source's own computed
curve also drifts somewhat from the measured one at that point, but
without this oscillation. Turbine speed tracks the measured and
computed curves well up to the peak, but afterward decreases faster
than both, ending at a noticeably lower speed by 14 seconds — a
divergence expected in part from the turbine curve difference noted
above, since torque away from the rated point depends on the
characteristic curves used, not only on the imposed gate closure.

## References

- Chaudhry, M. H. *Applied Hydraulic Transients*. Springer, Table 5.2.
