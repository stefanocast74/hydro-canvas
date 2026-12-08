# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Stefano Castagnoli

"""
valve_presets.py
----------------
Database of discharge-coefficient laws Cv(y) for the Valve node.

Convention (same as the Cv_poly field of NodeDialog):
    Q = A0 * Cv(y) * sqrt(2 g ΔH)
    Cv(y) = a1*y + a2*y^2 + ... + a5*y^5      (no constant term: Cv(0) = 0)
    y = stroke fraction, 0 = closed, 1 = fully open
        (rotary valves: y = θ / 90°)
    A0 = reference area = pipe/nominal bore area (D [m] of the node)

Coefficients: degree-5 polynomial fits of Cv = 1/sqrt(K), with K digitized from
    Thorley, A.R.D. (2004). Fluid Transients in Pipeline Systems, 2nd ed.
    London: Professional Engineering Publishing. Figs. 3.72, 3.74, 3.78, 3.80.
(fit: weighted least squares, monotonic constraint; see the handoff document)
"""

# Label shown in the combobox for user-defined coefficients / Kv model.
VALVE_PRESET_CUSTOM = "Custom"

# Ordered dict (Python 3.7+): the order is the combobox order.
VALVE_CV_PRESETS = {
    "Gate valve, circular": {
        "coeffs": [1.518402, -1.490286, 2.390106, 0.746058, -0.639028],
        "stroke": "% of travel",
        "source": "Thorley (2004), Fig. 3.72",
        "note":   "",
    },
    "Sluice gate, square": {
        "coeffs": [0.674909, -0.187290, 3.064701, -4.937399, 4.321376],
        "stroke": "% of travel",
        "source": "Thorley (2004), Fig. 3.72",
        "note":   "",
    },
    "Butterfly A": {
        "coeffs": [0.718284, -2.917905, 9.662491, -10.133962, 3.842927],
        "stroke": "y = θ/90°",
        "source": "Thorley (2004), Fig. 3.74",
        "note":   "Data below ~13° extrapolated in the source.",
    },
    "Butterfly B": {
        "coeffs": [0.467599, -1.062687, 3.245344, -3.088692, 2.576594],
        "stroke": "y = θ/90°",
        "source": "Thorley (2004), Fig. 3.74",
        "note":   "Data below ~14° extrapolated in the source.",
    },
    "Butterfly C": {
        "coeffs": [0.0, 3.131380, -10.477964, 15.490478, -5.251699],
        "stroke": "y = θ/90°",
        "source": "Thorley (2004), Fig. 3.74",
        "note":   "Data below ~16.5° extrapolated in the source.",
    },
    "Ball valve, full bore": {
        "coeffs": [0.681694, -3.809482, 17.809991, -30.134863, 18.506613],
        "stroke": "y = θ/90°",
        "source": "Thorley (2004), Fig. 3.78",
        "note":   "Source data end at ~88° (K = 0.1): Cv near full opening is extrapolated.",
    },
    "Diaphragm, weir type": {
        "coeffs": [1.506497, -3.694226, 6.851854, -5.596442, 1.569840],
        "stroke": "% of travel",
        "source": "Thorley (2004), Fig. 3.80",
        "note":   "",
    },
    "Diaphragm, straight-through": {
        "coeffs": [1.056698, 8.047016, -19.706227, 16.580695, -4.870966],
        "stroke": "% of travel",
        "source": "Thorley (2004), Fig. 3.80",
        "note":   "",
    },
}


def cv_poly_string(coeffs) -> str:
    """Coefficients -> text of the Cv_poly field ("a1, a2, ...")."""
    return ", ".join(f"{c:.6f}" for c in coeffs)


def preset_description(name: str) -> str:
    """One-line description for the info label / tooltip of a preset."""
    p = VALVE_CV_PRESETS.get(name)
    if p is None:
        return ("User-defined: type the Cv coefficients, "
                "or leave Cv_poly empty to use Kv.")
    txt = f"{p['source']}  —  stroke: {p['stroke']}."
    if p["note"]:
        txt += f"  {p['note']}"
    return txt


def match_preset(cv_str: str, tol: float = 1e-6):
    """
    Name of the preset whose coefficients equal the given Cv_poly text,
    or None. The valve type is NOT stored in the project file: Cv_poly is
    the only data, and NodeDialog uses this function to reopen the
    combobox on the matching preset (no match → Custom).
    """
    try:
        vals = [float(c) for c in str(cv_str).split(",") if c.strip()]
    except ValueError:
        return None
    if not vals:
        return None
    for name, p in VALVE_CV_PRESETS.items():
        ref = p["coeffs"]
        if len(ref) == len(vals) and all(abs(a - b) <= tol for a, b in zip(ref, vals)):
            return name
    return None
