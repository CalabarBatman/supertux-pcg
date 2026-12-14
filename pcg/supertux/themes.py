"""
The three visual themes: which tiles to paint, which enemies live there, and
which house marks the finish.

Tile palettes were measured from the official levels (pcg/style/learn.py): for
every flat stretch of ground we recorded the tile above the surface, the
surface tile and the tile below it, and kept the most common combinations.

    snow    world1 outdoor levels   (8, 14, 11)        seen 2178 times
    forest  world2 levels           (1001, 1005, 1009) seen 678 times
    cave    world1 underground      (2385, 2388, 2391) seen 970 times

A Palette is (left edge, middle choices, right edge). Middle tiles are picked
at random from the choices, exactly like the official levels mix 11 / 5368 /
5369 so the ground doesn't look tiled. Repeating a choice makes it more likely.
"""
from dataclasses import dataclass
from typing import Optional

WALK, FLY, CEILING = "walk", "fly", "ceiling"


@dataclass(frozen=True)
class Palette:
    left: int
    middle: tuple
    right: int

    def tiles(self):
        return (self.left, *self.middle, self.right)


@dataclass(frozen=True)
class EnemyType:
    official_count: int      # how often official levels use it (selection weight)
    min_difficulty: float    # only appears at or above this difficulty
    kind: str                # WALK, FLY or CEILING


@dataclass(frozen=True)
class Theme:
    name: str
    cap: Palette             # decorative lip drawn above the ground surface
    surface: Palette         # solid walking surface
    fill: Palette            # solid ground below the surface
    island_cap: Palette      # floating platforms ...
    island_surface: Palette
    island_under: Palette
    spike: Optional[int]     # spike tile id, None = theme has no spikes (uses pits)
    enemies: dict            # name -> EnemyType
    house: tuple             # (back decal, front decal) at the finish
    ceiling_fill: Optional[Palette] = None
    ceiling_bottom: Optional[Palette] = None

    @property
    def has_ceiling(self):
        return self.ceiling_fill is not None


THEMES = {
    "snow": Theme(
        name="snow",
        cap=Palette(7, (8,), 9),
        surface=Palette(13, (14,), 15),
        fill=Palette(10, (11,), 12),  # 5368/5369 not in the bundled 0.6.3 tileset
        island_cap=Palette(7, (8,), 9),
        island_surface=Palette(13, (14,), 15),
        island_under=Palette(16, (17,), 18),
        spike=295,  # spike-up tile in the bundled 0.6.3 tileset
        enemies={
            "snowball":         EnemyType(124, 0.0, WALK),
            "mriceblock":       EnemyType(60, 0.0, WALK),
            "jumpy":            EnemyType(96, 0.3, WALK),
            "smartball":        EnemyType(59, 0.3, WALK),
            "bouncingsnowball": EnemyType(35, 0.4, WALK),
            "mrbomb":           EnemyType(46, 0.4, WALK),
            "flyingsnowball":   EnemyType(38, 0.5, FLY),
            "haywire":          EnemyType(35, 0.6, WALK),
            "spiky":            EnemyType(27, 0.6, WALK),
            "short_fuse":       EnemyType(23, 0.7, WALK),
        },
        house=("/images/decal/snow/igloo_bg.png", "/images/decal/snow/igloo_fg.png"),
    ),
    "forest": Theme(
        name="forest",
        cap=Palette(1000, (1001, 1002), 1003),
        surface=Palette(1004, (1005, 1006), 1007),
        fill=Palette(1817, (1009, 1013, 1014, 1009, 1013, 1014, 1010), 1820),
        island_cap=Palette(1000, (1001, 1002), 1003),
        island_surface=Palette(1004, (1005, 1006), 1007),
        island_under=Palette(1016, (1017, 1018), 1019),
        spike=None,
        enemies={
            "walkingleaf": EnemyType(134, 0.0, WALK),
            "snail":       EnemyType(55, 0.0, WALK),
            "jumpy":       EnemyType(73, 0.3, WALK),
            "viciousivy":  EnemyType(156, 0.3, WALK),
            "mrbomb":      EnemyType(19, 0.4, WALK),
            "mrtree":      EnemyType(34, 0.5, WALK),
            "igel":        EnemyType(35, 0.6, WALK),
            "haywire":     EnemyType(27, 0.6, WALK),
            "zeekling":    EnemyType(10, 0.6, FLY),
        },
        house=("/images/decal/forest/rock_house_bg.png", "/images/decal/forest/rock_house_fg.png"),
    ),
    "cave": Theme(
        name="cave",
        cap=Palette(2384, (2385,), 2386),
        surface=Palette(2387, (2388,), 2389),
        fill=Palette(2390, (2391,), 2392),
        island_cap=Palette(2384, (2385,), 2386),
        island_surface=Palette(2387, (2388,), 2389),
        island_under=Palette(2393, (2394,), 2395),
        spike=295,  # spike-up tile in the bundled 0.6.3 tileset
        ceiling_fill=Palette(2390, (2391,), 2392),
        ceiling_bottom=Palette(2393, (2394,), 2395),
        enemies={
            "stalactite": EnemyType(89, 0.3, CEILING),
            "snowball":   EnemyType(124, 0.0, WALK),
            "mriceblock": EnemyType(60, 0.0, WALK),
            "smartball":  EnemyType(59, 0.3, WALK),
            "jumpy":      EnemyType(96, 0.3, WALK),
            "mrbomb":     EnemyType(46, 0.4, WALK),
            "spiky":      EnemyType(27, 0.5, WALK),
            "short_fuse": EnemyType(23, 0.6, WALK),
            "haywire":    EnemyType(35, 0.6, WALK),
        },
        house=("/images/decal/snow/igloo_bg.png", "/images/decal/snow/igloo_fg.png"),
    ),
}

