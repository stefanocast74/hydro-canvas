# References

This page lists the published works that Hydro-Canvas relies on, and
what each one is used for. The component help pages and the case
studies cite the same works where they are used.

Hydro-Canvas is an independent program. It is not affiliated with,
or endorsed by, the authors or publishers listed below, nor by the
developers of any other software named in these pages. Product names
are trademarks of their respective owners.

## Data used by the program

**Brown, R. J., & Rogers, D. C. (1980).** Development of Pump
Characteristics from Field Tests. *ASME Journal of Mechanical Design*,
102(4), 807–817. doi:10.1115/1.3254826
— Appendix 1 of this paper is the source of the Ns 15.7, 20.5, 22.1
and 37.4 columns of the four-quadrant (Suter) pump characteristics in
the built-in curve database used by the **Pump** node (`pumpcurves.xlsx` and its built-in copy). The
appendix collects field-test data on the Southern Nevada pumps
together with sets by Hollander, by Kittredge and by pump
manufacturers. Only the numerical data are used; no text or figures
from the paper are reproduced.

**Wylie, E. B., & Streeter, V. L. (1993).** *Fluid Transients in
Systems*. Prentice Hall.
— Fig. 6-2 is the source of the Ns 34.9, 147 and 261 columns of the
pump curve database (Ns 1800, 7600 and 13,500 in US units).

**Thorley, A. R. D. (2004).** *Fluid Transients in Pipeline Systems*
(2nd ed.). Professional Engineering Publishing.
— Figs. 3.43 and 3.44 (data collected by Thorley & Chaudhry, 1996) are
the source of the Ns 41.8, 64.0, 72.0, 76.2, 85.2, 96.9, 100.6, 122.8,
131.3, 134.4 and 169.4 columns of the pump curve database. Only the
numerical data are used, converted to the conventions of Hydro-Canvas
as described in the **Pump** help page.

The source of each column is also listed in the `Sources` sheet of
`pumpcurves.xlsx` and on the **Pump** help page.

## Theory behind the models

**Thorley, A. R. D. (2004).** *Fluid Transients in Pipeline Systems*
(2nd ed.). Professional Engineering Publishing.
— Deceleration-based check valve closure model and its dimensionless
axes, used by the **CheckValve** node. Fig. 3.91 is the source of the
experimental points to which the six predefined check valve families
are fitted (the pump data from the same book are listed above).

**Lang, S., Schreuder, J., Witte, D., & Dudley, M. (2024).** A Review
of Check Valves in Unsteady Flow: Behavior, Analysis, and Design.
*Proceedings of the ASME 2024 Pressure Vessels and Piping Conference*
(PVP2024), Bellevue, WA, USA, paper PVP2024-122657.
— Review of check valve modelling approaches (full dynamic,
deceleration-threshold, simple kinematic threshold) and of the
deceleration calculation interval, used as theoretical background for
the **CheckValve** node. No curves or data from this paper are used.

**Wylie, E. B., & Streeter, V. L. (1993).** *Fluid Transients in
Systems*. Prentice Hall.
— Method of characteristics for pipes and junctions, Suter
representation of pump characteristics, turbine benchmark problems
(Case Studies 4 and 5).

**Chaudhry, M. H.** *Applied Hydraulic Transients*. Springer.
— Field measurements for the G. M. Shrum load rejection (Case Study 3).

**Kundur, P. (1994).** *Power System Stability and Control*.
McGraw-Hill.
— Governor tuning rules used in Case Study 5.

## Case study sources

**Nicolet, C., Prenat, J.-E., Avellan, F., Sapin, A., & Simond, J.-J.
(2001).** A New Tool for the Simulation of Dynamic Behaviour of
Hydroelectric Power Plants. IAHR Symposium on Hydraulic Machinery and
Systems.
— Reference cases for Case Studies 1 and 2. Results in that paper were
obtained by its authors with the SIMSEN software.

Reference curves shown next to Hydro-Canvas results in the case
studies are redrawn from data digitized from the cited figures; the
original figures are not reproduced.
