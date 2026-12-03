"""
The data passed between the parts of the pipeline.

    LevelParams ──► obstacles ──► Layout ──┬──► background ──► Scenery
                                           └──► music ───────► Music
    Layout + Scenery + Music ──► supertux.level_writer ──► .stl text

All positions in Layout are in TILES (x = column, row = 0 at the top).
Conversion to pixels happens only in supertux/level_writer.py.

These classes are the contract between teammates: change a generator's
internals freely, but keep producing these objects.
"""
from dataclasses import asdict, dataclass, field
from typing import Optional

TIMES_OF_DAY = ("auto", "day", "dusk", "night")


def clamp(value, lo, hi):
    return max(lo, min(hi, value))


# ── Input ────────────────────────────────────────────────────────────────────
@dataclass
class LevelParams:
    """
    Every control the generator understands.

    difficulty      0.0 easy .. 1.0 hard. Sets the baseline for everything below.
    length          level length in tiles (official levels are ~300-500)
    theme           "auto", "snow", "forest" or "cave"
    time_of_day     "auto" (from difficulty), "day", "dusk" or "night"
    enemies         multiplier on enemies for this difficulty (1 = normal, 0 = none)
    gaps            multiplier on pits and hazards (0 = none)
    verticality     multiplier on how much the ground climbs and drops
    coins           multiplier on coins (1 = about as many as official levels)
    powerups        number of power-up blocks (None = automatic)
    checkpoints     number of checkpoints (None = one per ~150 tiles)
    decoration      multiplier on trees, rocks and other scenery
    seed            same seed + same settings = same level (None = random)
    """
    difficulty: float = 0.5
    length: int = 300
    theme: str = "auto"
    time_of_day: str = "auto"
    enemies: float = 1.0
    gaps: float = 1.0
    verticality: float = 1.0
    coins: float = 1.0
    powerups: Optional[int] = None
    checkpoints: Optional[int] = None
    decoration: float = 1.0
    seed: Optional[int] = None

    MIN_LENGTH = 80
    MAX_LENGTH = 1000
    MAX_MULTIPLIER = 3.0

    def clamp(self):
        """Force every value into its allowed range (in place). Returns self."""
        self.difficulty = clamp(float(self.difficulty), 0.0, 1.0)
        self.length = int(clamp(int(self.length), self.MIN_LENGTH, self.MAX_LENGTH))
        for name in ("enemies", "gaps", "verticality", "coins", "decoration"):
            setattr(self, name, clamp(float(getattr(self, name)), 0.0, self.MAX_MULTIPLIER))
        if self.time_of_day not in TIMES_OF_DAY:
            self.time_of_day = "auto"
        return self

    def as_dict(self):
        return asdict(self)


# ── Obstacle generator output ────────────────────────────────────────────────
@dataclass
class Enemy:
    type: str             # SuperTux object name, e.g. "snowball"
    x: int
    row: int              # walkers: ground row they stand on; others: exact row
    flying: bool = False


@dataclass
class BonusBlock:
    x: int
    row: int
    contents: Optional[str] = None     # None = coin, else "firegrow", "icegrow", "1up"


@dataclass
class Layout:
    width: int
    height: int
    ground: list                       # surface row per column, None = pit
    ceiling: Optional[list]            # ceiling depth per column (caves) or None
    islands: list                      # (x, row, width) floating platforms
    spikes: list                       # (x, row) spike tiles
    bonus: list                        # [BonusBlock]
    coins: list                        # (x, row)
    enemies: list                      # [Enemy]
    checkpoints: list                  # (x, row)
    spawn: tuple                       # (x, row) of the ground Tux starts on
    finish_x: int                      # first column of the flat finish area
    difficulty: float                  # MEASURED difficulty 0..1
    features: dict                     # measured feature values 0..1
    targets: dict                      # requested feature values 0..1
    patterns: list                     # pattern names, in order
    fitness: float


# ── Background generator output ──────────────────────────────────────────────
@dataclass
class Decal:
    sprite: str           # "/images/..." path
    x: int                # pixels
    y: int                # pixels
    z: int


@dataclass
class Scenery:
    mood: str                          # "day", "dusk", "night" or "cave"
    preset_source: str                 # official level the sky came from
    sky_nodes: list                    # SuperTux text blocks (background, gradient, particles)
    ambient: tuple                     # (r, g, b)
    decor_tiles: list                  # flat tile list for the layer behind Tux
    decals: list                       # [Decal]
    house_x: int                       # column of the finish house


# ── Music generator output ───────────────────────────────────────────────────
@dataclass
class Music:
    track: str            # "/music/<folder>/<name>.music"
    tier: str             # "calm", "moderate" or "intense"
    intensity: float


# ── Pipeline output ──────────────────────────────────────────────────────────
@dataclass
class GeneratedLevel:
    name: str
    theme: str
    params: LevelParams
    layout: Layout
    scenery: Scenery
    music: Music
    stl: str
    path: Optional[str] = None
    preview: Optional[str] = None
    seconds: float = 0.0
    extra: dict = field(default_factory=dict)

    def report(self):
        """Settings + metrics, saved next to each level for the write-up."""
        L = self.layout
        return {
            "name": self.name,
            "file": self.path,
            "theme": self.theme,
            "params": self.params.as_dict(),
            "measured_difficulty": L.difficulty,
            "features": L.features,
            "targets": L.targets,
            "patterns": L.patterns,
            "mood": self.scenery.mood,
            "sky_preset": self.scenery.preset_source,
            "music": self.music.track,
            "counts": {"enemies": len(L.enemies), "coins": len(L.coins),
                       "bonus_blocks": len(L.bonus), "checkpoints": len(L.checkpoints),
                       "width": L.width},
            "seconds": self.seconds,
            "preview": self.preview,
        }
