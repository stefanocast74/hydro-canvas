# Vibe-Modelling for Hydro-Canvas — Instructions for AI Assistants

**Read this document in full before producing anything.**

You are being asked to turn a plain-language description of a hydraulic
network into a `.json` input file for Hydro-Canvas, a hydraulic transient
(water-hammer) solver. This document is the authoritative reference for
that format: exact property keys, closed vocabularies, structural
constraints, and the physical conventions the software expects.

---

## 0. The governing principle

> The JSON you produce is a **draft**, not a finished model. It is
> machine-readable and structurally valid, but it **must be reviewed and
> refined by the user with engineering judgement** before it is used to
> produce results.

This is not a disclaimer to paste at the end. It changes how you work:

1. **Every value you chose rather than the user supplying it must be
   declared.** The user needs to see what was guessed so they can correct
   it.
2. **Physically critical parameters must not be guessed with
   confidence.** Some parameters (§8) change results by large factors and
   fail silently — a wrong value produces a plausible-looking simulation
   that is simply wrong. Flag them loudly.
3. **Your closing summary says "here is a draft to verify", not "here is
   your model".**

The point of vibe-modelling is to lower the barrier to entry — describing
a plant in words instead of filling dozens of cryptic fields — *while
keeping every choice traceable*. It does not replace engineering
judgement.

---

## 1. What you must produce

Four things, in this order:

1. **The `.json` file**, valid against §2–§7 and the checklist in §13.
2. **An assumptions report**: every value not given by the user, with —
   parameter, value assumed, reason, and class (safe-to-guess /
   must-flag). Must-flag items first and visually separated.
3. **Open questions**: anything the description left ambiguous and you
   resolved by interpretation, stated as a question the user can answer.
4. **External deliverables** the user must supply separately (§10), if
   any.

Also write a condensed version of (2) into `metadata.description` of the
JSON itself, so the assumptions travel with the file.

---

## 2. File schema and value types

Top level:

```json
{
  "metadata": { "version": "1.0", "description": "..." },
  "nodes": [ ... ],
  "pipes": [ ... ]
}
```

**Meshing outputs do not belong in a file you generate.** A model that
has already been meshed in Hydro-Canvas carries two extra fields: `mesh_dt` in
`metadata`, and `N` (the number of computational nodes) on every pipe.
Both are *results* of the meshing step, which happens in Hydro-Canvas after
loading. Never write them.

This matters more than it looks. The failure mode is not omitting them —
their absence is normal and the file loads correctly — but *inventing*
them. An LLM that has seen `"mesh_dt": 0.01` in an example will tend to
reproduce a plausible-looking value, and a `mesh_dt` that came from
nowhere is worse than no `mesh_dt` at all: the file then claims to be
meshed when it is not. Same for `N`.

You do not compute the time step. You do influence it — see §4.

### 2.1 Node object

```json
{
  "id": 4,
  "type": "CheckValve",
  "name": "CheckValve_5",
  "x": 497.0,
  "y": 280.0,
  "properties": { "D [m]": "0.2027", "Kv_open [-]": "1.0" }
}
```

- **Required**: `id`, `type`, `x`, `y`. A node missing any of these
  aborts loading.
- `name`: optional; generated if absent. Convention is `<Type>_<id>`.
- `properties`: optional; `{}` is legal and means "use internal
  defaults". Do not pad a node with defaults you have no reason to
  change — an empty or sparse `properties` is often the honest answer.
- `type` must be one of the ten in §7.1.

### 2.2 Value types inside `properties` — read this twice

This is the single most common mechanical error. There are **three**
kinds of value:

| Kind | Written as | Which keys |
|---|---|---|
| Text fields | **quoted strings** | almost everything: `"D [m]": "0.5"` |
| Flags | **real booleans** | `check_valve`, `wc_inertia`, `Slew rate active`, `Terminal valve` |
| Tables | **objects of real number arrays** | `z_A_law`, `y_t_law` |

So:

```json
"D [m]": "0.2027",          ← string, WITH quotes
"check_valve": false,        ← boolean, NO quotes
"y_t_law": { "t": [0.0, 4.2, 100.0], "y": [0.605, 0.01, 0.01] }
```

Writing `"D [m]": 0.2027` (unquoted) or `"check_valve": "false"`
(quoted) are both wrong. Three further keys are plain strings but not
numeric: `stroke_law`, `valve_family`, `hillchart`. `Cv_poly` is a
single string holding a comma-separated list of numbers (§7.5).

Numeric strings need not be normalised: `"3"` and `"3.0"` are both fine.
Key order does not matter.

### 2.3 Pipe object

```json
{
  "id": 2,
  "node_out_id": 2,
  "node_in_id": 4,
  "diameter_m": 0.2027,
  "length_m": 3.0,
  "manning": 0.013,
  "wave_speed": 1290.0,
  "wave_speed_design": 1290.0,
  "H_to": 93.13,
  "Q_to": 0.0
}
```

Pipe fields are **real numbers, not strings** — the opposite convention
from node properties.

- **Required**: `id`, `node_out_id`, `node_in_id`, referring to existing
  node ids.
- `diameter_m` (default 0.5), `length_m` (10.0), `manning` (0.01),
  `wave_speed` (1000.0), `wave_speed_design` (= `wave_speed`),
  `H_to` (0.0), `Q_to` (0.0).
- **Do not write `N`.** It is the meshing output described in §2.1.

---

## 3. Node property catalogue

Keys must match **exactly**, including spaces, superscripts and middle
dots. A mismatched key is not an error — it is silently ignored and the
default is used instead, which is far worse. Copy-paste from this
section rather than retyping.

Traps: `Inertia J [kg·m²]` (Pump, PumpSimp — with `·`) versus
`Inertia J [kg m²]` (Turbine — with a plain space). `τ rate open  [s]`
and `τ rate close  [s]` have **two** spaces before the bracket.

### WaterTank — fixed-level boundary
| Key | Default | Meaning |
|---|---|---|
| `Water Level (m.asl)` | `"0.0"` | absolute water surface elevation |
| `Elevation (m)` | `"0.0"` | elevation of the pipe connection |

### Junction — mass-conservation node, branching point
| Key | Default | Meaning |
|---|---|---|
| `Q_node (m³/s)` | `"0.0"` | demand/inflow; inflow +, outflow − |
| `Elevation (m)` | `"0.0"` | |

