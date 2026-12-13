"""
Background and scenery, rule-based (Daniel).

    generate_background(layout, theme, difficulty, params, seed) -> model.Scenery

Every piece of scenery comes from the official levels (pcg/style), so the
generated levels look like they belong in the game.

Rules
-----
1. Mood     time_of_day "auto" -> difficulty decides:
                < 0.40 day      0.40 - 0.70 dusk      > 0.70 night
            Harder levels feel darker. Caves are always "cave".
2. Sky      Pick an official sky of the right theme and mood, preferring
            levels of a similar height so the parallax lines up.
3. Scenery  Stamp official decorations (trees, rocks, bushes...) onto flat
            ground. Stamps never overlap and never cover the spawn, pits,
            spikes, islands, checkpoints or the finish.
            params.decoration scales how often a stamp is attempted.
4. Finish   The theme's house (igloo / rock house) Tux walks into at the end.
"""
import random

from pcg.model import Decal, Layout, LevelParams, Scenery
from pcg.settings import TILE_SIZE as T
from pcg.style.learn import load_style
from pcg.supertux.themes import HOUSE_HEIGHT_PX, THEMES

DAY_BELOW, DUSK_BELOW = 0.4, 0.7          # difficulty thresholds for the mood
SKIP_SOURCES = ("cutscene", "intro.stl")  # official levels whose sky isn't a normal level sky
MAX_SOURCE_HEIGHT = 100                   # skies from very tall levels don't fit ours
FALLBACK_MOODS = {"day": ["dusk", "night"], "dusk": ["night", "day"], "night": ["dusk", "day"]}
STAMP_CHANCE = 0.3                        # per column, times params.decoration
SPAWN_CLEARANCE = 6                       # no scenery in the first columns
HOUSE_OFFSET = 14                         # house column after the finish starts
FINISH_CLEARANCE = 8                      # no scenery from here to the end


# ── Mood and sky ─────────────────────────────────────────────────────────────
def _gradient_is_sunset(node_text):
    """Orange/red horizon (bottom colour clearly redder than green)."""
    if not node_text.lstrip().startswith("(gradient") or "bottom_color" not in node_text:
        return False
    values = node_text.split("bottom_color")[1].split(")")[0].split()
    try:
        r, g, _ = (float(v) for v in values[:3])
    except ValueError:
        return False
    return r > g + 0.2


def classify_mood(preset, theme_name):
    if theme_name == "cave":
        return "cave"
    text = " ".join(preset["nodes"])
    if "stars" in text or "night" in text or preset["brightness"] < 0.7:
        return "night"
    if "storm" in text or "fog.png" in text:
        return "dusk"
    if any(_gradient_is_sunset(n) for n in preset["nodes"]):
        return "dusk"
    return "day"


def mood_for(difficulty, time_of_day, theme_name):
    if theme_name == "cave":
        return "cave"
    if time_of_day != "auto":
        return time_of_day
    return "day" if difficulty < DAY_BELOW else "dusk" if difficulty < DUSK_BELOW else "night"


_BUILTIN_SKY = {
    "forest": {"source": "builtin-forest", "ambient": [1, 1, 1], "brightness": 1.0, "height": 30,
               "nodes": ["    (gradient\n      (top_color 0.45 0.7 0.95)\n      (bottom_color 0.85 0.93 1)\n      (z-pos -300)\n    )",
                         "    (background\n      (alignment \"bottom\")\n      (speed 0.3)\n      (image \"/images/background/forest/forest_para3.png\")\n      (z-pos -200)\n    )",
                         "    (background\n      (alignment \"bottom\")\n      (speed 0.5)\n      (image \"/images/background/forest/forest_para4.png\")\n      (z-pos -150)\n    )"]},
}


def choose_preset(theme_name, mood, height, rng):
    usable = [p for p in load_style()["presets"][theme_name]
              if not any(s in p["source"] for s in SKIP_SOURCES)
              and p["height"] <= MAX_SOURCE_HEIGHT]
    matching = [p for p in usable if classify_mood(p, theme_name) == mood]
    for fallback in FALLBACK_MOODS.get(mood, []):
        if matching:
            break
        matching = [p for p in usable if classify_mood(p, theme_name) == fallback]
    matching = matching or usable
    if not matching:
        # No learned sky for this theme (e.g. forest in the bundled 0.6.3 data):
        # fall back to a built-in sky made from images shipped with the game.
        return dict(_BUILTIN_SKY.get(theme_name, _BUILTIN_SKY["forest"]))
    matching.sort(key=lambda p: abs(p["height"] - height))
    return rng.choice(matching[:max(3, len(matching) // 2)])


# ── Decorations ──────────────────────────────────────────────────────────────
def _blocked_columns(layout: Layout):
    blocked = set(range(0, SPAWN_CLEARANCE))
    blocked |= set(range(layout.finish_x + FINISH_CLEARANCE, layout.width))
    for x, _ in layout.spikes:
        blocked |= {x - 1, x, x + 1}
    for x, _, w in layout.islands:
        blocked |= set(range(x, x + w))
    blocked |= {x for x, _ in layout.checkpoints}
    return blocked


def place_decorations(layout: Layout, theme_name, density, rng):
    """Flat tile list for the layer behind Tux, filled with official stamps."""
    W, H = layout.width, layout.height
    tiles = [0] * (W * H)
    stamps = load_style()["stamps"][theme_name]
    if not stamps or density <= 0:
        return tiles
    weights = [s["count"] for s in stamps]
    blocked = _blocked_columns(layout)

    x = SPAWN_CLEARANCE
    while x < W:
        if rng.random() > STAMP_CHANCE * density:
            x += 1
            continue
        grid = rng.choices(stamps, weights)[0]["grid"]
        sw, sh = len(grid[0]), len(grid)
        cols = range(x, x + sw)
        rows = {layout.ground[c] for c in cols} if x + sw < W else set()
        fits = (x + sw < W and not any(c in blocked for c in cols)
                and len(rows) == 1 and None not in rows and min(rows) - sh >= 0)
        if not fits:
            x += 1
            continue
        top = rows.pop() - sh
        for dy in range(sh):
            for dx in range(sw):
                if grid[dy][dx]:
                    tiles[(top + dy) * W + x + dx] = grid[dy][dx]
        x += sw + rng.randint(1, 4)
    return tiles


# ── Public API ───────────────────────────────────────────────────────────────
def generate_background(layout: Layout, theme_name, difficulty, params: LevelParams,
                        seed=None) -> Scenery:
    rng = random.Random(seed)
    mood = mood_for(difficulty, params.time_of_day, theme_name)
    preset = choose_preset(theme_name, mood, layout.height, rng)

    # house: back half behind Tux, front half in front of him (he walks inside)
    back, front = THEMES[theme_name].house
    house_x = layout.finish_x + HOUSE_OFFSET
    y = layout.ground[house_x] * T - HOUSE_HEIGHT_PX
    decals = [Decal(back, house_x * T, y, -10), Decal(front, house_x * T, y, 100)]

    return Scenery(
        mood=mood,
        preset_source=preset["source"],
        sky_nodes=preset["nodes"],
        ambient=tuple(preset["ambient"]),
        decor_tiles=place_decorations(layout, theme_name, params.decoration, rng),
        decals=decals,
        house_x=house_x,
    )
