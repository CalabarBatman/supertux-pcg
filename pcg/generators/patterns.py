"""
Level building blocks for the obstacle generator, and how genes become geometry.

A level is a sequence of segments. Each segment is 4 genes:

    [pattern, size, height change, enemy count]

The pattern is one of these shapes, all seen in the official levels:

    run      flat ground                    step     ground goes up or down
    gap      a pit to jump over             stairs   2 to 4 steps up or down
    islands  a wide pit crossed on small    spikes   a dip lined with spikes
             floating platforms                      (themes without spikes use a gap)
    bonus    a row of ? blocks              plateau  a raised block to hop over

decode() repairs impossible geometry (a pit too wide for the height difference
is narrowed, a step too tall is lowered), so every chromosome is a playable
level and the GA only has to search for style.

Positions are in tiles and row 0 is the top of the level.
"""
from dataclasses import dataclass, field

from pcg.model import clamp

# Geometry
HEIGHT = 30              # level height in tiles
BASE_ROW = 20            # ground row at the start
MIN_ROW = 10             # highest the ground may go
MAX_ROW = 25             # lowest the ground may go, leaving ground underneath
START_RUN = 10           # safe flat start for Tux
END_RUN = 30             # flat finish area for the house and end triggers
MAX_JUMP_W = 5           # widest pit Tux clears comfortably
MAX_JUMP_H = 3           # highest step Tux climbs comfortably
BONUS_HEIGHT = 4         # ? blocks float this many rows above the ground

# Genes
PATTERNS = ["run", "step", "gap", "stairs", "islands", "spikes", "bonus", "plateau"]
RUN, STEP, GAP, STAIRS, ISLANDS, SPIKES, BONUS, PLATEAU = range(len(PATTERNS))
HARD = {GAP, ISLANDS, SPIKES}             # patterns that can kill Tux

GENES_PER_SEGMENT = 4
GENE_LOW = [0, 0, -3, 0]                  # pattern, size, height change, enemies
GENE_HIGH = [len(PATTERNS) - 1, 7, 3, 3]


@dataclass
class Draft:
    """Geometry being built by decode(). It becomes a model.Layout later."""
    ground: list = field(default_factory=list)       # surface row per column, None for a pit
    islands: list = field(default_factory=list)      # (x, row, width)
    spikes: list = field(default_factory=list)       # (x, row)
    bonus: list = field(default_factory=list)        # (x, row)
    slots: list = field(default_factory=list)        # (x0, x1, row) flat ground where walkers can go
    air: list = field(default_factory=list)          # (x0, x1, row) pits where flyers can go
    patterns: list = field(default_factory=list)     # (pattern, x_start)
    enemy_genes: list = field(default_factory=list)  # (slot or air index, count, in_air)
    hazards: int = 0                                 # number of hard segments placed
    row: int = BASE_ROW                              # current ground height

    @property
    def x(self):
        """Next free column."""
        return len(self.ground)

    def flat(self, width, row=None):
        """Add flat ground and return its first column."""
        x0 = self.x
        self.ground += [self.row if row is None else row] * width
        return x0

    def pit(self, width):
        """Add a pit and return its first column."""
        x0 = self.x
        self.ground += [None] * width
        return x0

    def walkable(self, width):
        """Flat ground at the current height that enemies may stand on."""
        x0 = self.flat(width)
        self.slots.append((x0, x0 + width, self.row))
        return x0

    def move(self, dh):
        """Change the ground height, staying inside the allowed rows."""
        self.row = clamp(self.row + dh, MIN_ROW, MAX_ROW)


# Patterns: each function adds one segment to the draft
def _run(d, size, dh, has_spikes):
    d.walkable(4 + size)


