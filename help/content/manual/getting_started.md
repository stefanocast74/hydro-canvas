## Getting Started

The main window has four areas: a toolbar along the top, the canvas
where you build the model, a panel on the right with simulation
settings and live output, and a status bar at the bottom.

![the four areas of the main window](getting_started_overview.png)

### Toolbar

File actions (New, Open, Save, Save as, Close) plus the main
workflow actions: Join by ID, Mesh, InitState, RunSim, Plot f(t),
HGL (x), and this Manual. Each of these is covered in its own
section — see I/O for the file actions, and Meshing, Stabilization,
Simulation, Plot results, Plot HGL for the rest.

### Canvas

This is where the model lives — nodes and the pipes connecting them.

- **Right-click empty canvas** — add a new node.
- **Right-click a node** — join it to another node, among other
  actions.
- **Right-click a pipe** — delete it.
- **Double-click a node or pipe** — open its properties.
- **Scroll wheel** — zoom in and out.

How to actually build up a model — which node types exist, how
connections work — is covered in Building a model.

### Right panel

Always visible, split into four groups:

- **Simulation control** — simulation time, time step, and how often
  results are saved. Covered in Simulation.
- **Fluid properties** — gravity, density, and ambient pressure used
  throughout the model.
- **Output plots** — pick a pipe or a node to follow live while a
  simulation runs. Covered in Plot results.
- **Messages** — a running log of what the app is doing (warnings,
  confirmations, simulation progress). Can be cleared with the trash
  icon in its corner.

### Status bar

Shows the current file path once a project is open, save
confirmations, and other short status messages as you work.
