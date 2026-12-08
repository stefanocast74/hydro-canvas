# Case 4 — Full Load Rejection of a Reaction Turbine

This case study reproduces a full load rejection of a reaction
turbine without governor intervention, used as a validation exercise
against a benchmark problem in Wylie, E.B., & Streeter, V.L. (1993),
*Fluid Transients in Systems*, Prentice Hall.

## Layout

A single reservoir feeds the turbine through a pressurized conduit;
the turbine discharges to a downstream reservoir at a fixed tailrace
level. The unit is initially generating 61.7 MW when load rejection
occurs: the wicket gates close from about 60% opening to full closure
in 4.2 seconds, with no governor action.

Key parameters:

| Element | Parameter | Value |
|---|---|---|
| Upstream reservoir | Level | 80 m.asl |
| Downstream reservoir | Level | 0 m.asl |
| Turbine | Rated flow | 114.0 m³/s |
| Turbine | Rated head | 82 m |
| Turbine | Rated speed | 200 rpm |
| Turbine | Inertia | 1,496,000 kg·m² |
| Turbine | Characteristic curves | specific speed Nq ≈ 78 |
| Turbine | Initial gate opening | about 0.60 |
| Turbine | Gate fully closed at | 4.2 s |

## Modeling notes

The short conduit connecting the turbine to the downstream reservoir
is modeled with a larger diameter and no friction, rather than
reproducing the source's physical pipe there, to attach the turbine
to a fixed-head boundary with negligible additional loss — the same
simplification used in the other case studies for a short outlet
connection.

The turbine's actual reference diameter is not known from the source
data. A value of 1 m was adopted as a convention, and the turbine's
unit curves (N11, Q11, T11) were built consistent with that choice —
so the diameter here is not a physical measurement, but a modeling
convention that the rest of the turbine's characteristic curves are
scaled against.

As with the other turbine case studies, the exact characteristic
curves used to produce the reference results are not published, so a
comparable hill chart is used here instead — this affects the
transient response beyond what the imposed gate closure alone
determines, and is a likely source of the discrepancies described
below.

## Results

The plot below shows the dimensionless response of the unit — head,
speed, and gate/flow-related variables — computed here. It is
compared with the benchmark results published in Wylie & Streeter
(1993), which are not reproduced here.

![Dimensionless turbine transient variables after full load rejection, computed by Hydro-Canvas](case_4_result.png)

The gate-closure-driven variables (γ, β, βG) and the flow variable
(v) follow the reference curves closely, both in shape and in timing.
The head variable (h) tracks the reference curve's rising trend but
develops a pronounced, short-lived oscillation around 4.5–4.7 seconds
that is not present in the reference; the reference curve is smoother
throughout. The reference's β curve also dips slightly negative
before settling, a detail not reproduced here, where β flattens at
zero once the gates are closed.

## References

- Wylie, E. B., & Streeter, V. L. (1993). *Fluid Transients in
  Systems*. Prentice Hall.
