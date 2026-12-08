# AirTank

Closed, pressurized surge vessel: a throttle orifice at the base,
same mechanism as the SurgeTank, but instead of an open free water
surface, the water level compresses a sealed cushion of gas trapped
above it. The gas cushion acts as the "spring" that damps the
transient, following a polytropic compression law, rather than
gravity acting on an open water column.

## Dialog parameters

**General tab**

| Field | Meaning |
|---|---|
| `Initial Zo (m.asl)` | Initial water level inside the vessel, as an absolute elevation (metres above sea level) — not a height measured from the tank's own bottom. |
| `Elevation (m)` | Elevation of the throttle orifice, also absolute — must be at or below `Initial Zo`, since the orifice needs a water column above it to begin with. |

**Air-Cushion tab**

| Field | Meaning |
|---|---|
| `A_tank (m²)` | Cross-section of the vessel, used to relate a change in trapped gas volume to a change in water level. |
| `n_poly (-)` | Polytropic exponent of the trapped gas (1.0 = isothermal compression, about 1.4 = adiabatic for air — you choose where in that range the real process sits). |
| `V_tank (m³)` | Initial volume of trapped gas, before any compression. |

**Orifice / Throttle tab**

| Field | Meaning |
|---|---|
| `A_orif (m²)` | Throttle cross section, at the base of the vessel. |
| `K_in (-)` | Head-loss coefficient for flow **entering** the vessel (water rising, gas compressing). |
| `K_out (-)` | Head-loss coefficient for flow **leaving** the vessel (water falling, gas expanding). |

## Physical model

### Setting the reference gas state

Before the transient starts, the app needs a fixed reference point
for the trapped gas. With no net flow through the orifice yet, the
vessel behaves like a plain junction: its head is whatever the two
connecting pipes agree on. From that head, and from the initial
water level and volume you set, the app fixes the gas's initial
absolute state once, converting everything into a single consistent
head reference (adding in atmospheric pressure, expressed as an
equivalent water height, so gauge and absolute quantities do not get
mixed up). That reference is then used, unchanged, for the rest of
the run:

**polytropic constant = (absolute gas head) · (initial gas
volume)^n_poly**

This is simply the polytropic gas law, *pressure × volume^n =
constant*, written in head form instead of pressure form.

### During the transient

At every step, three quantities are solved for together: the net
flow through the orifice, the head at the node, and the water level
inside the vessel. They are linked by three physical conditions
holding at the same time:

- **Flow continuity** — the net orifice flow equals the difference
 between what the two connecting pipes are carrying at that
 instant.
- **The polytropic gas law**, now including the orifice's own head
 loss between the pipe and the free water surface inside the
 vessel: the absolute gas head (accounting for that throttle loss)
 times the new gas volume raised to `n_poly`, must still equal the
 same polytropic constant fixed at the start.
- **Level continuity** — the water level rises or falls in direct
 proportion to the net orifice flow, over the vessel's cross
 section `A_tank`.

The orifice loss itself uses the same quadratic, direction-dependent
law as the SurgeTank: `K_in` while the vessel is filling, `K_out`
while it is emptying.

### Compared to the SurgeTank

The throttle-orifice mechanics at the base are identical to the
SurgeTank. What differs is what sits above the water: the SurgeTank
has a free surface open to atmosphere, so its head follows directly
and simply from the water level; the AirTank instead has a sealed,
compressible gas cushion, so its head depends on both the water
level *and* how much the trapped gas has been compressed or
expanded — generally a more compact device for the same damping
effect, at the cost of a slightly more involved physical model.

## Assumptions

- The trapped gas follows a single polytropic law (pressure ×
 volume^n = constant) with one fixed exponent `n_poly` for the
 whole run — no separate heat-transfer model.
- No mass exchange between gas and water: no dissolved air, no
 venting, no leakage.
- The reference gas state (fixed at the start of the run) is never
 recalculated once the transient begins.
- The initial state must be physically consistent: the orifice
 elevation cannot be above the initial water level, and the derived
 absolute gas pressure must come out positive — otherwise the run
 stops with an error rather than continuing from an impossible
 starting point.
- Only a lower safety floor on gas volume is enforced (to avoid the
 vessel mathematically collapsing to zero volume); there is no
 modelled upper limit corresponding to the vessel physically
 running out of room for water.
