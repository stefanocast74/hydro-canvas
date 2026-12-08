# Third-party components

Hydro-Canvas is released under the MIT License (see `LICENSE`).
It uses the following third-party packages, each under its own license.
The source distribution on GitHub does **not** include these packages:
they are installed separately (`pip install -r requirements.txt`).

| Package | License | Homepage |
|---|---|---|
| Qt for Python (PySide6) and the Qt libraries | LGPL-3.0 | https://www.qt.io/qt-for-python |
| pyqtgraph | MIT | https://www.pyqtgraph.org |
| NumPy | BSD-3-Clause | https://numpy.org |
| SciPy | BSD-3-Clause | https://scipy.org |
| pandas | BSD-3-Clause | https://pandas.pydata.org |
| openpyxl | MIT | https://openpyxl.readthedocs.io |

## Binary distribution (executable)

When Hydro-Canvas is distributed as a packaged executable, these
packages are redistributed with it, and their license texts must be
shipped alongside it. In particular, for PySide6/Qt (LGPL-3.0):

- the Qt and PySide6 libraries are included as separate, unmodified
  shared libraries (one-folder build), so that users can replace them
  with a compatible version;
- the full text of the LGPL-3.0 and GPL-3.0 licenses is included;
- the version of PySide6/Qt used and the location of its source code
  (https://download.qt.io/official_releases/QtForPython/) are stated.

The license texts of all bundled packages are found in their
`*.dist-info` folders and are copied into the executable's
distribution folder at build time.
