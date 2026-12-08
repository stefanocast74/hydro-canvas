# Pipe

Pipe segment connecting two nodes, solved with the Method of
Characteristics (MoC) — the standard approach for waterhammer /
transient flow simulation.

## Dialog parameters

| Field | Meaning |
|---|---|
| `Diameter (m)` | Internal pipe diameter. |
| `Length (m)` | Pipe length. |
| `Manning (m)` | Manning roughness coefficient *n*, used in the friction term (see below). |
| `Wave Speed (m/s)` | **This is the physical target celerity you want — not necessarily the value the simulation actually runs with.** See "Wave speed: target vs. actual" below. |
| `H(to) (m)` | Initial head at the pipe, used to seed stabilization. |
| `Q(to) (m³/s)` | Initial flow at the pipe, used to seed stabilization. |

### Wave speed: target vs. actual

This is the single most important thing to understand about editing
a pipe. The value you type in `Wave Speed (m/s)` is the physical
celerity you *want* — it is never modified automatically. The value
the simulation actually runs with is a separate number, set only by
the **Mesh** step: because the Method of Characteristics needs
Δx = a·Δt exactly (Courant number = 1) on an integer number of
segments, meshing corrects the celerity slightly (or lets you choose
a free mesh) to make that possible.

**Practical consequence**: changing `Wave Speed (m/s)` in this
dialog and pressing OK does **not**, by itself, change what the
simulation runs with. You need to re-run the Mesh step afterwards
for the correction to actually take effect for this pipe.

## Numerical model — Method of Characteristics

### Governing equations

![Governing PDEs of the MoC](pipe_moc_pdes.png)

- **H(x,t)** — piezometric head, **Q(x,t)** — flow rate, along the
 pipe axis *x* and time *t*.
- **g** — gravity, **A** — pipe cross-section.
- **c** — wave celerity (the physical value you set as
 `Wave Speed`).
- The friction term **(k/Dᵘ)·|Q|ᵅ·sgn(Q)** is written here in
 general form. **This app implements the specific case of
 turbulent, quadratic friction (α = 2) via Manning's formula**, not
 a configurable exponent:

 k/Dᵘ → `R = 10.3 · n² / D^5.3333` (the `Manning`
 field above feeds directly into this)

 so the friction term actually solved is `R · Q · |Q|`, consistent
 with α = 2.

### Characteristic lines and grid

The two PDEs above are solved along their characteristic directions,
d*t*/d*x* = ±1/a (equivalently d*x*/d*t* = ±a), which turns the PDE
system into two ordinary compatibility equations valid along those
lines:

![MoC characteristics grid](pipe_moc_grid.png)

- The **C+** characteristic (slope +a) carries information from the
 left (upstream, node *k−1*) to the point being solved.
- The **C−** characteristic (slope −a) carries information from the
 right (downstream, node *k+2*) to the point being solved.
- The shaded "BOUNDARY" band is where a node (Valve, SurgeTank,
 PRV, ...) sits between two pipe ends — the corresponding help
 pages describe how each node type closes the system there. This
 page covers the pipe itself: ordinary interior points, both ends
 free.

### Compatibility (characteristic) equations

![Left and right characteristic equations](pipe_moc_characteristics.png)

![C_L, C_R, C1, C2 coefficients](pipe_moc_coefficients.png)

In this app, `C_L` and `C_R` are the "known" terms carried forward
from the previous time step — each one combines the neighbouring
point's head and flow with the friction loss already accumulated
over that segment, exactly as shown in the formulas above. `C1` and
`C2` both equal gA/a, i.e. the pipe area and the wave celerity you
set for this pipe (or, after meshing, the actual celerity used),
combined into a single coefficient. The friction term inside
`C_L`/`C_R` is evaluated with the Manning-based resistance described
earlier, not a generic friction factor `f`.

### Interior solving scheme

Rather than solving every interior point at every time step in one
pass, the simulation uses a two-step staggered scheme over a
macro-step of 2Δt:

1. **Step 1** — odd-indexed points along the pipe are updated first,
 using the values at their two neighbouring even points from the
 previous step.
2. **Step 2** — even-indexed interior points are then updated using
 the values just written in Step 1.

This only works cleanly because meshing guarantees a constant
Δx = a·Δt across the whole pipe (Courant number = 1 everywhere) —
which is exactly what the Mesh step, and the target-vs-actual wave
speed distinction above, exist to guarantee.

## Assumptions

- Single, constant wave celerity along the entire pipe (no
 distributed variation of *a* with *x*).
- Rigid pipe/incompressible-fluid elastic effects are captured only
 through the value of *a* itself — there is no separate structural
 (pipe-wall) model.
- Friction is turbulent and quadratic in *Q* (Manning-based,
 equivalent to α = 2 in the general equation above); no laminar or
 other friction law is available.
- The Courant number must equal 1 (Δx = a·Δt) for the scheme to be
 valid — enforced through meshing, not automatically checked while
 editing pipe fields directly.
