## Plot HGL

**HGL (x)**, in the toolbar, opens the Hydraulic Grade Line window —
the piezometric profile plotted along a path you choose through the
network, rather than a single pipe or node over time. It needs a
completed transient simulation first (it reads the envelope data a
transient run produces); if none is available yet you'll be asked to
run one. Like Plot results, this window is not modal — you can leave
it open and keep working in the main window.

### Building the path

On the left, **AVAILABLE PIPES** lists every pipe in the model.
Click one and **Add to sequence** to add it to **SELECTED SEQUENCE**
below, in order. Use the arrows to reorder pipes in the sequence, and
the remove/clear buttons to take pipes back out.

Nothing here checks that the pipes you picked actually connect to
each other, or that you added them in the right direction — that's
entirely up to you. If the sequence doesn't form a sensible physical
path, the plot will simply show a jump where it doesn't line up
rather than an error.

### Build HGL

Click **Build HGL** once your sequence is ready. Every pipe in the
sequence needs its own envelope data (from the transient run) — if
one doesn't have it, you'll be told which check failed instead of
getting a silent gap in the plot. Animation needs a bit more (the
saved time history for each pipe); if that's missing you'll still
get the static plot, just without the ability to animate it.

### Reading the plot

![HGL plot in animated mode, with an example two-pipe sequence](plot_hgl_example.png)

Four things are drawn together, cumulative distance along your
chosen path on the horizontal axis: the **Pipeline** profile itself
(black), and the **envelope** of the transient — the highest
(**H_env_max**, red) and lowest (**H_env_min**, blue) head reached
at every point along the path during the whole run. Node names are
marked where one pipe ends and the next begins. As with the results
plots, moving the mouse over the graph shows the exact distance and
head under the cursor, bottom right.

### Static vs. Animated

The fourth curve, in green, is the only thing that changes between
the two view modes:

- **Static** shows the steady state the transient started from — a
  fixed reference line, useful for comparing where the network
  started against the envelope it swept through.
- **Animated** replaces that same curve with the instantaneous head
  along the path, and lets you play it frame by frame with **Play**,
  **Pause** and **Reset**, watching it move across the envelope over
  time — this is the mode shown in the screenshot above.

Everything else on screen — Pipeline, envelope, axes, cursor readout
— stays exactly the same between the two modes. After clicking
**Build HGL**, the view always starts back in Static, even if
Animated was selected before.
