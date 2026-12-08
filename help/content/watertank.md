# WaterTank

Constant-head reservoir: imposes a fixed head at every pipe
connected to it, acting as an infinite source or sink — it supplies
or absorbs whatever flow each connected pipe demands, without its
own level ever changing.

## Dialog parameters

| Field | Meaning |
|---|---|
| `Water Level (m.asl)` | Water surface elevation, absolute (metres above sea level), held **constant for the entire run**. |
| `Elevation (m)` | Informational only — meant to record the pipe connection's own elevation for your reference. **Not read anywhere in the simulation.** |

There is only one tab for this node type, and no time-table for the
water level: despite what you may see suggested elsewhere, this
node only supports a constant level, not a variable one.

## How it works

A WaterTank can connect to **any number of pipes**, in either
direction — same as a Junction. The difference is in what gets
solved: a Junction derives one shared head from mass balance across
all its pipes; a WaterTank instead simply **fixes** the same head at
every connected pipe end directly, with no balancing calculation
needed. Each connected pipe then computes its own flow independently
from its own characteristic equation, using that fixed head as the
known boundary value — so different pipes meeting at the same tank
can carry different, unrelated flows, with the tank absorbing or
supplying the difference without limit.

## Assumptions

- The reservoir is large enough that drawing flow from it (or
 filling it) never changes its level — there is no volume or
 area associated with the tank, and no mechanism to make the level
 respond to flow.
- The water level is a single constant value for the whole run —
 no maneuver, ramp, or time-table is available for it.
- `Elevation (m)` has no effect on the simulation; nothing checks
 that a pipe connection is physically submerged below the water
 level.
