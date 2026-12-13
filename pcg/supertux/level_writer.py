"""
Turns the generators' outputs into a SuperTux level.

    paint_ground(layout, theme)   geometry -> solid tile layer (edges, fill mix,
                                  floating islands, spikes, cave ceiling)
    build_level(...)              everything -> level document (nested lists)
    level_text(...)               the same, as .stl text ready to save

This is the only place that converts tile positions to pixels.
"""
import random

from pcg.model import Layout, Music, Scenery
from pcg.settings import TILE_SIZE as T
from pcg.supertux import sexpr
from pcg.supertux.sexpr import node, prop
from pcg.supertux.themes import TALL_ENEMIES, THEMES
from pcg.supertux.tiles import encode_tiles

LEFT, MIDDLE, RIGHT = 0, 1, 2
AUTHOR = "COMP 4980 PCG Team"
LICENSE = "CC-BY-SA 4.0 International"


# ── Tiles ────────────────────────────────────────────────────────────────────
def _pick(palette, position, rng):
    if position == LEFT:
        return palette.left
    if position == RIGHT:
        return palette.right
    return rng.choice(palette.middle)


def _edge(left_exposed, right_exposed):
    """Which palette column to use given which sides of a tile are visible."""
    if left_exposed and not right_exposed:
        return LEFT
    if right_exposed and not left_exposed:
        return RIGHT
    return MIDDLE


def paint_ground(layout: Layout, theme_name, seed=None):
    """Flat tile list (row by row) for the solid layer."""
    rng = random.Random(seed)
    theme = THEMES[theme_name]
    W, H, cols = layout.width, layout.height, layout.ground
    grid = [0] * (W * H)

    # ground: a column's side is visible where the neighbour is a pit or lower
    def exposed(neighbour, row):
        return neighbour is None or neighbour > row

    for c, top in enumerate(cols):
        if top is None:
            continue
        left = cols[c - 1] if c > 0 else top
        right = cols[c + 1] if c < W - 1 else top
        for r in range(max(0, top - 1), H):
            probe = max(r, top)
            pos = _edge(exposed(left, probe), exposed(right, probe))
            palette = theme.cap if r == top - 1 else theme.surface if r == top else theme.fill
            grid[r * W + c] = _pick(palette, pos, rng)

    # floating islands: cap, surface, underside
    for x, row, w in layout.islands:
        for k in range(w):
            pos = LEFT if k == 0 else RIGHT if k == w - 1 else MIDDLE
            for palette, r in ((theme.island_cap, row - 1), (theme.island_surface, row),
                               (theme.island_under, row + 1)):
                if 0 <= r < H and x + k < W:
                    grid[r * W + x + k] = _pick(palette, pos, rng)

    for x, row in layout.spikes:
        grid[row * W + x] = theme.spike

    # cave ceiling: a side is visible where the neighbour's ceiling ends higher
    if layout.ceiling and theme.has_ceiling:
        ceil = layout.ceiling
        for c, depth in enumerate(ceil):
            left = ceil[c - 1] if c > 0 else depth
            right = ceil[c + 1] if c < W - 1 else depth
            for r in range(depth):
                pos = _edge(left <= r, right <= r)
                palette = theme.ceiling_bottom if r == depth - 1 else theme.ceiling_fill
                grid[r * W + c] = _pick(palette, pos, rng)
    return grid


# ── Objects ──────────────────────────────────────────────────────────────────
def _at(x_tiles, row):
    return prop("x", x_tiles * T), prop("y", row * T)


def _enemy(e):
    if e.type == "stalactite":
        return node("stalactite", prop("z-pos", -1), *_at(e.x, e.row))
    if e.flying:
        return node(e.type, prop("z-pos", 50), *_at(e.x, e.row))
    lift = 3 if e.type in TALL_ENEMIES else 2      # spawn above the ground and drop
    return node(e.type, prop("z-pos", 50), prop("direction", "left"), *_at(e.x, e.row - lift))