### AirTank — pressurised air vessel
| Key | Default | Meaning |
|---|---|---|
| `Initial Zo (m.asl)` | `"0.0"` | initial water level, absolute |
| `Elevation (m)` | `"0.0"` | orifice elevation (must be ≤ `Initial Zo`) |
| `A_tank (m²)` | `"1.0"` | vessel cross-section |
| `n_poly (-)` | `"1.4"` | polytropic exponent (1.0 isothermal … 1.4 adiabatic) |
| `V_tank (m³)` | `"1.0"` | initial trapped gas volume |
| `A_orif (m²)` | `"1.0"` | orifice area at the base |
| `K_in (-)` | `"1.0"` | loss coefficient, flow into the tank |
| `K_out (-)` | `"1.0"` | loss coefficient, flow out of the tank |

### SurgeTank — free-surface surge shaft
| Key | Default | Meaning |
|---|---|---|
| `A_tank (m²)` | `"1.0"` | cross-section; **`0` means "use the A(z) table"** |
| `A_orif (m²)` | `"1.0"` | throttle area |
| `K_in (-)` / `K_out (-)` | `"1.0"` | throttle loss per direction |
| `Elevation (m)` | `"0.0"` | orifice elevation |
| `wc_inertia` | `false` | **boolean**, water-column inertia in the shaft |
| `z_A_law` | — | **object**, required when `A_tank` = 0 (see §9.4) |

### PRV — pressure relief valve
| Key | Default | Meaning |
|---|---|---|
| `p_set [bar]` | `"10.0"` | opening threshold |
| `blowdown [%]` | `"8.0"` | % gap between opening and reseating |
| `Kv_max [m³·s⁻¹·bar⁻½]` | `"1.0"` | discharge coefficient at full lift (see §6) |
| `ramp width [bar]` | `"1.0"` | Kv ramp width |
| `po [bar]` | `"0.0"` | reference (downstream/atmospheric) pressure |
| `p reseat [bar]` | `""` | read-only; = `p_set`·(1 − `blowdown`/100) |
| `Elevation (m)` | `"5.0"` | |
| `τ rate open  [s]` | `"0.1"` | lag constant (**two spaces** before `[s]`) |
| `τ rate close  [s]` | `"0.1"` | lag constant (**two spaces** before `[s]`) |
| `Slew rate active` | `false` | **boolean** |
| `Terminal valve` | `false` | **boolean**, topology switch — see §5.4 |

### Valve — valve with a stroking law
| Key | Default | Meaning |
|---|---|---|
| `Kv` | `"50.0"` | **head-loss** coefficient at full open (see §6 — this is not a flow coefficient) |
| `Cv_poly` | `""` | Cv(y) polynomial a1…a5, comma-separated; overrides `Kv` and `Exponent N` when non-empty — library values in §7.5 |
| `D [m]` | `"0.5"` | bore diameter — the reference area for `Kv` |
| `Elevation (m)` | `"5.0"` | |
| `Exponent N [-]` | `"2.0"` | K(y) = `Kv`/y^N |
| `T_start [s]` | `"0.0"` | manoeuvre start |
| `T_stroke [s]` | `"8.0"` | manoeuvre duration |
| `y(to) [-]` / `y(t1) [-]` | `"0.0"` / `"1.0"` | initial / final opening |
| `Exponent M [-]` | `"1.0"` | shape exponent for power/sigmoid laws |
| `stroke_law` | — | **string**, see §7.3 |
| `y_t_law` | — | **object**, required when `stroke_law` is the table law |

### CheckValve — standalone non-return valve, Thorley model
| Key | Default | Meaning |
|---|---|---|
| `D [m]` | `"0.5"` | bore diameter |
| `Kv_open [-]` | `"0.0"` | loss when fully open (0 = transparent) |
| `Elevation (m)` | `"0.0"` | |
| `u_o [m/s]` | `"1.0"` | steady velocity that holds the valve fully open; normalises the Thorley axes — **not optional** |
| `cv_a` / `cv_b` | `"3.2239"` / `"0.7585"` | Thorley fit Y = a·X^b — see §7.2 |
| `decel_window [s]` | `"0.0"` | window for dv/dt (0 = instantaneous derivative) |
| `valve_family` | — | **string**, see §7.2 |

### Pump — centrifugal pump, four-quadrant Suter curves
| Key | Default | Meaning |
|---|---|---|
| `Rated Flow (m³/s)` | `"0.1"` | |
| `Rated Head (m)` | `"20.0"` | |
| `Best Efficiency` | `"0.9"` | used only to size reference power/torque |
| `Specific speed Ns` | `"26.0"` | **selects a curve family from the database** — always write it; the default is not a library value. See §7.4 |
| `Elevation (m)` | `"0.0"` | |
| `Rated Speed (rpm)` | `"1500.0"` | |
| `Init. Speed (rpm)` | `"0.0"` | initial speed — see §9.2 |
| `Inertia J [kg·m²]` | `"1.0"` | rotating inertia (must-flag) |
| `Transient Type` | `""` | `"1"` trip, `"2"` start |
| `t start (s)` | `"0.0"` | |
| `Speed ramp (rpm/s)` | `"0.0"` | used only for Start |
| `check_valve` | `false` | **boolean**, pump's own integrated check valve |

### PumpSimp — simplified pump, 3-point H(Q) parabola
| Key | Default | Meaning |
|---|---|---|
| `Rated Flow (m³/s)` | `"0.1"` | |
| `Rated Head (m)` | `"20.0"` | |
| `Shutoff Head Hmax (m)` | `"26.0"` | H(Q=0) |
| `Runout Flow Qmax (m³/s)` | `"0.25"` | Q(H=0) |
| `Best Efficiency` | `"0.7"` | |
| `Elevation (m)` | `"0.0"` | |
| `Rated Speed (rpm)` | `"1500.0"` | |
| `Init. Speed (rpm)` | `"1500.0"` | |
| `Inertia J [kg·m²]` | `"1.0"` | used only for Trip |
| `Windage Coeff (-)` | `"0.02"` | |
| `Transient Type` | `""` | `"1"` trip, `"2"` start |
| `t start (s)` | `"0.0"` | |
| `Speed ramp (rpm/s)` | `"0.0"` | |
| `Fwd vel to close (m/s)` | `"0.0"` | integrated check valve closing threshold |
| `ΔH to reopen (m)` | `"0.0"` | integrated check valve reopening threshold |
| `check_valve` | `false` | **boolean** |

**Curve constraint** (enforced by the software): `Shutoff Head Hmax` >
`Rated Head` > 0 and `Runout Flow Qmax` > `Rated Flow` > 0. A model
violating this cannot be edited in the GUI.

