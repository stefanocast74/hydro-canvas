# Turbine

Francis-type reaction turbine, represented through a dimensionless
hill chart (unit speed / unit discharge / unit torque, function of
gate opening) and coupled to the adjacent pipes through the MoC
characteristics — exactly like the other node types, but with two
extra layers on top: rotating-mass dynamics (speed is a state, not
an input) and, optionally, a governor.

## Dialog parameters

**General tab**

| Field | Meaning |
|---|---|
| `Rated Flow (m³/s)` | Not an independent nameplate value: this is the flow the turbine draws *when operating at Rated Head and Rated Power* — a derived operating point, not a separately-measured design datum like Rated Head or Rated Speed. Called `Qn` in the formulas below. |
| `Rated Head (m)` | Reference/nameplate net head, `Hn`. |
| `Efficiency` | Used **only** to size the reference power/torque (`Pn`, `Tn` — see below). It does not enter the transient hydraulics at all: those come entirely from the hill-chart curves you provide. |
| `Elevation (m)` | Elevation of the turbine node. |
| `Hillchart file:` | The `.xlsx` file (in the project folder) containing the `N11_Q11` and `N11_T11` worksheets — see "The hill chart" below. |

**Mechanics tab**

| Field | Meaning |
|---|---|
| `Rated Speed (rpm)` | Reference/nameplate rotational speed, `Nn`. |
| `Ref. Diameter (m)` | Reference runner diameter `D`, used in the unit-quantity formulas (N11, Q11, T11 — see below). |
| `Inertia J [kg m²]` | Total lumped rotating inertia (turbine + generator, as a single mass) used in the rotating-mass equation. |

**Transient tab**

| Field | Meaning |
|---|---|
| `Transient Type` | Free-text field, not a dropdown — type a value starting with **1** (full load rejection) or **2** (governor-active, partial load step). See "Load rejection vs. partial load step" below. |
| `t start (s)` | Time at which the transient begins (before that, the turbine runs at constant conditions). |
| `t ramp (s)` | Duration of the load-change ramp — only used by Transient Type 2. |
| `± dP %` | Size of the load step, as a percentage of rated torque — only used by Transient Type 2. |
| *(table below the fields)* | The wicket-gate opening law y(t). **Required for both Transient Types**: it drives y from t=0 up to `t start` regardless of mode (used by the same constant-speed solver as stabilization). After `t start`, Type 1 keeps following this same table for the rest of the run; Type 2 switches to the governor's computed y(t) instead, so any table values beyond `t start` are simply not used in that mode. |

**Governor tab**

| Field | Meaning |
|---|---|
| `Tg` | Main servo time constant. |
| `Tr` | Dashpot reset time constant. |
| `Td` | Transient (temporary) droop, δ. |
| `bp` | Permanent droop, σ. |

## The hill chart: building the Excel file

The turbine's hydraulic behaviour is entirely defined by two 2-D
tables you provide, in an `.xlsx` file with two worksheets named
exactly `N11_Q11` and `N11_T11`:

![Example hill chart: unit discharge Q11 and unit torque T11 vs unit speed N11, for a family of gate-opening curves](turbine_hillchart_example.png)

*Typical shape of the two surfaces: each coloured curve is one
wicket-gate opening; the family of curves together is what gets
interpolated at runtime for whatever (y, N11) pair the simulation
lands on.*

Each worksheet must be laid out as a matrix — rows = gate opening
`y` (0 to 1), columns = unit speed `N11`, cell values = `Q11` (in
the `N11_Q11` sheet) or `T11` (in the `N11_T11` sheet):

![How to fill the N11_Q11 / N11_T11 worksheets: row axis is gate opening y, column axis is N11, matrix values are Q11 (or T11)](turbine_hillchart_excel_format.png)

*The "-1" in the top-left cell is not data — it is simply the index
label produced when the row axis is read as the sheet index; it is
ignored when the file is loaded. Both worksheets must share the
same row axis (y) and the same column axis (N11).*

## Governing equations

The hill-chart curves are expressed in **unit quantities**,
reduced to the reference diameter `D` (`Ref. Diameter`) so that a
single pair of curves describes the turbine at any head and speed:

- Unit speed: **N11 = N · D / √H**
- Unit discharge: **Q11 = Q / (D² · √H)**
- Unit torque: **T11 = T / (D³ · H)**, i.e. **T = T11 · D³ · H**

where `H` is the net head across the turbine (upstream head minus
downstream head, from the pipe characteristics — see the Pipe help
page), `Q` the flow, `N` the rotational speed [rpm], and `T` the
hydraulic torque.

Reference power and torque (used to size the governor's load-step
and as the transient's starting torque, not part of the transient
loop itself):

- **Pn = ρ·g·Qn·Hn·η** [W] (efficiency *multiplies* here, unlike a
 Pump, where it divides)
- **Tn = Pn / ω**, with **ω = 2π·Nn / 60**

### Solving for the operating point at each step

At every step, `Q` is not known directly — it has to satisfy, at
the same time: (a) the characteristic equations of the two adjacent
pipes (giving `H` as a function of `Q`), and (b) the turbine's own
`Q11(y, N11)` surface from the hill chart. The two are coupled
because `N11` itself depends on `H`. The app solves this with
`scipy.optimize.fsolve` on a single scalar residual:

