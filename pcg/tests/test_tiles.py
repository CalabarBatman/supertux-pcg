import random

import pytest

from pcg.supertux.tiles import decode_tiles, encode_tiles, load_tileset
from pcg.tests.conftest import needs_game


@pytest.mark.parametrize("seed", range(20))
def test_encode_decode_round_trip(seed):
    rng = random.Random(seed)
    tiles = [rng.choice([0, 0, 0, 11, 14, 5368]) for _ in range(rng.randint(1, 400))]
    assert decode_tiles(encode_tiles(tiles)) == tiles


def test_compression_matches_engine_format():
    assert encode_tiles([0, 0, 0, 0, 5, 5, 7]) == "-4 0 5 5 7"
    assert decode_tiles("-3 11 2") == [11, 11, 11, 2]


@pytest.mark.parametrize("bad", ["-3", "-3 -2 1"])
def test_bad_repeaters_rejected_like_the_engine(bad):
    with pytest.raises(ValueError):
        decode_tiles(bad)


@needs_game
def test_tileset_knows_the_snow_palette():
    ts = load_tileset()
    assert ts[14].solid and ts[11].solid      # surface and fill
    assert not ts[8].solid                     # decorative cap
    assert ts[295].hurts                       # spikes (0.6.3 tileset)