HOUSE_HEIGHT_PX = 192     # igloo / rock house images are 195 px tall; sit them on the ground

# Enemies whose sprites are taller than one tile spawn a little higher
TALL_ENEMIES = {"mrtree", "viciousivy", "igel", "mrbomb", "haywire", "short_fuse"}

# Sprite of each object, used by the previewer (paths relative to data/)
SPRITES = {
    "snowball": "images/creatures/snowball/snowball.sprite",
    "jumpy": "images/creatures/jumpy/snowjumpy.sprite",
    "mriceblock": "images/creatures/laptop/laptop.sprite",
    "smartball": "images/creatures/snowball/smart-snowball.sprite",
    "mrbomb": "images/creatures/mr_bomb/mr_bomb.sprite",
    "bouncingsnowball": "images/creatures/bouncing_snowball/bouncing_snowball.sprite",
    "flyingsnowball": "images/creatures/flying_snowball/flying_snowball.sprite",
    "spiky": "images/creatures/spiky/spiky.sprite",
    "walkingleaf": "images/creatures/walkingleaf/walkingleaf.sprite",
    "snail": "images/creatures/snail/snail.sprite",
    "viciousivy": "images/creatures/vicious_ivy/vicious_ivy.sprite",
    "igel": "images/creatures/igel/igel.sprite",
    "mrtree": "images/creatures/mr_tree/mr_tree.sprite",
    "haywire": "images/creatures/haywire/haywire.sprite",
    "short_fuse": "images/creatures/short_fuse/short_fuse.sprite",
    "zeekling": "images/creatures/zeekling/zeekling.sprite",
    "stalactite": "images/creatures/stalactite/stalactite_ice.sprite",
    "coin": "images/objects/coin/coin.sprite",
    "bonusblock": "images/objects/bonus_block/bonusblock.sprite",
    "firefly": "images/objects/resetpoints/default-resetpoint.sprite",
}


def theme_of_surface(tile_id):
    """Which theme's walking surface a tile belongs to (None if none)."""
    for theme in THEMES.values():
        if tile_id in theme.surface.tiles():
            return theme.name
    return None
