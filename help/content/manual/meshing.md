## Meshing

The simulation solves the pipe equations with the Method of
Characteristics (MoC) — see the Pipe help page for the full
derivation. MoC only works if, along every pipe, the grid spacing
and the time step satisfy

    Δx = a · Δt        (Courant number = 1)

exactly, on an integer number of segments. This can't just be
computed from what you typed in each pipe's `Wave Speed (m/s)`
field, because a single simulation has **one** shared time step
`Δt`, but every pipe generally wants a different one for its own
length and celerity. Meshing is the step that resolves this: it
picks a `Δt` and, for each pipe, a number of grid nodes `N`
consistent with it — either by slightly correcting the celerity
actually used (Auto), or by leaving celerities untouched and
flagging whatever grid misalignment results (Free).

This is also why a pipe's `Wave Speed (m/s)` is only ever a target:
see "Wave speed: target vs. actual" in the Pipe help page. Changing
it does nothing to the simulation until you mesh again.

### Running the mesh

Click **Mesh** in the toolbar. The model is checked first — every
pipe needs a non-zero length and wave speed — then the dialog opens
already showing an automatic solution.

### Auto mode

![Mesh dialog in automatic mode](meshing_auto.png)

The **master pipe** is picked automatically: the one with the
shortest natural transit time (length divided by target wave speed).
Starting from that pipe, the app searches for the smallest odd
number of nodes for it such that every other pipe's corrected wave
speed stays within tolerance (10% by default) of what you asked for
in its `Wave Speed (m/s)` field.

The table shows, per pipe: number of nodes, grid spacing `dx`, the
**corrected** wave speed actually used, and how far that correction
is from your target (`Δa %`). The **(-)/(+)** buttons next to
**Mesh refine** let you manually shrink or grow the master pipe's
node count — every other pipe recalculates immediately to match.

### Free mode

![Mesh dialog in free editing mode](meshing_free.png)

**Switch to free editing** unlocks the node count for every pipe
individually, and this can't be undone for the rest of that dialog
session. In this mode wave speed is **never** corrected — it stays
exactly what you typed. Instead, the shared `Δt` becomes the
smallest of every pipe's own natural time step, which guarantees the
Courant condition is respected everywhere by construction.

What free mode doesn't guarantee is exact grid alignment for pipes
that aren't the one setting that minimum `Δt`: their characteristic
lines don't necessarily land exactly on a neighbouring node. That's
not an instability — it's a loss of precision — and the table flags
it per pipe as `Δgrid %` instead of silently correcting it.

### Applying the result

Nothing is written to the model while the dialog is open — **Cancel**
always leaves everything untouched. **Apply** writes the node count
and wave speed for every pipe, and also fills in the **Time step
Δt (s)** field in the Simulation control panel with the resulting
`Δt` — you don't need to copy that number over by hand.

Because meshing depends on every pipe's length and target wave
speed, re-run it any time you change either of those — editing a
pipe's `Wave Speed (m/s)` and clicking OK on its dialog does not, by
itself, update the mesh.
