"""Whole pipeline: every theme and a spread of settings produce loadable levels."""
import pytest

from pcg import pipeline
from pcg.model import LevelParams
from pcg.supertux import sexpr
from pcg.tests.conftest import needs_game

CASES = [
    dict(theme="snow", difficulty=0.1, length=120),
    dict(theme="forest", difficulty=0.5, length=300, time_of_day="night"),
    dict(theme="cave", difficulty=0.9, length=500, enemies=2.5, gaps=3),
    dict(theme="auto", difficulty=0.6, length=1000, coins=3, decoration=3, verticality=3),
    dict(theme="snow", difficulty=0.7, enemies=0, gaps=0, coins=0, decoration=0,
         powerups=0, checkpoints=0),
]


@needs_game
@pytest.mark.parametrize("case", CASES, ids=lambda c: f"{c['theme']}-d{c['difficulty']}")
def test_level_builds_and_validates(case):
    level = pipeline.build(LevelParams(seed=77, **case))      # build() validates
    doc = sexpr.parse(level.stl)
    sector = sexpr.get(doc, "sector")
    assert sexpr.children(sector, "spawnpoint")
    assert [sexpr.value(t, "sequence") for t in sexpr.children(sector, "sequencetrigger")] \
        == ["endsequence", "stoptux"]
    assert level.theme in ("snow", "forest", "cave")


@needs_game
def test_report_has_the_metrics():
    report = pipeline.build(LevelParams(seed=3, difficulty=0.4)).report()
    assert set(report["features"]) == set(report["targets"]) == {"enemies", "hazards", "pits", "verticality"}
    assert report["counts"]["width"] >= 300 - 5
