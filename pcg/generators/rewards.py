"""
Rewards for the obstacle generator: coins, power ups and checkpoints.

They are placed by simple rules after the GA has built the layout. They help
the player rather than challenge them, so they are kept out of the fitness.

    coins        arcs over every pit (they show the jump), then rows over flat
                 ground, until the budget (coins slider x official density) is used
    power ups    some ? blocks get a power up; extra blocks are added if needed
    checkpoints  evenly spaced, snapped to the nearest flat ground
"""
from pcg.generators.patterns import BONUS_HEIGHT, END_RUN, START_RUN
from pcg.model import BonusBlock

COINS_PER_100_TILES = 10        # median of the official levels
TILES_PER_CHECKPOINT = 150      # default: one checkpoint every 150 tiles
POWERUP_CONTENTS = ["firegrow", "icegrow"]


def place_coins(draft, params, rng):
    """Coin arcs over pits first, then short rows over flat ground."""
    width = len(draft.ground)
    budget = int(round(COINS_PER_100_TILES * width / 100 * params.coins))
    coins = []
    for x0, x1, row in draft.air:
        if len(coins) >= budget:
            break
        span = x1 - x0 + 2
        for k in range(span):
            t = k / max(1, span - 1)
            lift = 4 * t * (1 - t)                       # parabola, 1 at the middle
            coins.append((x0 - 1 + k, row - 2 - round(2 * lift)))
    # rows of coins go on flat stretches of 6 or more tiles without ? blocks
    runs = [s for s in draft.slots if s[1] - s[0] >= 6]
    rng.shuffle(runs)
    for x0, x1, row in runs:
        if len(coins) >= budget:
            break
        if any(x0 <= bx < x1 for bx, _ in draft.bonus):
            continue
        n = min(5, x1 - x0 - 2)
        start = x0 + (x1 - x0 - n) // 2
        coins += [(start + k, row - 3) for k in range(n)]
    return coins[:budget] if params.coins > 0 else []


def place_powerups(draft, params, rng):
    """Turn some ? blocks into power ups. Easier and longer levels get more."""
    width = len(draft.ground)
    blocks = [BonusBlock(x, row) for x, row in draft.bonus]
    wanted = params.powerups if params.powerups is not None else \
        max(1, round(width / 250 * (1.6 - params.difficulty)))

    # add blocks on flat ground if the level does not have enough
    spare = [s for s in draft.slots if s[1] - s[0] >= 4]
    while len(blocks) < wanted and spare:
        x0, x1, row = spare.pop(rng.randrange(len(spare)))
        blocks.append(BonusBlock((x0 + x1) // 2, row - BONUS_HEIGHT))
    blocks.sort(key=lambda b: b.x)

    # spread the power ups evenly; long levels get a 1up as the last one
    if wanted and blocks:
        picks = [blocks[int(i * len(blocks) / wanted)] for i in range(min(wanted, len(blocks)))]
        for b in picks:
            b.contents = rng.choice(POWERUP_CONTENTS)
        if width >= 400 and len(picks) >= 3:
            picks[-1].contents = "1up"
    return blocks


def place_checkpoints(draft, params):
    """Evenly spaced checkpoints, each moved to the closest flat ground."""
    width = len(draft.ground)
    count = params.checkpoints if params.checkpoints is not None else width // TILES_PER_CHECKPOINT
    points = []
    for i in range(1, count + 1):
        want = START_RUN + (width - START_RUN - END_RUN) * i // (count + 1)
        best = min(draft.slots, key=lambda s: abs((s[0] + s[1]) // 2 - want), default=None)
        if best:
            points.append(((best[0] + best[1]) // 2, best[2]))
    return points


def place_rewards(draft, params, rng):
    """Return (coins, bonus blocks, checkpoints). Coins never overlap ? blocks."""
    coins = place_coins(draft, params, rng)
    blocks = place_powerups(draft, params, rng)
    occupied = {(b.x, b.row) for b in blocks}
    coins = [c for c in coins if c not in occupied]
    return coins, blocks, place_checkpoints(draft, params)
