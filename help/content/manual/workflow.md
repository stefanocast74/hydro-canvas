# Workflow

This section summarizes the sequence of steps to run a simulation, once
the model is built: **Meshing → Stabilization (Init State) → Run
Transient**. Each step is explained in detail in its own section — this
page focuses on the order and on the pitfalls that connect them.

## 1. Meshing

Run the mesh before doing anything else. It discretizes every pipe and
sets the simulation time step. See *Meshing* for how Auto and Free mode
differ.

Watch out: any change to a pipe's length or design wave speed after
meshing makes the mesh invalid, and it must be run again before you can
continue.

## 2. Stabilization (Init State)

Run stabilization to bring the model to a steady state. When the
residual (epsilon_Q) has settled to an acceptably small value, use
**Accept** to take an explicit snapshot of that steady state.

This step is not optional: without an accepted steady state, the
transient run refuses to start.

## 3. Run Transient

Once the steady state has been accepted, launch the transient run. If
you want to follow the evolution of a specific node while the
simulation runs, select it from the live-graph combo box first —
nothing is plotted live unless a node is selected there.

## Things that invalidate or alter the steady state

- **Editing a node or pipe after accepting the steady state invalidates
  it.** Any change confirmed from a node or pipe dialog clears the
  accepted steady state, regardless of which field was changed — you
  will need to run stabilization and accept again before the transient
  can start.
- **Accepting after a Transient run overwrites the steady state.**
  Unlike Accept during Stabilization, using Accept once a Transient run
  has finished replaces the previously accepted steady state with the
  end-of-run state. Keep this in mind if you plan to run another
  transient afterward starting from the same initial condition.

## What is epsilon_Q

epsilon_Q is the residual used to judge whether the model has reached a
steady state during stabilization. See *Stabilization* for how it is
computed and displayed on the log plot.
