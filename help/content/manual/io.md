## I/O

A project is a single `.json` file containing the full model: every
node, every pipe, and their properties. There is no separate
database or hidden state — copying that one file is enough to move
or back up a project (curve files used by Pump and Turbine are the
one exception, see below).

![toolbar file actions](io_toolbar.png)

### New

Clears the canvas and starts an empty model. If the current model has
unsaved changes, you're asked whether to save first, discard them, or
cancel.

### Open

Opens a file picker restricted to `.json` files.

![open file dialog with json filter](io_open_dialog.png)

Open only works when no model is currently on the canvas. If a model
is already open, you'll get a warning asking you to close it first —
use Close, or New to clear the canvas.

### Save / Save as

**Save** writes to the file the project was opened from (or last
saved to). The first time you save a new, never-saved model, Save
behaves like Save as and asks you to choose a file.

**Save as** always asks for a file, even if the project already has
one — use it to save a copy under a new name or location without
overwriting the original.

### Close

Closes the current model and returns to an empty canvas, asking to
save unsaved changes first if there are any. You need to Close (or
New) before you can Open or drag in another file.

### Opening by drag and drop

You can also open a project by dragging a `.json` file onto the main
window. This follows the same rule as Open: it only works when no
model is currently open — drop is ignored otherwise.

### Project folder and curve files

The **project folder** is the folder that contains the currently open
`.json` file. Both Pump and Turbine nodes load their performance
curves from an `.xlsx` file that the app looks for **in that same
folder** — neither is selected through a general file picker outside
the project folder.

The two cases work slightly differently:

- **Pump**: the curve file must be named exactly `pumpcurves.xlsx`
  and sit in the project folder. The name is fixed — it can't be
  renamed.
- **Turbine**: the curve file (the hillchart) can have any name. The
  app looks at the `.xlsx` files present in the project folder and
  lists them as candidates to choose from for that turbine.

Keep curve files next to the project's `.json` file, in the same
folder — if they're in a different folder, they won't be found.

![project folder and curve files](io_project_folder.png)

If the project has never been saved yet, there is no project folder
to search yet — save the project first, then add the curve file(s).
See the Pump and Turbine help for what each curve file needs to
contain.

### Common file errors

Opening a file (via Open or drag and drop) can fail in a few
recognizable ways, each reported with a clear message instead of a
silent failure:

- The file isn't valid JSON, or can't be read at all.
- The file is valid JSON but doesn't look like a model — for example
  it's missing the parts that list nodes and pipes.
- A node or pipe entry inside the file is incomplete or refers to a
  connection that doesn't exist.

In all of these cases nothing partial is left on the canvas: the
model is reset to empty and you can try opening a different file.
