"""
Regression test: fixed settings must keep producing exactly the same levels.

These reference levels were produced by the pre-refactor code, so passing
proves the refactor changed no behaviour. If you change a generator ON
PURPOSE, regenerate them:

    set PCG_UPDATE_GOLDEN=1 && python -m pytest pcg/tests/test_golden.py
"""
import json
import os
from pathlib import Path

import pytest

from pcg.generators import generate_background, generate_music, generate_obstacles
from pcg.model import LevelParams
from pcg.supertux.level_writer import level_text
from pcg.tests.conftest import needs_game

GOLDEN = Path(__file__).parent / "golden"
CASES = sorted(p.stem for p in GOLDEN.glob("*.json"))


def regenerate(params):
    p = LevelParams(**params).clamp()
    layout = generate_obstacles(p, p.theme)
    scenery = generate_background(layout, p.theme, layout.difficulty, p, seed=p.seed)
    music = generate_music(p.theme, layout.difficulty, seed=p.seed)
    return layout, level_text(layout, scenery, music, p.theme, "GOLDEN", seed=p.seed)


@needs_game
@pytest.mark.parametrize("case", CASES)
def test_level_unchanged(case):
    meta = json.loads((GOLDEN / f"{case}.json").read_text())
    layout, stl = regenerate(meta["params"])
    if os.environ.get("PCG_UPDATE_GOLDEN"):
        (GOLDEN / f"{case}.stl").write_text(stl)
        meta.update(difficulty=layout.difficulty, features=layout.features, patterns=layout.patterns)
        (GOLDEN / f"{case}.json").write_text(json.dumps(meta))
    assert layout.difficulty == meta["difficulty"]
    assert layout.features == meta["features"]
    assert layout.patterns == meta["patterns"]
    assert stl == (GOLDEN / f"{case}.stl").read_text()
