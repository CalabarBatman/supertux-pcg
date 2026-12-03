"""The GA does what the controls ask for."""
import pytest

from pcg.generators.obstacles import generate_obstacles
from pcg.model import LevelParams


def layout(**kw):
    kw.setdefault("seed", 11)
    kw.setdefault("theme", "snow")
    return generate_obstacles(LevelParams(**kw).clamp(), kw["theme"])


@pytest.mark.parametrize("difficulty", [0.2, 0.5, 0.8])
def test_measured_difficulty_tracks_the_request(difficulty):
    assert abs(layout(difficulty=difficulty).difficulty - difficulty) < 0.1


def test_harder_levels_have_more_enemies_and_hazards():
    easy, hard = layout(difficulty=0.2), layout(difficulty=0.8)
    assert len(hard.enemies) > len(easy.enemies)
    assert hard.features["hazards"] > easy.features["hazards"]


def test_switching_things_off():
    L = layout(difficulty=0.8, enemies=0, gaps=0, coins=0)
    assert not L.enemies and not L.coins
    assert None not in L.ground and not L.spikes and not L.islands


@pytest.mark.parametrize("length", [100, 400, 900])
def test_length(length):
    assert length <= layout(length=length).width <= length + 15


def test_exact_counts_when_given():
    L = layout(powerups=3, checkpoints=4, length=500)
    assert sum(1 for b in L.bonus if b.contents) == 3
    assert len(L.checkpoints) == 4


def test_same_seed_same_level_different_seed_different_level():
    assert layout(seed=5) == layout(seed=5)
    assert layout(seed=5).ground != layout(seed=6).ground


def test_only_caves_have_a_ceiling_and_icicles():
    assert layout(theme="snow").ceiling is None
    cave = layout(theme="cave", difficulty=0.7)
    assert cave.ceiling and all(2 <= d <= 4 for d in cave.ceiling)
    assert all(e.type != "stalactite" for e in layout(theme="forest", difficulty=0.7).enemies)


def test_enemies_match_theme_and_difficulty():
    from pcg.supertux.themes import THEMES
    for theme in THEMES:
        for e in layout(theme=theme, difficulty=0.3).enemies:
            info = THEMES[theme].enemies[e.type]
            assert info.min_difficulty <= 0.35
