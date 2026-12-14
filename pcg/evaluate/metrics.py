"""
Expressive range metrics for one generated level (level generator evaluation).

Metric definitions follow Smith & Whitehead (2010) and Horn et al. (2014),
adapted to the Layout produced by our generator:

  linearity   1 minus the mean residual of a straight line fit to the ground profile,
              divided by half the level height (1 means a straight line)
  leniency    (power ups minus pits, enemies and spike runs) per 100 tiles;
              higher means more forgiving. Scaled 0..1 across the dataset
  density     floating platforms plus stacked spots per 100 tiles
  novelty     mean normalised compression distance to levels with the same settings
"""
import zlib

import numpy as np


def _runs(flags):
    n, prev = 0, False
    for f in flags:
        if f and not prev:
            n += 1
        prev = f
    return n


def profile_string(layout):
    """One character per column: ground height, _ for pits, ^ for spikes, e for enemies."""
    spikes = {x for x, _ in layout.spikes}
    enemies = {e.x for e in layout.enemies}
    out = []
    for x, r in enumerate(layout.ground):
        c = "_" if r is None else chr(ord("A") + max(0, min(25, r)))
        if x in spikes:
            c += "^"
        if x in enemies:
            c += "e"
        out.append(c)
    return "".join(out).encode()


def ncd(a, b):
    ca, cb, cab = (len(zlib.compress(x, 9)) for x in (a, b, a + b))
    return (cab - min(ca, cb)) / max(ca, cb)


def measure(level):
    L = level.layout
    W = L.width
    per100 = 100.0 / W
    xs = [x for x, r in enumerate(L.ground) if r is not None]
    ys = np.array([L.ground[x] for x in xs], dtype=float)
    if len(xs) > 2:
        k, b = np.polyfit(xs, ys, 1)
        resid = np.abs(ys - (k * np.array(xs) + b)).mean()
    else:
        resid = 0.0
    linearity = max(0.0, 1 - resid / (L.height / 2))
    pits = _runs([r is None for r in L.ground])
    spike_runs = _runs([x in {s[0] for s in L.spikes} for x in range(W)])
    powerups = sum(1 for bb in L.bonus if bb.contents)
    leniency_raw = (powerups - pits - len(L.enemies) - spike_runs) * per100
    ground_rows = {x: r for x, r in enumerate(L.ground)}
    stacked = sum(1 for ix, ir, iw in L.islands for x in range(ix, ix + iw)
                  if ground_rows.get(x) is not None and ir < ground_rows[x])
    density = (len(L.islands) + stacked / 4) * per100
    heights = [r for r in L.ground if r is not None]
    return {
        "linearity": round(float(linearity), 4),
        "leniency_raw": round(leniency_raw, 3),
        "density": round(density, 3),
        "pits_per100": round(pits * per100, 3),
        "enemies_per100": round(len(L.enemies) * per100, 3),
        "spikes_per100": round(len(L.spikes) * per100, 3),
        "coins_per100": round(len(L.coins) * per100, 3),
        "powerups": powerups,
        "height_range": (max(heights) - min(heights)) if heights else 0,
        "pattern_variety": round(len(set(L.patterns)) / max(1, len(L.patterns)), 3),
    }
