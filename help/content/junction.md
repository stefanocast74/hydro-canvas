# Junction

Simple mass-conservation node: any number of pipes meet here at a
single shared head, with an optional external flow added or
withdrawn at that point.

## Dialog parameters

| Field | Meaning |
|---|---|
| `Q_node (m³/s)` | External flow at the junction: positive = flow added into the network here (inflow), negative = flow withdrawn (outflow). Zero by default — a plain pipe-to-pipe connection with no extraction or injection. |
| `Elevation (m)` | Elevation of the junction node. |

There is only one tab for this node type — no Transient tab, no
maneuver, no table. `Q_node` is a fixed value for the whole run, not
a time-varying input.

## How it works

Unlike most other node types (limited to one pipe in and one pipe
out), a Junction can connect **any number of pipes**, in either
direction. All the pipes meeting at a Junction are forced to share
exactly one head value at that point, with mass conserved across
all of them plus the external flow.

Every connected pipe end carries forward its own known term from
the previous time step, exactly as described on the Pipe help page,
together with its own coefficient (gA/a for that pipe — again, see
the Pipe help page). Combining the known terms from every connected
pipe with mass conservation gives the junction's shared head
directly, in one step, with no iteration needed:

**H_junction = ( Σ (known term / coefficient), summed over every
connected pipe, + Q_node ) / Σ (1 / coefficient)**

Once this shared head is found, each pipe's own flow at its junction
end follows directly from that same pipe's characteristic equation —
so different pipes meeting at the same junction can (and generally
will) carry different flows, balanced overall by `Q_node`.

## Assumptions

- All pipes meeting at a junction share one common head — no local
 loss, elevation offset, or size-change loss is modelled between
 them beyond what each pipe already accounts for on its own.
- `Q_node` is constant for the entire simulation; there is no
 maneuver or time-table for it.
- Mass is conserved exactly at every step: total flow in always
 equals total flow out plus `Q_node`, with no storage at the
 junction itself (unlike a SurgeTank or AirTank, a Junction cannot
 accumulate volume).
