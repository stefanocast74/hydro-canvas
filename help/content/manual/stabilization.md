## Stabilization

Before you can run a real transient simulation, the model needs a
starting point: a flow and head value everywhere in the network that
is physically consistent with the boundary conditions you've set up
(tank levels, valve openings, pump speeds, and so on). Stabilization
is the step that finds this starting point. Click **InitState** in
the toolbar to run it. In the toolbar it's called "InitState", but
inside the dialog and in this manual it's also called "Steady
State" — same thing.

You need a valid mesh before you can run stabilization — if pipe
lengths or wave speeds have changed since the last time you meshed,
you'll be asked to mesh again first. See Meshing for why that
dependency exists.

### Why a separate step, and why "rigid column"

A full transient simulation (the one you'll eventually run with
RunSim) solves the elastic pipe equations with the Method of
Characteristics, which is fairly expensive and, more importantly, is
built to capture waves — fast pressure changes traveling along the
pipe. That's not what you want here: you don't care about waves yet,
you just want the flow the network settles into once everything has
had time to even out.

So stabilization uses a simpler model instead: it treats the water
in each pipe as a rigid, incompressible column and integrates its
equation of motion forward in time under the boundary conditions you
set up, with friction included but no elastic (wave) effects at all.
This is both simpler and cheaper than the full MoC model, and it's
the right tool for the job here, because what you're looking for is
just where the flows settle, not how they get there.

### Watching it converge

While stabilization runs, you'll see a live plot and a log, both
shown in the dialog below.

![stabilization run with epsilon_Q convergence plot](stabilization_run.png)

The plot tracks a quantity called **epsilon_Q**: at every step, it's
the sum, over all pipes, of how much the flow at the start of that
pipe changed compared to the previous step. In other words, it
measures how much the whole network is still changing, step to step.
Early on, while the flows are still adjusting, epsilon_Q is large.
As the network settles into its steady state, the flows stop
changing from one step to the next, and epsilon_Q drops — often
sharply, which is why the plot uses a logarithmic scale on the
vertical axis (you can see this as the steep drop in the screenshot
above). Once epsilon_Q is small, the model has essentially stopped
changing and can be considered converged.

While it's running you can **Pause** and **Resume**, or **Stop** it
early if you don't want to wait for the full run.

### Accept — don't skip this

This is the part that's easy to miss: finishing the run does **not**
by itself save anything. Once the run ends (or you stop it), the
**Accept** button becomes available. Clicking it takes a snapshot of
the current state — flow and head everywhere in the model — and
stores it as the official steady state for this model.

If you close the dialog without clicking Accept, nothing is saved.
The steady state is not "photographed", and the model still doesn't
have a valid starting point. If you then try to run a transient
simulation, it will refuse to start and ask you to run stabilization
first — even though you already did, because the result was never
accepted.

In practice: look at the epsilon_Q plot, make sure it has flattened
out at a small value (a converged run looks like the sharp drop in
the screenshot above, followed by a flat line), and only then click
**Accept**. If epsilon_Q hasn't flattened out yet, either let it run
longer or increase the simulation time and run it again — accepting
a state that hasn't actually converged just means starting your
transient from flows that are still drifting.

One more thing worth knowing: if you run stabilization again later
and accept a new steady state, any transient results you'd looked at
before (envelope plots, HGL, and so on) are tied to the *old* steady
state and are cleared — they no longer describe a state the model
is actually in.
