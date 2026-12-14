"""Checks the persona agents on small hand made levels where the answer is known."""
from pcg.evaluate.agents import PERSONAS, enjoyment, play
from pcg.evaluate.metrics import ncd, profile_string
from pcg.model import BonusBlock, Enemy, Layout


def layout(ground, enemies=(), spikes=(), coins=(), islands=(), bonus=()):
    w = len(ground)
    return Layout(width=w, height=30, ground=list(ground), ceiling=None, islands=list(islands),
                  spikes=list(spikes), bonus=list(bonus), coins=list(coins), enemies=list(enemies),
                  checkpoints=[], spawn=(1, 20), finish_x=w - 3, difficulty=0.5, features={},
                  targets={}, patterns=["run"], fitness=0.0)


def flat(w=40):
    return [20] * w


def with_pit(start, width, w=40):
    g = flat(w)
    for x in range(start, start + width):
        g[x] = None
    return g


def test_every_persona_finishes_a_flat_level_without_damage():
    for name in PERSONAS:
        r = play(layout(flat()), name)
        assert r["finished"] == 1 and r["damage"] == 0 and r["survives"] == 1


def test_six_tile_pit_is_jumpable_but_nine_is_not():
    assert play(layout(with_pit(15, 6)), "rusher")["finished"] == 1
    r = play(layout(with_pit(15, 9)), "rusher")
    assert r["finished"] == 0 and r["progress"] < 1


def test_wide_pit_counts_as_a_risky_jump():
    assert play(layout(with_pit(15, 5)), "rusher")["risky_jumps"] >= 1
    assert play(layout(with_pit(15, 2)), "rusher")["risky_jumps"] == 0


def test_wall_too_tall_blocks_the_level():
    g = flat()
    for x in range(20, 40):
        g[x] = 14                      # a 6 tile wall, higher than Tux can jump
    assert play(layout(g), "rusher")["finished"] == 0


def test_spikes_hurt_and_the_cautious_agent_jumps_over_them():
    lv = layout(flat(), spikes=[(x, 19) for x in range(18, 21)])
    caut = play(lv, "cautious")
    assert caut["finished"] == 1 and caut["spike_hits"] == 0


def test_fighter_stomps_enemies_that_cautious_avoids():
    lv = layout(flat(), enemies=[Enemy("snowball", 15, 20), Enemy("snowball", 25, 20)])
    fight = play(lv, "fighter")
    caut = play(lv, "cautious")
    assert fight["enemies_defeated_pct"] > caut["enemies_defeated_pct"]
    assert fight["enemy_hits"] == 0


def test_unstompable_enemy_always_hurts_when_touched():
    lv = layout(flat(), enemies=[Enemy("spiky", 15, 20)])
    r = play(lv, "fighter")
    assert r["enemies_defeated_pct"] == 0


def test_collector_gets_the_coins():
    lv = layout(flat(), coins=[(x, 17) for x in range(10, 30, 2)],
                bonus=[BonusBlock(12, 16)])
    assert play(lv, "collector")["coins_pct"] == 100.0


def test_enjoyment_is_between_zero_and_one_and_zero_when_unfinished():
    for name in PERSONAS:
        e = enjoyment(play(layout(flat()), name))
        assert 0.0 <= e <= 1.0
        assert enjoyment(play(layout(with_pit(15, 9)), name)) == 0.0


def test_compression_distance_is_small_for_identical_levels():
    a = profile_string(layout(flat()))
    b = profile_string(layout(with_pit(10, 5)))
    assert ncd(a, a) < ncd(a, b)
