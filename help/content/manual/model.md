## Building a Model

A model is a set of nodes connected by pipes. This section covers
how to create, connect, edit and delete them. What each node type
actually represents, and what its properties mean, is covered in
that node's own help page — accessible from Component Help.

### Adding a Node

Right-click anywhere on empty canvas to get a menu with all the
available node types.

![context menu to add a node](model_add_node.png)

Pick one and it's placed where you right-clicked. Nodes are numbered
automatically as you add them — the number under each node is its
ID, used later for Join by ID and for referencing nodes in error
messages.

The Paste node entry at the top of that menu stays greyed out until
you have copied something. See Copying a node below.

### Copying a node

Setting up two identical turbines means filling in the same dialog
twice. Instead, copy the first one.

Right-click the node and choose **Copy**, then right-click empty
canvas where you want the copy and choose **Paste node**. The copy
lands where you clicked and is left selected, so you can see what
just appeared. It stays in memory, so you can paste it again.

**Duplicate**, in the same node menu, does both steps at once and
places the copy slightly down and to the right of the original.

All properties are copied, including tabulated laws such as a surge
tank's A(z) or a valve's y(t). The ID is not: the copy gets the next
free number, because the ID is what identifies the node to the mesh
and the solver. Connections are not copied either, so the copy
arrives unconnected and you join it up like any other node.

The name follows the original. If you never renamed it, the copy
simply gets its own automatic name. If you did rename it, the copy
keeps that name with `_copy` appended.

Pasting changes the network, so the mesh and the steady state are
marked invalid and will need to be rebuilt.

The copy is remembered until you start, open or close a model. It is
deliberately not carried between projects, because a turbine's
hillchart file is stored as a name relative to the project folder
and would not be found in a different one.

### Connecting two nodes

**Interactively:** right-click the node you want to connect *from*
and choose **Join to…**. A dashed red line follows your cursor —
click the destination node to complete the connection, or right-click
empty canvas to cancel.

![join to in progress, and the node context menu](model_join_to.png)

**By ID:** the **Join by ID** button in the toolbar opens a small
dialog with two fields, origin ID and destination ID — useful when
the two nodes are far apart or overlapping on the canvas and clicking
them directly is awkward. No image needed here: it's just two number
fields and OK/Cancel.

A connection can fail, with a message explaining why:

- a node can't connect to itself;
- the same two nodes can't be connected twice in the same direction;
- each node type has a limit on how many pipes can go in and out of
  it — most node types allow exactly one pipe in and one out, while
  Water Tank and Junction allow any number of connections.

### Editing a node or a pipe

Double-click a node or a pipe to open its properties dialog. Every
properties dialog follows the same layout: a header with the
name/ID, one or more tabs with the actual fields, and a footer with
**Help** (opens this node's or pipe's help page), **Ok** and
**Close**.

![example node properties dialog](model_node_dialog.png)

![example pipe properties dialog](model_pipe_dialog.png)

The tabs and fields shown are specific to each node type (for
example a Valve has different tabs than a Water Tank) — see
Component Help for what each field means.

### Showing data on the canvas

Opening a dialog to check one number is tedious when you are reading
a whole layout. The **Data** button in the toolbar puts the main
figures next to the elements themselves.
Click the button to switch the labels on and off. Click the small
arrow next to it for a menu with **Pipe data** and **Node data**,
which can be ticked independently, so you can show pipe figures
alone, node figures alone, or both. The first time you switch the
labels on, both are shown. Unticking both is the same as switching
the button off. The same two entries are also in the **View** menu.
Labels keep the same size on screen whatever the zoom, so they stay
readable when you zoom out to look at the whole network. Drag a
label to move it out of the way. Once it is far enough from its
element, a dashed line is drawn to show what it belongs to. To put
one back, right-click the node or pipe and choose **Reset label position**

Labels are a view, not part of the model. They are never written to
the project file, and the positions you drag them to last for the
session only.

Pipes show length, diameter and wave speed. A Water Tank shows its
water level, and a Junction its nodal flow, but only when that flow
is not zero. A Valve shows diameter and Kv, or Cv = f(y) when a Cv
polynomial is defined instead, because in that case a single Kv is
not what governs the valve. A Check Valve shows diameter and its
open-position loss coefficient, written as transparent when it is
zero.

Pumps and turbines show rated head, flow and speed, plus power. A
Pump adds its specific speed; a simplified pump adds the shutoff
head and runout flow that close the characteristic parabola; a
Turbine adds efficiency and the hillchart file, if one is selected.

A Surge Tank shows tank and orifice areas and the Kin/Kout pair,
with the area written as `At = f(z)` when the A(z) table is in use.
An Air Tank shows the same, plus initial air volume and polytropic
index. A PRV shows Kv_max, set pressure and blowdown.

Power is not one of the fields you type in. It is worked out from
the rated flow and head, absorbed at the shaft for pumps and
delivered at the shaft for turbines, and shown in kW, switching to
MW above 1000 kW.

Fields that are empty, or that don't contain a number, are left out
of the label rather than shown as blanks. If a node has nothing to
show at all, no label appears for it. Labels follow their element
when you move it, and update when you change a value and press Ok.

![data labels shown on the canvas](model_labels.png)


### Deleting a node or a pipe

Right-click a node and choose **Delete** (same menu as Join to…,
shown above), or right-click a pipe and choose **Delete Pipe**

You can also select an element and press Del, or Backspace. Click a
node or a pipe to select it — a selected pipe turns red — and
ctrl-click to select more than one. During a Join to… the Del key
cancels the connection instead of deleting anything.

Deleting a node also removes the pipes connected to it, along with
their lengths, diameters and wave speeds. Because there is no undo,
pressing Del is confirmed first whenever more than one element would
go. Deleting a single pipe, or a node with nothing attached, happens
straight away.