def _step(d, size, dh, has_spikes):
    step = dh if dh else (1 if size % 2 else -1)        # a step always changes height
    new = clamp(d.row + step, MIN_ROW, MAX_ROW)
    if d.row - new > MAX_JUMP_H:                          # repair: too tall to climb
        new = d.row - MAX_JUMP_H
    d.row = new
    d.walkable(3 + size // 2)


def _gap(d, size, dh, has_spikes):
    width = 2 + min(size, 3)
    new = clamp(d.row + clamp(dh, -2, 2), MIN_ROW, MAX_ROW)
    while width + max(0, d.row - new) > MAX_JUMP_W:       # repair: the jump must be possible
        if d.row - new > 0:
            new += 1
        else:
            width -= 1
    x0 = d.pit(width)
    d.air.append((x0, x0 + width, min(d.row, new)))
    d.row = new
    d.walkable(3 + size % 3)
    d.hazards += 1


def _stairs(d, size, dh, has_spikes):
    steps = 2 + size % 3
    direction = -1 if dh < 0 else 1                       # negative means climbing
    for k in range(steps):
        d.move(direction)
        d.flat(2 if k < steps - 1 else 3)


def _islands(d, size, dh, has_spikes):
    x0 = d.x
    end = x0 + 7 + size
    # place small platforms with 2 or 3 tile gaps until the segment is full
    cursor, k = x0, 0
    while True:
        gap = (2, 3)[(size + k) % 2]
        if cursor + gap + 2 + 3 > end:
            break
        width = 2 + (k + size) % 2
        row = clamp(d.row - 1 - (k % 2), MIN_ROW, MAX_ROW)
        d.islands.append((cursor + gap, row, width))
        cursor += gap + width
        k += 1
    pit_width = max(cursor - x0 + 3, 4)
    d.pit(pit_width)
    d.air.append((x0, x0 + pit_width, d.row))
    d.move(clamp(dh, -1, 1))
    d.walkable(4)
    d.hazards += 1


def _spikes(d, size, dh, has_spikes):
    width = 2 + min(size, 3)
    d.flat(2)
    dip = clamp(d.row + 1, MIN_ROW, MAX_ROW + 1)          # spikes sit in a one tile dip
    x0 = d.flat(width, dip)
    d.spikes += [(x, dip - 1) for x in range(x0, x0 + width)]
    d.walkable(3)
    d.hazards += 1


def _bonus(d, size, dh, has_spikes):
    x0 = d.walkable(6 + size // 2)
    d.bonus += [(x0 + 2 + k, d.row - BONUS_HEIGHT) for k in range(1 + size % 3)]


def _plateau(d, size, dh, has_spikes):
    top = clamp(d.row - (1 + abs(dh) % MAX_JUMP_H), MIN_ROW, MAX_ROW)   # 1 to 3 rows high
    d.flat(2)
    width = 3 + size % 4
    x0 = d.flat(width, top)
    d.slots.append((x0, x0 + width, top))
    d.flat(2)


# pattern gene value to the function that builds it
BUILDERS = {RUN: _run, STEP: _step, GAP: _gap, STAIRS: _stairs,
            ISLANDS: _islands, SPIKES: _spikes, BONUS: _bonus, PLATEAU: _plateau}


# Decoding
def decode(genes, length, has_spikes, hazards=True):
    """Turn a chromosome into a Draft of the requested length plus the finish area."""
    d = Draft()
    d.flat(START_RUN)
    limit = length - END_RUN                                # leave room for the finish area

    for i in range(0, len(genes), GENES_PER_SEGMENT):
        if d.x >= limit:
            break                                           # level is long enough, extra genes unused
        pattern, size, dh, enemies = genes[i:i + GENES_PER_SEGMENT]
        if pattern == SPIKES and not has_spikes:
            pattern = GAP
        if not hazards and pattern in HARD:
            pattern = RUN                                   # user turned hazards off
        d.patterns.append((pattern, d.x))
        slots_before = len(d.slots)

        BUILDERS[pattern](d, size, dh, has_spikes)

        if enemies:
            if pattern in (GAP, ISLANDS) and enemies >= 3:
                d.enemy_genes.append((len(d.air) - 1, 1, True))     # one flyer over the pit
            elif len(d.slots) > slots_before:
                d.enemy_genes.append((len(d.slots) - 1, enemies, False))

    if d.x < limit:                                         # pad to the requested length
        d.walkable(limit - d.x)
    d.flat(END_RUN)
    return d


def enemy_spots(d):
    """Turn the enemy genes into (x, row, in_air) positions."""
    spots = []
    for index, count, in_air in d.enemy_genes:
        if in_air:
            x0, x1, row = d.air[index]
            spots.append(((x0 + x1) // 2, row - 4, True))
            continue
        x0, x1, row = d.slots[index]
        usable = list(range(x0 + 1, x1 - 1))
        if not usable:
            continue
        step = max(2, len(usable) // max(1, count))         # spread enemies along the ground
        for k in range(count):
            i = k * step + step // 2
            if i < len(usable):
                spots.append((usable[i], row, False))
    return spots
