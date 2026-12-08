## Plot results

**Plot f(t)**, in the toolbar, opens the Simulation Results window —
every quantity plotted here against time. It's enabled once you've
run at least one simulation, and it's not modal, so you can leave it
open and keep working in the main window at the same time.

### Picking a pipe or a node

The left side lists every pipe, and below it every node whose type
has something to plot: **Pump, Valve, SurgeTank, Turbine, PRV,
AirTank**. Water Tank and Junction don't appear in this list — there
is nothing plotted for them here.

Click a pipe or a node to select it — like elsewhere in the app,
only one can be selected at a time, picking one clears the other.
If an entry shows a ⚠, there's no data for it yet, usually because
it was added to the model after the last time you ran a simulation.

### Choosing a quantity

The **Quantity** dropdown updates to match what you selected, and
picks its first entry automatically so you see a plot right away.

For a **pipe**, the same four quantities are always available — H,
Q, V, p_rel — and each one always plots **two curves**, one for
each end of the pipe (labeled with the names of the nodes at each
end), not just one:

![pipe example with two curves, upstream and downstream](plot_results_pipe_example.png)

For a **node**, the list depends on its type — a Turbine offers
different quantities than a Valve, for instance — including, for
Pump and Turbine, a combined "Adimensional" option that plots
several normalized quantities together on the same axes:

![node example, turbine adimensional quantities](plot_results_node_example.png)

What each quantity actually means physically is covered in that
node's or pipe's own help page — Component Help.

### Reading the plot

Move the mouse over the plot and a crosshair follows it; the bottom
right corner shows the exact time and value under the cursor. You
can also zoom and pan with the mouse, same as other plots in the
app.

### Export .xlsx

Once something is plotted, **Export .xlsx** becomes available. It
saves exactly what's currently shown — a time column plus one column
per curve — to an Excel file. The suggested file name already
encodes the project, the element, the quantity and a timestamp, and
the suggested folder is the project folder (see I/O), so you can
just confirm and go, or pick a different name or location if you
prefer.
