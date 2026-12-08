"""
collect_licenses.py - raccoglie i testi di licenza delle librerie incluse
nell'eseguibile di Hydro-Canvas, in una cartella da mettere nello zip.

Uso (dal Prompt dei comandi, con lo stesso Python usato per la build):

    py -3.10 collect_licenses.py "C:\\percorso\\Hydro-Canvas\\licenses"

Per ogni libreria copia i file LICENSE / COPYING / NOTICE presenti nella
sua cartella *.dist-info, in una sottocartella <nome>-<versione>.
Scarica inoltre da gnu.org i testi completi di LGPL-3.0 e GPL-3.0,
richiesti dalla licenza di Qt / PySide6.
Lo script non modifica nulla fuori dalla cartella indicata.
"""
import sys
import shutil
import urllib.request
from pathlib import Path
from importlib import metadata

# Librerie usate da Hydro-Canvas e loro dipendenze incluse nell'exe.
PACKAGES = [
    "PySide6", "PySide6_Essentials", "PySide6_Addons", "shiboken6",
    "pyqtgraph",
    "numpy",
    "scipy",
    "pandas", "python-dateutil", "pytz", "tzdata", "six",
    "openpyxl", "et_xmlfile",
]

GNU_TEXTS = {
    "LGPL-3.0.txt": "https://www.gnu.org/licenses/lgpl-3.0.txt",
    "GPL-3.0.txt":  "https://www.gnu.org/licenses/gpl-3.0.txt",
}

KEYWORDS = ("LICEN", "COPYING", "NOTICE")


def license_files(dist):
    """(percorso assoluto, percorso relativo) di ogni file di licenza.
    Il relativo serve a non sovrascrivere file omonimi: numpy e scipy
    hanno un LICENSE per ciascuna libreria interna."""
    for f in dist.files or []:
        name = Path(str(f)).name.upper()
        if any(k in name for k in KEYWORDS) and not name.endswith(".PY"):
            path = Path(dist.locate_file(f))
            if path.is_file():
                yield path, Path(str(f))


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)

    missing = []
    for pkg in PACKAGES:
        try:
            dist = metadata.distribution(pkg)
        except metadata.PackageNotFoundError:
            print(f"  --  {pkg}: non installato, saltato")
            continue
        dest = out / f"{dist.metadata['Name']}-{dist.version}"
        found = list(license_files(dist))
        if not found:
            missing.append(f"{pkg} {dist.version}")
            print(f"  !!  {pkg} {dist.version}: nessun file di licenza trovato")
            continue
        for src, rel in found:
            target = dest / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, target)
        print(f"  ok  {pkg} {dist.version}: {len(found)} file")

    for fname, url in GNU_TEXTS.items():
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                (out / fname).write_bytes(r.read())
            print(f"  ok  {fname} scaricato")
        except Exception as e:
            missing.append(fname)
            print(f"  !!  {fname}: download non riuscito ({e}).\n"
                  f"      Scaricalo a mano da {url}")

    print(f"\nFatto. Cartella: {out}")
    if missing:
        print("Da sistemare a mano: " + "; ".join(missing))


if __name__ == "__main__":
    main()