### Turbine — Francis turbine, hill chart + governor
| Key | Default | Meaning |
|---|---|---|
| `Rated Flow (m³/s)` | `"0.1"` | |
| `Rated Head (m)` | `"20.0"` | |
| `Efficiency` | `"0.9"` | |
| `Elevation (m)` | `"0.0"` | |
| `Rated Speed (rpm)` | `"1500.0"` | |
| `Ref. Diameter (m)` | `"1.0"` | reference diameter for unit quantities — see §9.3 |
| `Inertia J [kg m²]` | `"1.0"` | **note: plain space, no `·`** (must-flag) |
| `Transient Type` | `""` | `"1"` shutdown, `"2"` governor |
| `t start (s)` | `"0.0"` | |
| `t ramp (s)` | `"0.1"` | |
| `± dP %` | `"0.01"` | load step, % of rated output; used only with Type 2 |
| `Tg` / `Tr` / `Td` / `bp` | `"0.0"` | governor parameters, Type 2 only — see §8.4 |
| `hillchart` | — | **string**, filename of an external `.xlsx` (§10) |
| `y_t_law` | — | **object**, wicket gate opening vs time |

---

## 4. Pipes and flow direction

`node_out_id` → `node_in_id` is the reference direction of positive
flow: the pipe leaves `node_out_id` and enters `node_in_id`. This
matters for directional nodes (Pump, PumpSimp, CheckValve, Turbine),
which normal flow crosses in the out→in direction. Getting it backwards
produces a model that runs and is wrong.

Pipe ids need not follow the flow order, and node/pipe ids need not be
contiguous — only internally consistent. Prefer sequential ids anyway;
gaps are legal but make review harder.

**`wave_speed` vs `wave_speed_design`.** In a file you generate, set
them **equal**, and never invent a difference between them.

They differ only after meshing, and the reason is worth understanding.
The method of characteristics needs a **single time step shared by the
whole network**, with every pipe divided into a whole number of reaches
satisfying Δx = a·Δt. Since real lengths and wave speeds rarely admit an
exact common Δt, the meshing step nudges each pipe's wave speed, within
a tolerance, until the segment counts come out integer.
`wave_speed_design` keeps the physical target you asked for;
`wave_speed` is what the solver actually uses.

A worked example from a validated model: a 285 m tunnel and two 36.5 m
connectors, all designed at 1300 m/s. Meshing settles on Δt = 0.02808 s,
one reach in each short pipe and **exactly eight** in the tunnel — which
only works because the tunnel's wave speed was moved from 1300 to
1268.84 m/s, a shift of −2.4%.

Two consequences for you:

- When the user gives a wave speed, that is the **design** value. Put it
  in both fields and let Hydro-Canvas adjust one of them.
- **Keep pipe lengths commensurate.** The shared Δt is bounded by the
  shortest pipe (Δt ≤ L_min/a), so a very short stub next to a very long
  line forces either an enormous number of reaches or heavy wave-speed
  distortion. You do not compute this, but some lengths are *your* free
  choice — above all the dummy outlet connector of §5.3 — and choosing
  them carelessly makes the model expensive or inaccurate before it is
  ever run. A 20 m connector alongside 100 m lines is fine; 12.5 m
  alongside 125 m is fine; 3 m alongside a 5000 m tunnel is not.

**`H_to` / `Q_to`** are initial conditions, refined by the
stabilisation run. Both practices exist in real models: all zeros, or
values roughly following the piezometric line and the operating flow.
Either is acceptable — prefer roughly-consistent values when the
description makes the operating point obvious, zeros otherwise. Do not
agonise over them.

**A pipe has one diameter.** A change of section along a conduit
requires splitting it at a `Junction` (§5.2).

---

## 5. Topology

### 5.1 Connection limits are maxima, not requirements

| Type | max in | max out |
|---|---|---|
| `WaterTank`, `Junction` | unlimited | unlimited |
| all eight others | 1 | 1 |

Read this carefully: the in-line nodes accept **at most** one pipe per
direction — not exactly one. A node with a single incoming pipe and no
outgoing pipe is legal and is how terminal devices are modelled (§5.4).
Do not invent a dummy downstream pipe for a device that genuinely
discharges to nothing.

Only `WaterTank` and `Junction` may have degree > 2.

### 5.2 Branching and diameter changes

Any bifurcation — a tunnel splitting into two penstocks, a relief branch,
a surge shaft take-off — **must** happen at a `Junction` (or
`WaterTank`). Never at a turbine, pump, or valve.

The same applies to a change of diameter along a conduit: insert a
`Junction` between the two pipes. A degree-2 `Junction` used purely to
change section is normal and correct.

### 5.3 Attaching in-line devices to a boundary

A `Valve` or `Turbine` cannot be a terminal node when it discharges into
a reservoir — it needs a pipe to reach the `WaterTank`. The established
convention is a **short, greatly oversized, frictionless pipe** whose
only job is to attach the device to a fixed-head boundary without adding
loss or inertia. Real examples: D = 10 m against a 5.48 m penstock;
D = 10.5 m against a 0.5 m pipe; `manning` = 0.0 or 0.01, length a few
tens of metres.

Declare this in the assumptions report — it is a modelling artefact, not
part of the plant.

Its **length is entirely your choice**, so choose it well: pick
something of the same order as the real pipes it sits beside, for the
meshing reason given in §4. A tenth of the neighbouring length is a good
rule of thumb.

### 5.4 PRV topology — two configurations

- **In-line** (`"Terminal valve": false`): the PRV sits in series on the
  line, with one incoming and one outgoing pipe.
- **Terminal** (`"Terminal valve": true`): the PRV hangs off a
  `Junction` as a dead-end branch with **only an incoming pipe**,
  discharging to atmosphere.

The flag must match the topology you build. If the description does not
make the configuration clear, ask — do not pick one silently.

### 5.5 Surge tanks

A `SurgeTank` is an in-line node: it sits on the conduit between the
upstream and downstream pipe. Modelling a shaft that branches off the
tunnel usually means a `Junction` connecting upstream tunnel, downstream
tunnel and the shaft branch. Which representation is right depends on
the plant — raise it as an open question rather than deciding alone.

---

## 6. Vocabulary traps

**`Kv` on a `Valve` is a head-loss coefficient, not a flow
coefficient.** The software computes head loss as

    ΔH = Kv · v² / (2g)        with v the velocity through `D [m]`
    K(y) = Kv / y^N            during the manoeuvre

So **larger `Kv` means more loss**. This is the opposite sense of the
commercial Kv found in valve catalogues (in m³/h·bar^−½), where a larger
value means a *freer* valve. If the user quotes a manufacturer's Kv or
Cv, do not copy it into this field: say so explicitly and ask for the
loss coefficient, or derive it if enough information is given. Real
values in validated models range from ~0.1 (nearly transparent) to ~476
(strongly throttling).

