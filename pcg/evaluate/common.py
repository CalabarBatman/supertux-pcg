"""
Things every evaluation shares: the level grid, the cache and small helpers.

The grid is 3 themes x 5 difficulties x 15 seeds = 225 levels. Each level is
built once and cached, so the persona and expressive range evaluations use
exactly the same levels.
"""
import csv
import pickle
import time

import numpy as np

from pcg.evaluate.agents import PERSONAS, enjoyment, play
from pcg.evaluate.metrics import measure, profile_string
from pcg.model import LevelParams
from pcg.pipeline import InvalidLevel, build
from pcg.settings import REPO_ROOT

EVAL_DIR = REPO_ROOT / "evaluation"
CACHE = EVAL_DIR / ".cache"
THEMES = ("snow", "forest", "cave")
DIFFS = (0.1, 0.3, 0.5, 0.7, 0.9)
SEEDS = tuple(1000 + i for i in range(15))
LENGTH = 300


def out_dir(segment, method):
    d = EVAL_DIR / segment / method
    d.mkdir(parents=True, exist_ok=True)
    return d


def write_csv(path, rows):
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def spearman(a, b):
    ra = np.argsort(np.argsort(a)).astype(float)
    rb = np.argsort(np.argsort(b)).astype(float)
    return float(np.corrcoef(ra, rb)[0, 1])


def _record(lv):
    """Everything both evaluations need from one level, small enough to cache."""
    p = lv.params
    agents = []
    for name in PERSONAS:
        r = play(lv.layout, name)
        agents.append({k: v for k, v in r.items() if not k.startswith("_")}
                      | {"enjoyment": round(enjoyment(r), 3)})
    return {"level": lv.name, "theme": p.theme, "difficulty": p.difficulty, "seed": p.seed,
            "length": p.length, "seconds": lv.seconds, "metrics": measure(lv),
            "agents": agents, "profile": profile_string(lv.layout)}


def level_grid(budget=1e9, log=print, seeds=SEEDS, length=LENGTH):
    """Build and cache every grid level not cached yet, stopping after `budget`
    seconds. Returns (records, failures, levels_left)."""
    folder = CACHE / "levels"
    folder.mkdir(parents=True, exist_ok=True)
    jobs = [(t, d, s) for t in THEMES for d in DIFFS for s in seeds]
    start, left = time.time(), 0
    for n, (theme, d, seed) in enumerate(jobs, 1):
        f = folder / f"{theme}_{d}_{seed}_{length}.pkl"
        if f.exists():
            continue
        if time.time() - start > budget:
            left += 1
            continue
        try:
            rec = _record(build(LevelParams(difficulty=d, length=length, theme=theme, seed=seed)))
        except InvalidLevel as e:
            rec = {"failed": True, "theme": theme, "difficulty": d, "seed": seed,
                   "error": str(e).splitlines()[1:2]}
        f.write_bytes(pickle.dumps(rec))
        log(f"  [{n}/{len(jobs)}] {theme} d{d} seed {seed}")
    records, failures = [], []
    for theme, d, seed in jobs:
        f = folder / f"{theme}_{d}_{seed}_{length}.pkl"
        if f.exists():
            rec = pickle.loads(f.read_bytes())
            (failures if rec.get("failed") else records).append(rec)
    if left:
        log(f"\n{len(records)} levels ready, {left} left. Run the same command again to resume.")
    return records, failures, left
