"""
Checks a level the same way the game will read it, so a broken level fails
here with a clear message instead of the game refusing to load it.
"""
import re

from pcg.settings import GAME_DATA
from pcg.supertux import sexpr
from pcg.supertux.tiles import decode_tiles, load_tileset

_ASSET = re.compile(r'"(/(?:images|music)/[^"]+)"')


def validate(stl_text):
    """List of problems; an empty list means the level should load."""
    try:
        level = sexpr.parse(stl_text)
    except ValueError as e:
        return [str(e)]
    if not level or level[0] != "supertux-level":
        return ["not a supertux-level"]
    sectors = sexpr.children(level, "sector")
    if not sectors:
        return ["level has no sector"]

    problems = []
    known = load_tileset()
    for sector in sectors:
        if not sexpr.children(sector, "spawnpoint"):
            problems.append("no spawnpoint")
        for tm in sexpr.children(sector, "tilemap"):
            w, h = sexpr.value(tm, "width", 0, int), sexpr.value(tm, "height", 0, int)
            try:
                tiles = decode_tiles(sexpr.get(tm, "tiles")[1:])
            except (ValueError, TypeError) as e:
                problems.append(f"tilemap: {e}")
                continue
            if len(tiles) != w * h:
                problems.append(f"tilemap has {len(tiles)} tiles, expected {w * h}")
            unknown = {t for t in tiles if t and t not in known}
            if unknown:
                problems.append(f"unknown tile ids {sorted(unknown)[:10]}")

    for path in sorted(set(_ASSET.findall(stl_text))):
        if not (GAME_DATA / path.lstrip("/")).is_file():
            problems.append(f"missing asset {path}")
    return problems
