"""
Playability: whatever genes the GA tries, the decoded level can be crossed.
Checked on thousands of random chromosomes, not just the ones the GA likes.
"""
import random

import pytest

from pcg.generators import patterns as P


def random_genes(rng, segments=60):
    return [rng.randint(lo, hi) for _ in range(segments)
            for lo, hi in zip(P.GENE_LOW, P.GENE_HIGH)]


def standing_places(draft):
    """(x_start, x_end, row) of everything Tux can stand on, left to right."""
    spikes = {x for x, _ in draft.spikes}
    places, start = [], None
    cols = draft.ground
    for x in range(len(cols) + 1):
        safe = x < len(cols) and cols[x] is not None and x not in spikes
        same = safe and start is not None and cols[x] == cols[start]
        if start is not None and not same:
            places.append((start, x, cols[start]))
            start = None
        if safe and start is None:
            start = x
    places += [(x, x + w, row) for x, row, w in draft.islands]
    return sorted(places)


@pytest.mark.parametrize("seed", range(300))
def test_every_decoded_level_can_be_crossed(seed):
    rng = random.Random(seed)
    length = rng.choice([100, 300, 700])
    draft = P.decode(random_genes(rng), length, has_spikes=rng.random() < 0.5)

    places = standing_places(draft)
    reach = places[0][1]                       # furthest column reached so far
    row = places[0][2]
    for x0, x1, r in places[1:]:
        if x1 <= reach:
            continue
        gap = max(0, x0 - reach)
        rise = row - r                         # >0 means jumping up
        assert rise <= P.MAX_JUMP_H, f"step of {rise} rows at x={x0}"
        assert gap + max(0, rise) <= P.MAX_JUMP_W, f"jump of {gap} tiles up {rise} at x={x0}"
        reach, row = x1, r
    assert reach == len(draft.ground), "finish not reachable"


@pytest.mark.parametrize("seed", range(50))
def test_level_shape(seed):
    rng = random.Random(seed)
    length = rng.randint(80, 1000)
    draft = P.decode(random_genes(rng, segments=length // 6 + 6), length, has_spikes=True)
    ground = draft.ground
    assert len(ground) >= length - 5
    assert all(g == P.BASE_ROW for g in ground[:P.START_RUN]), "start must be flat"
    assert len(set(ground[-P.END_RUN:])) == 1 and None not in ground[-P.END_RUN:], "finish must be flat"
    assert all(P.MIN_ROW <= g <= P.MAX_ROW + 1 for g in ground if g is not None)


def test_hazards_off_means_no_pits_or_spikes():
    rng = random.Random(1)
    draft = P.decode(random_genes(rng), 400, has_spikes=True, hazards=False)
    assert None not in draft.ground and not draft.spikes and not draft.islands