def _bonus_block(b):
    items = [prop("type", "purple" if b.contents else "orange")]
    if b.contents:
        items.append(prop("contents", b.contents))
    return node("bonusblock", *items, prop("z-pos", 51), *_at(b.x, b.row))


def _objects(layout: Layout, scenery: Scenery):
    sx, srow = layout.spawn
    yield node("spawnpoint", prop("name", "main"), *_at(sx, srow - 2))
    yield node("camera", prop("name", "Camera"), prop("mode", "normal"))
    for e in layout.enemies:
        yield _enemy(e)
    for x, row in layout.coins:
        yield node("coin", prop("z-pos", 49), *_at(x, row))
    for b in layout.bonus:
        yield _bonus_block(b)
    for x, row in layout.checkpoints:
        yield node("firefly", prop("z-pos", 0), *_at(x, row - 1))
    for d in scenery.decals:
        yield node("decal", prop("z-pos", d.z), prop("sprite", d.sprite),
                   prop("x", d.x), prop("y", d.y))
    # Tux starts the victory walk before the house and stops inside it
    height_px = layout.height * T
    for sequence, x, width in (("endsequence", scenery.house_x - 15, 32),
                               ("stoptux", scenery.house_x + 8, 64)):
        yield node("sequencetrigger", prop("sequence", sequence), prop("width", width),
                   prop("height", height_px), prop("x", x * T), prop("y", 0))


def _tilemap(solid, z, width, height, tiles):
    values = [prop("solid", solid), prop("z-pos", z)]
    if solid:
        # Required by the v2 level format for solid maps.
        values += [prop("speed", 1.0), prop("speed-y", 1.0)]
    values += [prop("width", width), prop("height", height),
               ["tiles", *map(str, tiles)]]  # plain list: SuperTux 0.6.3 has no RLE support
    return node("tilemap", *values)


# ── Level ────────────────────────────────────────────────────────────────────
def build_level(layout: Layout, scenery: Scenery, music: Music, theme_name, name, seed=None):
    """The complete level as a document (nested lists, see sexpr.py)."""
    W, H = layout.width, layout.height
    # Keep the runtime envelope deliberately small. The bundled game reliably
    # renders v2 levels with one solid tilemap; generated objects remain intact.
    sector = node(
        "sector",
        prop("name", "main"),
        node("music", sexpr.fmt(music.track)),
        _tilemap(True, 0, W, H, paint_ground(layout, theme_name, seed)),
        *_objects(layout, scenery),
    )
    return node(
        "supertux-level",
        prop("version", 2),
        sexpr.translatable("name", name),
        prop("author", AUTHOR),
        sector,
    )


def _sky_text(scenery: Scenery):
    """Background/gradient/particle blocks from the background generator, keeping
    only blocks whose images exist in the bundled 0.6.3 game data."""
    import re
    from pcg.settings import GAME_DATA
    keep = []
    for block in scenery.sky_nodes or []:
        imgs = re.findall(r'"(/?images/[^"]+)"', block)
        if all((GAME_DATA / i.lstrip("/")).is_file() for i in imgs):
            keep.append(block.rstrip())
    r, g, b = scenery.ambient
    keep.append(f"    (ambient-light (color {r} {g} {b}))")
    return "\n".join(keep)


def level_text(layout, scenery, music, theme_name, name, seed=None):
    """build_level(...) as .stl text, with the generated background restored."""
    text = sexpr.write(build_level(layout, scenery, music, theme_name, name, seed)) + "\n"
    extra = _sky_text(scenery)
    if scenery.decor_tiles and any(scenery.decor_tiles):
        decor = sexpr.write(_tilemap(False, -100, layout.width, layout.height,
                                     scenery.decor_tiles), 2)
        extra += "\n" + decor
    i = text.index("(tilemap")
    i = text.rfind("\n", 0, i) + 1
    return text[:i] + extra + "\n" + text[i:]
