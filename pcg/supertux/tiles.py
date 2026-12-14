"""
Tile data: the compressed tile-list format, and what every tile id means.

    encode_tiles([0, 0, 0, 5]) -> "-3 0 5"      (-N V = value V repeated N times)
    decode_tiles("-3 0 5")     -> [0, 0, 0, 5]  (same rules as the engine's
                                                 ReaderMapping::get_compressed)
    load_tileset()[14].solid   -> True          (read from data/images/tiles.strf)
"""
from dataclasses import dataclass
from functools import lru_cache

from pcg.settings import GAME_DATA
from pcg.supertux import sexpr

# Attribute bits (src/supertux/tile.hpp)
SOLID, UNISOLID, SLOPE, ICE, WATER, HURTS = 0x1, 0x2, 0x10, 0x100, 0x200, 0x400
_FLAG_BITS = {"solid": SOLID, "unisolid": UNISOLID, "ice": ICE, "water": WATER, "hurts": HURTS}


# ── Compressed tile lists ────────────────────────────────────────────────────
def encode_tiles(tiles):
    out, i = [], 0
    while i < len(tiles):
        j = i
        while j < len(tiles) and tiles[j] == tiles[i]:
            j += 1
        run = j - i
        out += [f"-{run}", str(tiles[i])] if run >= 3 else [str(tiles[i])] * run
        i = j
    return " ".join(out)


def decode_tiles(tokens):
    """Accepts the text or the parsed token list. Raises ValueError like the engine."""
    if isinstance(tokens, str):
        tokens = tokens.split()
    values, repeat = [], 0
    for tok in tokens:
        v = int(tok)
        if repeat:
            if v < 0:
                raise ValueError("expected positive integer after repeater")
            values += [v] * repeat
            repeat = 0
        elif v < 0:
            repeat = -v
        else:
            values.append(v)
    if repeat:
        raise ValueError("tile list ends with a dangling repeater")
    return values


def read_tilemap(tilemap_node):
    """(width, height, tiles) of a parsed (tilemap ...) node; tiles may be None."""
    w = sexpr.value(tilemap_node, "width", 0, int)
    h = sexpr.value(tilemap_node, "height", 0, int)
    tiles_node = sexpr.get(tilemap_node, "tiles")
    try:
        tiles = decode_tiles(tiles_node[1:]) if tiles_node else None
    except ValueError:
        tiles = None
    return w, h, tiles


# ── Tile set ─────────────────────────────────────────────────────────────────
@dataclass
class Tile:
    id: int
    attributes: int
    image: str            # path relative to data/images
    rect: tuple           # (x, y, w, h) inside that image

    @property
    def solid(self):
        return bool(self.attributes & SOLID) and not self.attributes & SLOPE

    @property
    def hurts(self):
        return bool(self.attributes & HURTS)


def _first_image(images_node):
    """(path, rect) of an (images ...) node: "a.png" or (region "a.png" x y w h)."""
    for item in images_node[1:]:
        if isinstance(item, str):
            return item.strip('"'), None
        if isinstance(item, list) and item and item[0] == "region":
            return item[1].strip('"'), tuple(int(v) for v in item[2:6])
    return None, None


def _read_tile_block(block, out):
    """(tiles (width N) (ids ...) (attributes ...) (images "sheet.png"))"""
    width = sexpr.value(block, "width", 1, int)
    ids = [int(v) for v in sexpr.get(block, "ids")[1:]]
    attrs_node = sexpr.get(block, "attributes")
    attrs = [int(v) for v in attrs_node[1:]] if attrs_node else []
    # Newer SuperTux tilesets use the singular `(image ...)` node for
    # compressed tile blocks; older files use `(images ...)`.  Accept both so
    # style learning can recover the theme tile IDs instead of treating every
    # block as asset-less.
    images = sexpr.get(block, "images") or sexpr.get(block, "image")
    image, _ = _first_image(images) if images else (None, None)
    if not image:
        return
    for i, tid in enumerate(ids):
        if tid:
            rect = ((i % width) * 32, (i // width) * 32, 32, 32)
            out[tid] = Tile(tid, attrs[i] if i < len(attrs) else 0, image, rect)


def _read_single_tile(tile, out):
    """(tile (id N) (images ...) (solid #t) ...)"""
    images = sexpr.get(tile, "images")
    image, rect = _first_image(images) if images else (None, None)
    if not image:
        return
    attrs = 0
    for flag, bit in _FLAG_BITS.items():
        if sexpr.value(tile, flag) == "#t":
            attrs |= bit
    tid = sexpr.value(tile, "id", 0, int)
    out[tid] = Tile(tid, attrs, image, rect or (0, 0, 32, 32))


def _walk(n, out):
    if not isinstance(n, list) or not n:
        return
    if n[0] == "tiles" and sexpr.get(n, "ids"):
        _read_tile_block(n, out)
    elif n[0] == "tile" and sexpr.get(n, "id"):
        _read_single_tile(n, out)
    else:
        for child in n[1:]:
            _walk(child, out)


@lru_cache(maxsize=1)
def load_tileset():
    """{tile id: Tile} for every tile in the game's tile set (cached)."""
    out = {}
    _walk(sexpr.parse_file(GAME_DATA / "images" / "tiles.strf"), out)
    return out