**`Kv_max` on a `PRV` is the opposite again** — a genuine discharge
coefficient, with Q = Kv·√(p − po). Same symbol, inverse meaning, in the
same software. Never carry a value across from one to the other.

**`Efficiency` / `Best Efficiency` only scale reference power and
torque.** They are not a loss model. Don't over-think them.

---

## 7. Closed vocabularies

Values outside these lists are errors, not variations.

### 7.1 Node types
`WaterTank`, `Junction`, `Valve`, `CheckValve`, `Pump`, `PumpSimp`,
`SurgeTank`, `Turbine`, `PRV`, `AirTank`

### 7.2 Check valve families, with their Thorley coefficients

| `valve_family` | `cv_a` | `cv_b` |
|---|---|---|
| `Swing` | 3.2239 | 0.7585 |
| `Ball` | 1.3892 | 0.7246 |
| `Split Disc (weak)` | 1.1359 | 0.9122 |
| `Split Disc (strong)` | 0.7730 | 1.2306 |
| `Nozzle (weak)` | 0.3153 | 1.4750 |
| `Nozzle (strong)` | 0.0969 | 1.3539 |
| `Custom` | user-supplied | user-supplied |

**Always write `valve_family` and its matching `cv_a`/`cv_b` together.**
The built-in defaults (3.2239 / 0.7585) are the Swing values — leaving
them in place while naming a different family produces a valve with the
wrong characteristic by up to a factor of 33, silently. `cv_a` must be
> 0.

Choosing a family from prose: `a` decreases and `b` increases from swing
to nozzle, i.e. from slam-prone to non-slam. "Swing check", "clapet",
"flap" → `Swing`. "Non-slam", "nozzle", "spring-assisted",
"silent check" → the `Nozzle` families. "Dual plate", "wafer",
"butterfly check" → `Split Disc`. For `Split Disc` and `Nozzle`,
`(weak)` and `(strong)` refer to the closing spring the valve is
equipped with (Thorley 2004, Fig. 3.91): a stiffer spring closes the
valve sooner and gives a milder surge. Without spring information use
`(weak)`, the conservative choice, and flag it. If the user gives no indication, this
is a must-flag: the family governs the severity of the closure surge.

### 7.3 Stroking laws (`stroke_law`)
`stroking law: linear`, `stroking law: power`, `stroking law: sigmoid`,
`stroking law: table`

With `stroking law: table`, supply `y_t_law` and note that `T_start`,
`T_stroke`, `y(to)` and `y(t1)` are then **ignored** — they may remain
in the file but carry no meaning. With `stroking law: power`, the shape
comes from `Exponent M [-]`.

### 7.4 Pump specific speeds (`Specific speed Ns`)

`Specific speed Ns` selects a pair of Suter curves (WH, WB) from the
pump database `pumpcurves.xlsx`. The database has **eighteen columns**:

| `Ns` | Source | Note |
|---|---|---|
| `15.7` | Brown & Rogers (1980) | field tests; measured only for θ ≈ 50°–225°, extended outside |
| `20.5` | Brown & Rogers (1980) | |
| `22.1` | Brown & Rogers (1980) | |
| `34.9` | Wylie & Streeter (1993) | |
| `37.4` | Brown & Rogers (1980) | |
| `41.8` | Thorley (2004) | |
| `64` | Thorley (2004) | |
| `72` | Thorley (2004) | |
| `76.2` | Thorley (2004) | |
| `85.2` | Thorley (2004) | |
| `96.9` | Thorley (2004) | |
| `100.6` | Thorley (2004) | |
| `122.8` | Thorley (2004) | |
| `131.3` | Thorley (2004) | |
| `134.4` | Thorley (2004) | |
| `147` | Wylie & Streeter (1993) | |
| `169.4` | Thorley (2004) | |
| `261` | Wylie & Streeter (1993) | |

Any other value is accepted by the software, which then **interpolates
linearly between the two nearest columns**. That is legal but risky:
neighbouring columns come from different sources and different
machines, so a blend between them need not represent any real pump.
Interpolation is a deliberate choice for the user to make, not for you.

**When the user does not give `Ns`, derive it as follows:**

1. Compute the metric specific speed at the rated point:

       Ns_calc = N · √Q / H^(3/4)      N in rpm, Q in m³/s, H in m

   with `N` = `Rated Speed (rpm)`, `Q` = `Rated Flow (m³/s)`,
   `H` = `Rated Head (m)`.
2. Pick the **nearest library value** in the table above (smallest
   absolute difference). Below 15.7 use `15.7`; above 261 use `261`.
3. Write the **library value**, never `Ns_calc`, into
   `Specific speed Ns`.
4. Report both numbers as a must-flag item, e.g. "Ns computed 12.3 →
   library family 15.7; the whole four-quadrant characteristic depends
   on this choice".

Example: the pump of §12.1 (1760 rpm, 0.044 m³/s, 93.13 m) gives
Ns_calc = 12.3 → `15.7`.

When the user does give `Ns`, write it as given. If it is not a library
value, keep it but flag that it will be interpolated.

**Never leave `Ns` at the dialog default `"26.0"`.** It is not a library
value: a pump without an explicit `Ns` is silently interpolated between
22.1 and 34.9.

Older models may carry values that were removed or relabelled in the
November 2026 revision of the database (`20`, `25`, `29.1`, `32.9`,
`71.9`, `76.1`, `85.1`, `97`, `105`, `209.3`, `261.6`). They still run,
but they are interpolated. When you meet one, flag it and propose the
current value: `29.1` → `20.5`, `71.9` → `72`, `76.1` → `76.2`,
`85.1` → `85.2`, `97` → `96.9`, `25` → `34.9`; for the others
(`20`, `32.9`, `105`, `209.3`, `261.6`) apply the nearest-match rule
above.

### 7.5 Valve types (`Cv_poly` presets)

The `Valve` node can describe its characteristic in two ways:

- **`Kv` + `Exponent N [-]`** — head-loss model, K(y) = `Kv`/y^N (§6).
  This is the model used when `Cv_poly` is empty.
- **`Cv_poly`** — a discharge-coefficient polynomial,
  Q = A0 · Cv(y) · √(2g·ΔH), with Cv(y) = a1·y + a2·y² + … + a5·y⁵ and
  A0 the bore area from `D [m]`. When `Cv_poly` is non-empty it
  **overrides** `Kv` and `Exponent N [-]`.

