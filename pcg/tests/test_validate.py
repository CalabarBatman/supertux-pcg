from pcg.supertux.validate import validate
from pcg.tests.conftest import needs_game

GOOD = """(supertux-level (version 3) (name (_ "t"))
  (sector (name "main") (spawnpoint (name "main") (x 0) (y 0))
    (tilemap (solid #t) (width 2) (height 2) (tiles 0 14 11 11))))"""


@needs_game
def test_good_level_passes():
    assert validate(GOOD) == []


@needs_game
def test_problems_are_reported():
    assert validate(GOOD.replace("(tiles 0 14 11 11)", "(tiles 0 14 11)"))      # wrong count
    assert validate(GOOD.replace("(tiles 0 14 11 11)", "(tiles 0 14 -2)"))      # dangling repeater
    assert validate(GOOD.replace("11 11", "11 999999"))                         # unknown tile
    assert validate(GOOD.replace('(spawnpoint (name "main") (x 0) (y 0))', ""))
    assert validate(GOOD.replace('(version 3)', '(music (file "/music/nope.music"))'))
    assert validate(GOOD[:-1])                                                  # unbalanced
