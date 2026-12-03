"""
Learn what the official SuperTux levels look like.

    python -m pcg.style.learn       (setup_game.bat runs this)

Scans every level that ships with the game and writes style_db.json, which the
generators read. None of the scenery is hand-made; all of it is measured:

  presets   the sky of every official level (backgrounds, gradients, ambient
            light, particles), tagged with its theme, brightness and height
  stamps    decorations (trees, rocks, bushes, signs...) cut out of the
            official background tile layers. A stamp is kept only if it stands
            on flat solid ground in the original, so it can stand on ours.
  stats     enemies / coins / bonus blocks per 100 tiles, checkpoints, sizes
"""
import collections
import json
import re
import statistics
from functools import lru_cache

from pcg.settings import GAME_DATA, STYLE_DB
from pcg.supertux import sexpr
from pcg.supertux.themes import THEMES, theme_of_surface
from pcg.supertux.tiles import load_tileset, read_tilemap

LEVEL_DIRS = ["world1", "world2", "bonus1", "bonus2"]
SKY_NODES = ("background", "gradient", "particles-snow", "particles-rain", "particles-clouds")
COIN_TILE = 44
MAX_STAMP_W, MAX_STAMP_H = 10, 14
KEEP_STAMPS = 80


def _tilemaps(sector):
    out = []
    for tm in sexpr.children(sector, "tilemap"):
        w, h, tiles = read_tilemap(tm)
        if w and h and tiles and len(tiles) == w * h:
            out.append({"w": w, "h": h, "tiles": tiles,
                        "solid": sexpr.value(tm, "solid") == "#t",
                        "z": sexpr.value(tm, "z-pos", 0, float),
                        "named": sexpr.get(tm, "name") is not None})
    return out


def _components(tiles, w, h):
    """Groups of touching non-empty tiles (8-neighbour flood fill)."""
    seen, groups = set(), []
    for start, v in enumerate(tiles):
        if not v or start in seen:
            continue
        stack, cells = [start], []
        seen.add(start)
        while stack:
            i = stack.pop()
            cells.append(i)
            x, y = i % w, i // w
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    nx, ny = x + dx, y + dy
                    j = ny * w + nx
                    if 0 <= nx < w and 0 <= ny < h and tiles[j] and j not in seen:
                        seen.add(j)
                        stack.append(j)
        groups.append(cells)
    return groups


def _assets_exist(text):
    return all((GAME_DATA / p.lstrip("/")).exists() for p in re.findall(r'"(/images/[^"]+)"', text))


def _level_theme(main, is_solid):
    """Theme = whichever theme's walking surface appears most in the level."""
    W, T = main["w"], main["tiles"]
    votes = collections.Counter()
    for i, t in enumerate(T):
        if is_solid(t) and i >= W and not is_solid(T[i - W]):
            name = theme_of_surface(t)
            if name:
                votes[name] += 1
    return votes.most_common(1)[0][0] if votes else None


def _sky_preset(sector, source, height):
    amb = sexpr.get(sector, "ambient-light")
    color = [float(v) for v in sexpr.get(amb, "color")[1:4]] if amb else [1, 1, 1]
    nodes = [n for n in sector[1:] if isinstance(n, list) and n and n[0] in SKY_NODES]
    text = [sexpr.write(n, 2) for n in nodes]
    if not any(n[0] == "background" for n in nodes) or not all(_assets_exist(t) for t in text):
        return None
    return {"source": source, "ambient": color, "brightness": round(sum(color) / 3, 3),
            "height": height, "nodes": text}


def _grounded_stamps(tms, main, is_solid):
    """Yield (theme, grid) for every decoration standing on flat ground."""
    W, H, T = main["w"], main["h"], main["tiles"]

    def solid_at(x, y):
        return 0 <= x < W and 0 <= y < H and is_solid(T[y * W + x])

    for tm in tms:
        if tm["solid"] or tm["named"] or tm["z"] >= 0 or tm["w"] != W or tm["h"] != H:
            continue
        for cells in _components(tm["tiles"], W, H):
            xs, ys = [c % W for c in cells], [c // W for c in cells]
            x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
            if len(cells) < 2 or x1 - x0 + 1 > MAX_STAMP_W or y1 - y0 + 1 > MAX_STAMP_H:
                continue
            if not all(solid_at(x, y1 + 1) and not solid_at(x, y1) for x in range(x0, x1 + 1)):
                continue
            theme = theme_of_surface(T[(y1 + 1) * W + x0])
            if theme:
                grid = tuple(tuple(tm["tiles"][y * W + x] for x in range(x0, x1 + 1))
                             for y in range(y0, y1 + 1))
                yield theme, grid


def learn():
    tileset = load_tileset()
    is_solid = lambda t: t in tileset and tileset[t].solid
    enemy_names = {e for t in THEMES.values() for e in t.enemies}
    presets = {k: [] for k in THEMES}
    stamps = {k: collections.Counter() for k in THEMES}
    stats = collections.defaultdict(list)

    files = [f for d in LEVEL_DIRS for f in sorted((GAME_DATA / "levels" / d).glob("*.stl"))]
    for f in files:
        try:
            level = sexpr.parse_file(f)
        except ValueError:
            continue
        for index, sector in enumerate(sexpr.children(level, "sector")):
            tms = _tilemaps(sector)
            mains = [t for t in tms if t["solid"] and t["z"] == 0 and not t["named"]]
            if not mains or mains[0]["w"] < 80:
                continue
            main = mains[0]
            theme = _level_theme(main, is_solid)
            if not theme:
                continue

            if index == 0:
                preset = _sky_preset(sector, f"{f.parent.name}/{f.name}", main["h"])
                if preset:
                    presets[theme].append(preset)

            for stamp_theme, grid in _grounded_stamps(tms, main, is_solid):
                stamps[stamp_theme][grid] += 1

            names = collections.Counter(n[0] for n in sector[1:] if isinstance(n, list) and n)
            W = main["w"]
            coin_tiles = sum(t["tiles"].count(COIN_TILE) for t in tms)
            stats[theme + "_width"].append(W)
            stats[theme + "_height"].append(main["h"])
            stats[theme + "_enemies100"].append(100 * sum(v for k, v in names.items() if k in enemy_names) / W)
            stats[theme + "_coins100"].append(100 * (names["coin"] + coin_tiles) / W)
            stats[theme + "_bonus100"].append(100 * names["bonusblock"] / W)
            stats[theme + "_checkpoints"].append(names["firefly"])

    db = {
        "presets": presets,
        "stamps": {k: [{"grid": [list(r) for r in g], "count": n}
                       for g, n in v.most_common(KEEP_STAMPS)] for k, v in stamps.items()},
        "stats": {k: round(statistics.median(v), 2) for k, v in stats.items()},
        "levels_scanned": len(files),
    }
    STYLE_DB.write_text(json.dumps(db, indent=1), encoding="utf-8")
    load_style.cache_clear()
    return db


@lru_cache(maxsize=1)
def load_style():
    """The learned style database (learned on first use if missing)."""
    if not STYLE_DB.exists():
        return learn()
    return json.loads(STYLE_DB.read_text(encoding="utf-8"))


def main():
    db = learn()
    print("levels scanned:", db["levels_scanned"])
    for k in THEMES:
        print(f"{k:7s} sky presets={len(db['presets'][k]):3d}  decoration stamps={len(db['stamps'][k]):3d}")
    for k, v in sorted(db["stats"].items()):
        print(f"  {k:22s} {v}")


if __name__ == "__main__":
    main()