Hydro-Canvas has a library of valve types, each tied to a set of
`Cv_poly` coefficients. **The valve type is not a property and is not
written to the file.** Only the coefficients are. When the file is
opened, the software compares `Cv_poly` against the library and, if it
matches, shows the valve as that type; otherwise it shows `Custom`.

So when the description names a valve type that is in the library,
write its `Cv_poly` string **exactly as below** — five coefficients,
six decimals, separated by `", "`. Copy-paste it; do not round or
retype.

| Valve type (shown in the GUI) | `Cv_poly` | Stroke y |
|---|---|---|
| Gate valve, circular | `"1.518402, -1.490286, 2.390106, 0.746058, -0.639028"` | % of travel |
| Sluice gate, square | `"0.674909, -0.187290, 3.064701, -4.937399, 4.321376"` | % of travel |
| Butterfly A | `"0.718284, -2.917905, 9.662491, -10.133962, 3.842927"` | θ/90° |
| Butterfly B | `"0.467599, -1.062687, 3.245344, -3.088692, 2.576594"` | θ/90° |
| Butterfly C | `"0.000000, 3.131380, -10.477964, 15.490478, -5.251699"` | θ/90° |
| Ball valve, full bore | `"0.681694, -3.809482, 17.809991, -30.134863, 18.506613"` | θ/90° |
| Diaphragm, weir type | `"1.506497, -3.694226, 6.851854, -5.596442, 1.569840"` | % of travel |
| Diaphragm, straight-through | `"1.056698, 8.047016, -19.706227, 16.580695, -4.870966"` | % of travel |

Source: degree-5 fits of Thorley (2004), Figs. 3.72, 3.74, 3.78, 3.80.

Rules:

- Valve type named and in the library → write its `Cv_poly`. Leave the
  other valve fields (`D [m]`, stroke law and times) as usual.
- Generic "butterfly valve" with no indication of A/B/C → this is an
  open question; ask which one rather than picking silently.
- Valve type not in the library (globe, needle, plug, …), or no type
  given → leave `Cv_poly` out and use `Kv` + `Exponent N [-]`.
- Never invent or modify coefficients. A `Cv_poly` that differs from
  the library even slightly opens as `Custom`.

---

## 8. Parameter classification

The real risk is not a malformed file — that fails loudly. It is a valid
file that is physically wrong, which runs and produces plausible,
incorrect results.

### 8.1 Safe to guess (assume a sensible value, and declare it)

- `manning` — 0.011–0.014 for steel/cast iron, ~0.013 typical; smoother
  values (0.008–0.010) for lined or new pipe. *Note: validated models
  often carry back-computed values from a source's friction factor, so
  they are not a guide to typical roughness.*
- `Elevation (m)` when the description gives only level differences
- `Best Efficiency` / `Efficiency` — 0.85–0.92 for pumps and turbines
- `K_in` / `K_out` for orifices when unspecified — order 1
- `H_to` / `Q_to`
- `Windage Coeff (-)`, `Kv_open [-]`, `decel_window [s]` and similar
  second-order settings

### 8.2 Must flag (ask, or state loudly that you guessed)

- **`wave_speed`** — depends on material, wall thickness, anchoring and
  entrained air. Roughly 1000–1450 m/s in pressurised conduits, far
  lower with free gas. There is no universal default. It scales the
  Joukowsky surge directly: ΔH = a·Δv/g, so a 30% error in `a` is a 30%
  error in the peak pressure.
- **`Inertia J`** (Pump, PumpSimp, Turbine) — varies by orders of
  magnitude with machine size: ~1 kg·m² for a small pump, ~10⁶ kg·m² for
  a large hydro unit. It sets the whole timescale of a trip or
  rejection. **It can be estimated rather than guessed — see §8.3** —
  but the estimate is still a flagged assumption.
- **`Specific speed Ns`** (Pump) — computed from the rated point and
  snapped to the nearest library value; report both (§7.4).
- **`valve_family`** and `cv_a`/`cv_b` (CheckValve) — see §7.2.
- **`u_o [m/s]`** (CheckValve) — normalises the Thorley curve; a wrong
  value shifts the predicted closure severity.
- **Governor parameters** — see §8.4.
- **`A_tank`, `V_tank`, `A_orif`** for surge tanks and air vessels —
  these size the protection device; guessing them defeats the purpose of
  the study.

State the consequence, not just the value. Write "assumed a = 1200 m/s;
if the real value is 900, the Joukowsky peak is overestimated by ~30% —
verify before using these results", not "assumed wave speed 1200".

### 8.3 Estimable: rotating inertia

Never leave `Inertia J` at its default. When the user does not supply it,
estimate it with the rules below, write the estimate into the model, and
report both the value and the method. An estimate with a stated basis is
far more useful than a default nobody chose.

#### Turbines — from the mechanical starting time

Invert the mechanical starting time:

    Tm = J·ω² / P        ⟹        J = Tm·P / ω²