**Q11_expected(Q) − Q11_curve(y, N11(Q)) = 0**

Once `Q` (and therefore `H` and `N11`) is found, the hydraulic
torque follows directly from the `T11` surface at the same point.

### Rotating-mass equation

Speed is a state, integrated from the torque imbalance between the
hydraulic torque delivered by the turbine and the resisting
(generator) torque:

**J · dω/dt = T_hydraulic − T_generator**

discretized explicitly over the macro-step 2Δt (the same macro-step
convention used throughout the MoC scheme):

**ω_new = ω_old + (T_hydraulic − T_generator) · 2Δt / J**,
 then **N [rpm] = ω · 60 / (2π)**

This equation is shared by both transient modes below — what
differs between them is only what `T_generator` is at each instant,
and whether `y(t)` is prescribed or computed.

## The governor

The governor is only active in Transient Type 2. It is a classical
mechanical-hydraulic governor with permanent and transient droop
feedback:

![Governor block diagram: speed error feeds a servo and integrator, closed by permanent-droop and transient-droop feedback](turbine_governor_block_diagram.png)

*Reading the diagram: the speed deviation ΔN drives a servo motor
(gain −1/Tg, then an integrator 1/s) that produces the gate-opening
deviation Δy. Two feedback paths close the loop on that same Δy:
a straight gain σ (permanent droop, bottom branch) and a
lead/washout filter δ·Tr·s / (1+Tr·s) (transient droop with the
dashpot reset time Tr, middle branch) — the same Tg, Tr, δ, σ from
the Governor tab.*

In differential-equation form, non-dimensionalized:

![Governor differential equation](turbine_governor_equation.png)

where **T_G = Tg**, **T_r = Tr**, **δ = Td**, **σ = bp** — the four
Governor-tab fields, in the notation used here.

**σ (permanent droop, `bp`)** sets the governor's steady-state
gain: once the transient has settled, a speed error leaves a
proportional, lasting offset in gate opening — this is what lets
several turbines share load stably on the same grid, and is
normally a small percentage (a few %).

**δ (transient droop, `Td`), together with `Tr`,** adds an extra,
*temporary* feedback term that is large right after a disturbance
and decays away over the dashpot time constant `Tr`. Its job is to
stabilize the servo loop during the fast part of the transient
(without it, a governor tuned with a small `σ` alone tends to
oscillate); once the dashpot has "reset", only the permanent droop
`σ` remains, as intended for steady-state operation.

`Tg` (servo speed) and `Tr` (dashpot reset time) are the two time
constants of this feedback structure.

At each macro-step, the app solves this differential equation for
the current `y(t)` using backward finite differences on a 2-step
history of `y` and `n`, given the just-computed `n(tn)` from the
rotating-mass equation.

## Load rejection vs. partial load step (`Transient Type`)

The two `Transient Type` values represent two fundamentally
different events, not two solvers for the same event:

**Type 1 — full load rejection ("Shutdown")**: the generator
disconnects from the grid instantly at `t start`. From that instant
on, **T_generator = 0** for the rest of the simulation — nothing is
resisting the turbine anymore. The wicket gate does **not** react
to speed automatically: it keeps following the same `y(t)` table
you filled in on the Transient tab, all the way through the
maneuver (the governor equation is never used in this mode). Speed
is free to run up (over-speed) governed purely by the rotating-mass
equation with zero resisting torque; you control how fast the
emergency closure happens by shaping `y(t)` yourself. This is the
classic worst-case waterhammer scenario.

**Type 2 — partial load step, governor active ("Act_Governor")**:
the unit stays connected and regulated. The `y(t)` table still
defines the gate opening up to `t start`, exactly as in Type 1 —
but from `t start` onward, the governor takes over and computes
y(t) itself, so anything you put in the table beyond that point is
simply not read. The disturbance driving this mode is a change in
**demanded generator torque**, applied as a ramp:

**T_generator(t) = T0 + ΔT · min((t − t_start)/t_ramp, 1)**,
 with **ΔT = (± dP % / 100) · Tn**

so `± dP %` is a partial step (a percentage of rated torque, not a
total rejection), smoothed over `t ramp` seconds. The gate movement
you see during the transient is the governor's computed *response*
to that load step, trying to bring speed back toward the
pre-transient value through the droop feedback described above.

## Assumptions

- A single lumped inertia `J` represents the whole rotating train
 (turbine + generator) — no separate shaft/coupling flexibility.
- The governor model is the specific droop/dashpot structure shown
 above (linear, small-signal) — no actuator rate limit is modelled.
 The computed gate opening is bounded only by the actual (y_min,
 y_max) range of the loaded hillchart table — **not** a fixed
 [0, 1] range: the machine's maximum opening is whatever you defined
 as the largest `y` row in your `.xlsx` file, which may be smaller
 or larger than 1.
- The hill-chart interpolation only extrapolates as well as the grid
 you provide — points far outside the (y, N11) range covered by
 your `.xlsx` file are not reliable.
- `Efficiency` affects only the reference `Pn`/`Tn` used to size the
 Type-2 load step, never the transient hydraulics themselves.
