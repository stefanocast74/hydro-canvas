# PRV — Pressure Relief Valve

Pressure-actuated relief valve: opens when the pressure differential
across it exceeds a set threshold, discharging flow until the
pressure drops back below a (lower) reseating threshold. The
opening/closing behaviour follows a hysteresis loop, not a single
curve.

## Dialog parameters

**Kv model tab**

| Field | Meaning |
|---|---|
| `p_set [bar]` | Opening threshold. The valve starts opening when Δp = p − po exceeds this value. |
| `blowdown [%]` | Percentage gap between opening and reseating threshold — see "Hysteresis" below. |
| `Kv_max [m³·s⁻¹·bar⁻½]` | Flow coefficient at full opening, used in Q = Kv · √Δp. |
| `ramp width [bar]` | Width, in bar, of the pressure range over which Kv ramps linearly from 0 to Kv_max (instead of jumping instantly). |
| `po [bar]` | Reference (downstream/atmospheric) pressure. Δp is always computed relative to this value, not to zero. |
| `p reseat [bar]` | Read-only, computed automatically from `p_set` and `blowdown` — see formula below. Not an independent input. |
| `Elevation (m)` | Elevation of the PRV node. |

**Options and Timing tab**

| Field | Meaning |
|---|---|
| `Slew rate active` (checkbox) | Enables a first-order lag on Kv (see "Response speed" below). If unchecked, Kv jumps instantly to its target value on the characteristic curve. |
| `τ rate open [s]` | Time constant of the lag while the valve is opening. |
| `τ rate close [s]` | Time constant of the lag while the valve is closing. |
| `Terminal valve` (checkbox) | Selects the PRV topology: unchecked = **shunt** (the valve sits on a bypass off the main line, which keeps flowing through); checked = **terminal** (the valve is the end of the line, all incoming flow either passes through it or nowhere). |

## Physical model

### Why bar, not metres of water column

The flow equation is written in terms of a pressure differential in
**bar**, not head in metres:

**Q = Kv(Δp) · √Δp**, with Δp = p − po [bar]

This matches how relief valves are rated in practice: manufacturer
datasheets and commercial Kv specifications are almost always given
in bar, not in metres of water column, so keeping the same unit here
avoids a manual conversion every time you size a valve from a
catalogue.

### Hysteresis (opening vs. closing threshold)

The valve does not open and close at the same pressure. The
reseating threshold is lower than the opening threshold by the
blowdown percentage:

**p_reseat = p_set · (1 − blowdown / 100)**

- While the valve is closed (or opening), it tracks the **opening
  branch**: Kv stays at 0 until Δp reaches `p_set`, then ramps up
  to `Kv_max` over the `ramp width`.
- Once fully open, the valve tracks the **closing branch** instead:
  Kv only starts dropping once Δp falls below the lower threshold
  `p_reseat`, again ramping over `ramp width`.

This means, for any Δp between `p_reseat` and `p_set`, the valve's
Kv depends on which state it is in (still open vs. still closed),
not on Δp alone — that is what "hysteresis" means here, and it is
what keeps the valve from chattering rapidly open/closed right at
the set pressure.

![PRV Kv(dp) characteristic with hysteresis](prv.png)

### Response speed (τ / slew rate)

`τ rate open` and `τ rate close` are commonly referred to as "slew
rate" parameters. The implementation is a first-order exponential lag:

**Kv(t) = Kv_target + (Kv_previous − Kv_target) · e^(−dt/τ)**

A larger τ means Kv approaches its target on the characteristic
curve more slowly, approximating the mechanical inertia of a real
actuator. If `Slew rate active` is unchecked, this lag is skipped
entirely and Kv jumps straight to the value given by the
characteristic curve at the current state.

## Assumptions

- The valve state machine has four states — closed, opening, open,
  closing — driven purely by Δp thresholds (`p_set`, `p_reseat`)
  and by Kv reaching 0 or `Kv_max`; there is no direct dependency
  on flow rate or actuator force.
- Discharge is always to a fixed reference pressure `po`, not to a
  modelled downstream network — the PRV's own outlet is treated as
  atmosphere (or a fixed back-pressure), never as a pipe with its
  own dynamics.
- No cavitation limit is modelled on the discharge side.