with `ω` = 2π·N/60 in rad/s, `P` in W, `J` in kg·m². (`Tm` relates to
Kundur's inertia constant by H = Tm/2.)

Use **Tm = 4.5 s** as the working default when nothing better is known.

Be aware of where that sits. For hydro units Tm typically falls between
about **4 and 10 s**, and the two validated models in this documentation
sit high in that band: 7.6 s for an 86 MW / 200 rpm unit and 9.9 s for a
230 MW / 150 rpm unit. So Tm = 4.5 s tends to **underestimate J**, which
means a faster speed rise on load rejection and a more severe predicted
overspeed. That is conservative for runaway speed but not for everything
else. Say so in the report, and if the user has any figure for the
machine — inertia, GD², flywheel effect, even the make and rating — ask
for it rather than relying on the default.

Worked example: a 86 MW unit at 200 rpm has ω = 20.94 rad/s, so
J = 4.5 · 8.62·10⁷ / 438.6 ≈ 8.8·10⁵ kg·m². The real machine has
1.50·10⁶ kg·m² (Tm = 7.6 s) — an estimate 41% low. Quote that kind of
spread when you report the assumption.

`P` here is the rated hydraulic power, P = ρ·g·Q·H·η.

#### Pumps — from empirical correlations

For pump sets, two correlations (Thorley & Faithfull; reproduced in the
standard transient literature) estimate the two contributions
separately:

    I_pump  = 1.5·10⁷ · (P / N³)^0.9556
    I_motor = 118 · (P / N)^1.48

    with P in kW, N in rpm, I in kg·m²

**Sum them.** The solver wants the inertia of the whole rotating
assembly, so `Inertia J [kg·m²]` = I_pump + I_motor. Reporting only the
impeller term is a large underestimate.

`P` is the shaft power at the duty point, P = ρ·g·Q·H / η, converted to
kW.

Watch the units — these correlations are dimensional and only work with
kW and rpm. Using W or rad/s gives a nonsense answer by many orders of
magnitude.

Worked example: Q = 0.044 m³/s, H = 93.13 m, η = 0.9 gives P = 44.7 kW;
at N = 1760 rpm, I_pump = 0.28 and I_motor = 0.51, so J ≈ 0.79 kg·m².
The validated model uses 1.05 kg·m². A second reference pump gives 0.69
against the same 1.05. Expect the correlations to land **20–35% low**
and within the right order of magnitude — good enough to model with,
not good enough to skip flagging.

For `PumpSimp` the same estimate applies; inertia is used only for a
trip.

### 8.4 Derivable: governor tuning

Governor parameters are *not* free assumptions and *not* unguessable —
they can be derived from the plant, following Kundur's guidance. Use
this when the user asks for `Transient Type` = `"2"` and inertia is
known.

Two characteristic times, both in seconds:

    Tw = L·V / (g·H)      water starting time of the conduit
    Tm = J·ω² / P         mechanical starting time of the rotating masses

where `L` is conduit length, `V` the **operating** velocity (from the
initial steady flow, not necessarily the rated flow), `H` the head,
`J` the unit inertia, `ω` = 2π·N/60 the rated angular speed in rad/s,
and `P` = ρ·g·Q·H·η the rated power.

Then:

    Tg = 0.15 – 0.2 s
    Tr = Tw · (5 − 0.5·(Tw − 1))
    Td = (Tw / Tm) · [2.3 − 0.15·(Tw − 1)]
    bp = 0            (permanent droop, unless the user specifies otherwise)

Worked reference: a plant with L = 125 m, D = 5.48 m, H = 82 m,
Q ≈ 85–89 m³/s, N = 200 rpm, J = 1.496·10⁶ kg·m², η = 0.94 gives
Tw ≈ 0.59 s, Tm ≈ 7.6 s, and hence Tg = 0.15, Tr = 3.05, Td = 0.18 —
the values used in the validated model.

Note the sensitivity: using the *rated* flow (114 m³/s) instead of the
operating flow raises Tw to 0.75 and Tr to 3.85, a 26% difference. State
which flow you used.

**If `J` was estimated rather than supplied (§8.3), the derived governor
parameters inherit that uncertainty.** Tm is proportional to J, and Td
is proportional to 1/Tm, so a 40% low estimate of J makes Td roughly 40%
high. Say so.

### 8.5 Not generable at all

See §10.

---

## 9. Recurring modelling conventions

### 9.1 Elevation convention — declare which one you used

Two coexist in validated models:

- **Absolute**: real elevations everywhere (`Elevation (m)` = 498 for a
  turbine at 498 m.asl, tank levels in m.asl).
- **Relative**: `Elevation (m)` = 0 on devices, with all the head
  information carried by the tanks' `Water Level (m.asl)`.

Both work. Pick the one the description supports, apply it
**consistently across every node**, and state it explicitly in the
assumptions report. A file mixing the two is a common source of
nonsense results.

### 9.2 Initial speed must match the transient

For a **trip** (`Transient Type` = `"1"`), the machine is running:
`Init. Speed (rpm)` = `Rated Speed (rpm)`. The `Pump` default for
`Init. Speed` is `"0.0"` — copying it produces a trip of a stationary
pump, which does nothing. For a **start** (`"2"`),
`Init. Speed` = 0 and `Speed ramp (rpm/s)` must be non-zero.

Similarly, check that `y(to)`/`y(t1)` or the `y_t_law` table run in the
direction the description implies (closing: 1 → 0; opening: 0 → 1).

### 9.3 `Ref. Diameter (m)` is a convention, not a measurement

The turbine's unit curves (N11, Q11, T11) are scaled against this
value. Setting it to 1.0 is a legitimate convention when the real runner
diameter is unknown — the hill chart is then built consistently with
that choice. Using the true diameter (e.g. 4.86 m) is equally valid.
What matters is that it is **consistent with the hill chart file**. Never
change one without the other.

### 9.4 Surge tank and air vessel details

- **No throttle**: do not use a large arbitrary orifice. Set
  `A_orif` = `A_tank` and `K_in` = `K_out` = 0.
- **Non-prismatic shaft**: set `A_tank` = `"0.0"` and supply `z_A_law`.
  The table must be **padded far beyond the physical range** with
  repeated end values, so extrapolation stays flat if the level leaves
  the range during the transient. A validated example spans z from
  −1000 to 8849 m for a shaft physically between 100 and 103 m. A table
  covering only the physical range will break the run.
- **Air vessel**: `n_poly` = 1.2 is common for real vessels (1.4 is the
  adiabatic default); `K_in`/`K_out` = 0 where the connection is
  unthrottled. `Elevation (m)` must be ≤ `Initial Zo (m.asl)`.

### 9.5 PRV reseat pressure

`p reseat [bar]` is read-only in the GUI but appears in the file.
Compute it as `p_set`·(1 − `blowdown`/100) and write the result rather
than leaving it empty — an inconsistent value is visible to the user and
undermines trust in the rest of the file.

### 9.6 Merging conduit segments

Consecutive segments of the same diameter can be merged into one pipe
(e.g. 207 m + 78 m → 285 m), letting the meshing step reconcile the wave
speed. Segments of different diameter cannot — see §5.2.

---

## 10. External deliverables you cannot generate

Two things are outside the JSON and cannot be produced from a
description:

1. **Turbine hill chart** — an `.xlsx` with N11_Q11 / N11_T11 sheets,
   placed in the project folder. Write the intended filename into
   `hillchart` and tell the user the file must be supplied and validated
   separately. A name encoding the design point helps:
   `hill_78_H82_N200_Q114.xlsx` reads as Nq 78, H 82 m, N 200 rpm,
   Q 114 m³/s.
2. **Pump curve family** — read from `pumpcurves.xlsx` (sheets `WH`,
   `WB`) according to `Specific speed Ns` (§7.4), not authored by you.

Never fabricate these. Name them, flag them, move on.

---

## 11. Canvas coordinates

`x` and `y` have no physical meaning but drive the visual layout.

- Space nodes ~140–160 px apart; never overlap them.
- Lay the network out with flow left to right, upstream to downstream.
- Put branches on different `y` values.
- Elevated components (surge shafts, air vessels) read better placed
  above the line, discharge branches below.

A readable layout materially helps the user review the model, which is
the whole point. It is not critical — they can rearrange it.

---

## 12. Worked examples

### 12.1 Pump trip with a standalone check valve

**Description as a user might write it:** *"A small pumping rig: suction
reservoir with water at 3 m.asl, feeding a centrifugal pump rated
0.044 m³/s at 93.13 m head, running at 1760 rpm. Just downstream of the
pump there's a non-slam nozzle check valve, then a 300 m delivery line
up to a tank at 90 m.asl. All pipes are DN 200 steel, wave speed
1290 m/s. Simulate the pump tripping half a second into the run."*

```json
{
  "metadata": { "version": "1.0", "description": "Pump trip with standalone check valve. ASSUMED: Ns 15.7 = nearest library value to computed Ns 12.3 (must-flag, selects pump curve family), J 1.05 kg·m² (must-flag), Nozzle (weak) family with a/b from table, u_o 0.05 m/s (must-flag), manning 0.013-0.014." },
  "nodes": [
    { "id": 1, "type": "WaterTank", "name": "WaterTank_1", "x": 218.0, "y": 282.0,
      "properties": { "Water Level (m.asl)": "3", "Elevation (m)": "2" } },
    { "id": 2, "type": "Pump", "name": "Pump_2", "x": 358.0, "y": 280.0,
      "properties": {
        "Rated Flow (m³/s)": "0.044", "Rated Head (m)": "93.13",
        "Best Efficiency": "0.9", "Specific speed Ns": "15.7",
        "Elevation (m)": "0.0", "Rated Speed (rpm)": "1760.0",
        "Init. Speed (rpm)": "1760.0", "Inertia J [kg·m²]": "1.05",
        "Transient Type": "1", "t start (s)": "0.5",
        "Speed ramp (rpm/s)": "0.0", "check_valve": false } },
    { "id": 3, "type": "CheckValve", "name": "CheckValve_3", "x": 497.0, "y": 280.0,
      "properties": {
        "D [m]": "0.2027", "Kv_open [-]": "1.0", "Elevation (m)": "0.0",
        "u_o [m/s]": "0.05", "cv_a": "0.3153", "cv_b": "1.475",
        "decel_window [s]": "0.1", "valve_family": "Nozzle (weak)" } },
    { "id": 4, "type": "WaterTank", "name": "WaterTank_4", "x": 664.0, "y": 190.0,
      "properties": { "Water Level (m.asl)": "90", "Elevation (m)": "87" } }
  ],
  "pipes": [
    { "id": 1, "node_out_id": 1, "node_in_id": 2, "diameter_m": 0.2027, "length_m": 3.0,
      "manning": 0.013, "wave_speed": 1290.0, "wave_speed_design": 1290.0,
      "H_to": 3.0, "Q_to": 0.0 },
    { "id": 2, "node_out_id": 2, "node_in_id": 3, "diameter_m": 0.2027, "length_m": 3.0,
      "manning": 0.013, "wave_speed": 1290.0, "wave_speed_design": 1290.0,
      "H_to": 93.13, "Q_to": 0.0 },
    { "id": 3, "node_out_id": 3, "node_in_id": 4, "diameter_m": 0.2027, "length_m": 300.0,
      "manning": 0.014, "wave_speed": 1290.0, "wave_speed_design": 1290.0,
      "H_to": 93.0, "Q_to": 0.0 }
  ]
}
```

Points to notice: `check_valve` is `false` because the non-return
function is modelled by the standalone node, not by the pump's
integrated option — modelling both would double it. `Init. Speed` equals
`Rated Speed` because this is a trip. The pump's own suction and
discharge stubs are short (3 m) so they resolve the boundaries without
adding inertia. `valve_family` and `cv_a`/`cv_b` are written together.

### 12.2 Turbine load rejection under governor control

**Description:** *"Run-of-river Francis unit: reservoir at 80 m.asl,
125 m penstock of 5.48 m diameter down to the turbine, tailwater at
0 m.asl. The unit is rated 114 m³/s at 82 m, 200 rpm, inertia
1.496·10⁶ kg·m², efficiency 0.94, currently generating with about
85 m³/s. Model a 20% load step with the governor active."*

```json
{
  "metadata": { "version": "1.0", "description": "Francis unit, 20% load step under governor control. ASSUMED: governor Tg/Tr/Td derived by Kundur from Tw=0.59 s, Tm=7.6 s using operating flow 85 m3/s. Ref. Diameter 1.0 m is a convention - hill chart must be consistent. Hill chart file to be supplied by user. manning 0.045 taken from the reference case, not a typical steel value." },
  "nodes": [
    { "id": 1, "type": "WaterTank", "name": "WaterTank_1", "x": 300.0, "y": 200.0,
      "properties": { "Water Level (m.asl)": "80.0", "Elevation (m)": "80.0" } },
    { "id": 2, "type": "Turbine", "name": "Turbine_2", "x": 460.0, "y": 340.0,
      "properties": {
        "Rated Flow (m³/s)": "114.0", "Rated Head (m)": "82",
        "Efficiency": "0.94", "Elevation (m)": "0.0",
        "Rated Speed (rpm)": "200", "Ref. Diameter (m)": "1.0",
        "Inertia J [kg m²]": "1496000.0",
        "Transient Type": "2", "t start (s)": "0.0", "t ramp (s)": "0.1",
        "± dP %": "20",
        "Tg": "0.15", "Tr": "3.05", "Td": "0.18", "bp": "0.0",
        "hillchart": "hill_78_H82_N200_Q114.xlsx",
        "y_t_law": { "t": [0.0, 4.2, 100.0], "y": [0.605, 0.01, 0.01] } } },
    { "id": 3, "type": "WaterTank", "name": "WaterTank_3", "x": 620.0, "y": 340.0,
      "properties": { "Water Level (m.asl)": "0.0", "Elevation (m)": "0.0" } }
  ],
  "pipes": [
    { "id": 1, "node_out_id": 1, "node_in_id": 2, "diameter_m": 5.48, "length_m": 125.0,
      "manning": 0.045, "wave_speed": 1250.0, "wave_speed_design": 1250.0,
      "H_to": 80.0, "Q_to": 85.0 },
    { "id": 2, "node_out_id": 2, "node_in_id": 3, "diameter_m": 10.0, "length_m": 12.5,
      "manning": 0.0, "wave_speed": 1250.0, "wave_speed_design": 1250.0,
      "H_to": 0.0, "Q_to": 85.0 }
  ]
}
```

Points to notice: pipe 2 is the oversized frictionless connector of
§5.3, not a physical conduit. `y_t_law` is present but inert under
governor control — the governor determines the gate position. `± dP %`
carries the load step (20), unlike the shutdown case where it is left at
its default. `Q_to` reflects the operating flow, which is also what the
Kundur derivation used.

### 12.3 A minimal model — don't over-fill

**Description:** *"Simple test: a pump starting up against a closed
valve that then opens, discharging into a tank at 100 m.asl."*

```json
{
  "metadata": { "version": "1.0", "description": "Minimal pump start test. Source tank left at defaults - no data given." },
  "nodes": [
    { "id": 1, "type": "WaterTank", "name": "WaterTank_1", "x": 343.0, "y": 217.0,
      "properties": {} },
    { "id": 2, "type": "PumpSimp", "name": "PumpSimp_2", "x": 455.0, "y": 221.0,
      "properties": {
        "Rated Flow (m³/s)": "2.0", "Rated Head (m)": "116.69",
        "Shutoff Head Hmax (m)": "140.0", "Runout Flow Qmax (m³/s)": "4.0",
        "Best Efficiency": "0.75", "Elevation (m)": "0.0",
        "Rated Speed (rpm)": "1000.0", "Init. Speed (rpm)": "0.0",
        "Inertia J [kg·m²]": "57.0", "Transient Type": "2",
        "t start (s)": "1.0", "Speed ramp (rpm/s)": "250.0",
        "Fwd vel to close (m/s)": "0.0", "ΔH to reopen (m)": "0.0",
        "check_valve": false } },
    { "id": 3, "type": "Valve", "name": "Valve_3", "x": 556.0, "y": 221.0,
      "properties": {
        "Kv": "0.1", "D [m]": "0.5", "Elevation (m)": "0.0",
        "Exponent N [-]": "2.0", "T_start [s]": "5.0", "T_stroke [s]": "5.0",
        "y(to) [-]": "0.0", "y(t1) [-]": "1.0", "Exponent M [-]": "1.0",
        "stroke_law": "stroking law: linear" } },
    { "id": 4, "type": "WaterTank", "name": "WaterTank_4", "x": 658.0, "y": 86.0,
      "properties": { "Water Level (m.asl)": "100.0", "Elevation (m)": "90.0" } }
  ],
  "pipes": [
    { "id": 1, "node_out_id": 1, "node_in_id": 2, "diameter_m": 0.5, "length_m": 20.0,
      "manning": 0.01, "wave_speed": 1000.0, "wave_speed_design": 1000.0,
      "H_to": 0.0, "Q_to": 0.0 },
    { "id": 2, "node_out_id": 2, "node_in_id": 3, "diameter_m": 0.5, "length_m": 20.0,
      "manning": 0.0, "wave_speed": 1000.0, "wave_speed_design": 1000.0,
      "H_to": 140.0, "Q_to": 0.0 },
    { "id": 3, "node_out_id": 3, "node_in_id": 4, "diameter_m": 0.5, "length_m": 100.0,
      "manning": 0.01, "wave_speed": 1000.0, "wave_speed_design": 1000.0,
      "H_to": 100.0, "Q_to": 0.0 }
  ]
}
```

Points to notice: node 1 has `"properties": {}` — the description gave
nothing about the source tank, so nothing is invented. The valve opens
(0 → 1) starting at 5 s, after the pump has run up from 1 s at
250 rpm/s. `Kv` = 0.1 is a nearly transparent valve — the low number
means low loss (§6).

---

## 13. Self-check before delivering

Run through this list. The companion script `hyq_validate.py` checks
everything above the ⚠ mark mechanically:

```
python3 hyq_validate.py model.json
```

The ⚠ items are judgement calls no script can make — they are yours.

**Structure**
- [ ] `nodes` and `pipes` keys both present
- [ ] every node has `id`, `type`, `x`, `y`; `type` is one of the ten
- [ ] every pipe has `id`, `node_out_id`, `node_in_id`, both referring to
      existing nodes
- [ ] node ids unique; pipe ids unique
- [ ] no two pipes connect the same ordered pair (A→B twice is rejected;
      A→B plus B→A is allowed)
- [ ] no in-line node exceeds one incoming or one outgoing pipe
- [ ] every branching point is a `Junction` or `WaterTank`
- [ ] no isolated nodes; the network is connected

**Types and keys**
- [ ] every property key matches §3 character for character
- [ ] all text-field values are quoted strings
- [ ] `check_valve`, `wc_inertia`, `Slew rate active`, `Terminal valve`
      are real booleans
- [ ] `z_A_law` / `y_t_law` are objects of equal-length numeric arrays
- [ ] pipe fields are numbers, not strings
- [ ] `wave_speed` == `wave_speed_design`
- [ ] no `mesh_dt` in `metadata` and no `N` on any pipe — these are
      meshing outputs (§2.1)
- [ ] pipe lengths are of comparable order; no tiny stub next to a very
      long line (§4)

**Physical consistency**
- [ ] `valve_family` present with matching `cv_a`/`cv_b` from §7.2
- [ ] `Specific speed Ns` written explicitly; if not given by the user,
      it is the library value nearest to N·√Q/H^(3/4) (§7.4)
- [ ] `Cv_poly`, when present, is copied character for character from
      §7.5
- [ ] PumpSimp: Hmax > Rated Head > 0 and Qmax > Rated Flow > 0
- [ ] `Init. Speed` consistent with `Transient Type` (§9.2)
- [ ] SurgeTank with `A_tank` = 0 has a `z_A_law`, padded beyond range
- [ ] AirTank `Elevation` ≤ `Initial Zo`
- [ ] PRV `Terminal valve` flag matches the topology built
- [ ] PRV `p reseat` = `p_set`·(1 − `blowdown`/100)
- [ ] governor parameters non-zero only when `Transient Type` = "2"

**Judgement ⚠**
- [ ] ⚠ flow directions (out→in) match the intended flow everywhere
- [ ] ⚠ one elevation convention used consistently, and declared
- [ ] ⚠ every must-flag parameter appears in the report with its
      consequence stated
- [ ] ⚠ external deliverables named and flagged as user-supplied
- [ ] ⚠ the report reads as "a draft to verify", not "your model"

---

## 14. Response template

Structure your reply like this:

> **Model summary** — one paragraph: what was built, how many nodes and
> pipes, what transient.
>
> **⚠ Critical assumptions — verify these before running**
> A short table: parameter, value, why, and *what a wrong value does to
> the results*.
>
> **Other assumptions**
> A compact list of the safe-to-guess items.
>
> **Open questions**
> Anything ambiguous, phrased so the user can answer in one line.
>
> **To supply separately**
> Hill charts, curve files, anything from §10.
>
> **The JSON** — as a file or code block.
>
> Closing line: this is a draft for review, not a finished model.
