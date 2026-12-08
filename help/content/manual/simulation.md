## Simulation

**RunSim**, in the toolbar, runs the actual transient simulation —
the full elastic pipe model (Method of Characteristics), the one
that captures pressure waves rather than just the settled flow.
Before it can start, you need a valid mesh and an accepted steady
state: see Meshing and Stabilization if either is missing, RunSim
will tell you which one and refuse to start.

### Simulation parameters

The dialog header repeats the parameters the run will use:
simulation time, time step, how often results are saved, density
and gravity. These come from the Simulation control and Fluid
properties groups in the right panel — check them there before
running if you want to change any of them (time step is normally set
for you by Mesh, see Meshing).

### Watching it run — the live plot

You can optionally watch one quantity update live while the
simulation runs. To set this up beforehand, go to the Output plots
group in the right panel: pick a pipe or a node from its dropdown,
then turn on the small option right next to that dropdown — only one
of the two (pipe or node) can be active at a time.

![transient run with a live plot of a valve's head loss](simulation_run.png)

What gets plotted depends on what you picked: for most node types
it's the head at that node; for a Valve specifically it's the head
loss across it, labeled `ΔHv` (that's what you see in the screenshot
above, for a valve called Valve_3); for a pipe, it's the head at its
upstream end. If you don't select anything, the run still works —
you just won't see a live plot.

As with Stabilization, you can **Pause**, **Resume**, or **Stop**
the run while it's going.

### Accept and Close — they do different things here

Numerical results (the head and flow history for every pipe and
node) are saved as the simulation progresses, regardless of whether
you click Accept or Close afterwards — you don't need Accept for
your results to be kept.

**Close** is what you'll normally click once a run finishes: it ends
the dialog, your results stay saved, and the steady state you
started from is left untouched — so you can run another transient
from the same starting point later.

**Accept** does something different here than it does after
Stabilization: it overwrites the model's steady state with the
state at the *end* of this transient run (you'll get a confirmation
asking before it does this). That's not the usual thing to do — only
use it if you deliberately want the next transient to continue from
where this one left off, for example to simulate a second event
happening right after the first one.
