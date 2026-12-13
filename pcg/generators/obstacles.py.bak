"""
Layout generation with a Genetic Algorithm — the level pipeline's built-in
layout generator.

(Moses's own obstacle GA is pcg/obstacle_gen.py; this package doesn't modify it.)

    generate_obstacles(params, theme) -> model.Layout

How it works
------------
1. Targets.   The controls become target values (0..1) for four features:
              enemies, hazards, pits and verticality (targets_for()).
2. Evolve.    DEAP evolves chromosomes of level segments (see patterns.py).
              Fitness = closeness to the targets + variety - pacing problems.
3. Finish.    The best chromosome is decoded; enemies get concrete types
              (weighted by how often official levels use them), caves get a
              ceiling, and rewards are placed by rules (rewards.py).

Measured difficulty = weighted mix of the measured features, so with all
multipliers at 1 it lands close to the requested difficulty.
"""
import math
import random

from deap import algorithms, base, creator, tools

from pcg.generators import patterns as P
from pcg.generators.rewards import place_rewards
from pcg.model import Enemy, LevelParams, Layout, clamp
from pcg.supertux.themes import CEILING, FLY, THEMES, WALK

# ── GA settings ──────────────────────────────────────────────────────────────
GENERATIONS = 60
POPULATION = 80
CROSSOVER_P = 0.6
MUTATION_P = 0.3
GENE_MUTATION_P = 0.05
TOURNAMENT = 3
TILES_PER_SEGMENT = 6          # chromosome gets length / 6 segments (+ spare)

# ── Features ─────────────────────────────────────────────────────────────────
# Each feature is normalised to 0..1 by a cap (roughly the busiest official levels)
CAPS = {
    "enemies": 10.0,           # enemies per 100 tiles
    "hazards": 8.0,            # pits / spike zones per 100 tiles
    "pits": 0.25,              # fraction of the level that is pit
    "verticality": 25.0,       # rows climbed or dropped per 100 tiles
}
WEIGHTS = {"enemies": 0.30, "hazards": 0.30, "pits": 0.15, "verticality": 0.25}

# ── Fitness weights ──────────────────────────────────────────────────────────
TARGET_WEIGHT = 10.0           # per unit of weighted target error
VARIETY_WEIGHT = 1.5           # per unit of normalised pattern entropy
PACING_PENALTY = 0.5           # per hard pattern that is the 3rd+ in a row
BLOCKS_PER_100_LIMIT = 2.5     # more ? blocks than this are penalised ...
BLOCKS_PENALTY = 0.5           # ... by this much per extra block per 100 tiles

CEILING_CHANCE = 0.3           # in caves, chance a walker spot becomes an icicle

if not hasattr(creator, "FitnessMax"):
    creator.create("FitnessMax", base.Fitness, weights=(1.0,))
if not hasattr(creator, "Individual"):
    creator.create("Individual", list, fitness=creator.FitnessMax)


# ── Targets and measurement ──────────────────────────────────────────────────
def targets_for(params: LevelParams):
    d = params.difficulty
    return {
        "enemies": clamp(d * params.enemies, 0, 1),
        "hazards": clamp(d * params.gaps, 0, 1),
        "pits": clamp(d * params.gaps, 0, 1),
        "verticality": clamp((0.15 + 0.85 * d) * params.verticality, 0, 1),
    }


def measure(draft):
    """(features 0..1, difficulty 0..1) of a decoded draft."""
    width = len(draft.ground)
    per100 = 100.0 / width
    enemies = len(P.enemy_spots(draft))
    pits = sum(1 for g in draft.ground if g is None) + len(draft.spikes)
    climb, previous = 0, None
    for g in draft.ground:
        if g is not None:
            if previous is not None:
                climb += abs(g - previous)
            previous = g
    features = {
        "enemies": min(1.0, enemies * per100 / CAPS["enemies"]),
        "hazards": min(1.0, draft.hazards * per100 / CAPS["hazards"]),
        "pits": min(1.0, pits / width / CAPS["pits"]),
        "verticality": min(1.0, climb * per100 / CAPS["verticality"]),
    }
    return features, sum(WEIGHTS[k] * features[k] for k in features)


def _variety(pattern_ids):
    """Shannon entropy of pattern use, 0 (one pattern) .. 1 (all equally)."""
    n = max(1, len(pattern_ids))
    counts = [pattern_ids.count(p) for p in set(pattern_ids)]
    return -sum(c / n * math.log(c / n) for c in counts) / math.log(len(P.PATTERNS))


def _pacing_problems(pattern_ids):
    """How many hard patterns come 3rd (or later) in an unbroken hard streak."""
    streak = problems = 0
    for p in pattern_ids:
        streak = streak + 1 if p in P.HARD else 0
        problems += streak >= 3
    return problems


def fitness(draft, targets):
    features, _ = measure(draft)
    error = sum(WEIGHTS[k] * abs(features[k] - targets[k]) for k in features)
    ids = [p for p, _ in draft.patterns]
    extra_blocks = max(0.0, len(draft.bonus) * 100 / len(draft.ground) - BLOCKS_PER_100_LIMIT)
    return (-TARGET_WEIGHT * error
            + VARIETY_WEIGHT * _variety(ids)
            - PACING_PENALTY * _pacing_problems(ids)
            - BLOCKS_PENALTY * extra_blocks)


# ── Evolution ────────────────────────────────────────────────────────────────
def evolve(params: LevelParams, has_spikes, targets):
    """Run the GA; returns the best chromosome (DEAP uses the global random)."""
    random.seed(params.seed)
    segments = params.length // TILES_PER_SEGMENT + 6
    low, high = P.GENE_LOW * segments, P.GENE_HIGH * segments
    hazards = params.gaps > 0

    def evaluate(genes):
        return (fitness(P.decode(genes, params.length, has_spikes, hazards), targets),)

    tb = base.Toolbox()
    tb.register("individual", tools.initIterate, creator.Individual,
                lambda: [random.randint(low[i], high[i]) for i in range(len(low))])
    tb.register("population", tools.initRepeat, list, tb.individual)
    tb.register("evaluate", evaluate)
    tb.register("mate", tools.cxTwoPoint)
    tb.register("mutate", tools.mutUniformInt, low=low, up=high, indpb=GENE_MUTATION_P)
    tb.register("select", tools.selTournament, tournsize=TOURNAMENT)

    best = tools.HallOfFame(1)
    algorithms.eaSimple(tb.population(n=POPULATION), tb, cxpb=CROSSOVER_P, mutpb=MUTATION_P,
                        ngen=GENERATIONS, halloffame=best, verbose=False)
    return best[0]


# ── Finishing touches ────────────────────────────────────────────────────────
def make_ceiling(width, rng):
    """Cave ceiling depth per column: a gentle random walk, 2-4 rows deep."""
    ceiling, depth = [], 3
    while len(ceiling) < width:
        ceiling += [depth] * rng.randint(3, 7)
        depth = clamp(depth + rng.choice((-1, 1)), 2, 4)
    return ceiling[:width]


def assign_enemies(draft, theme, params, ceiling, rng):
    """Give every enemy spot a type suited to the theme, difficulty and place."""
    if params.enemies <= 0:
        return []
    allowed = {n: e for n, e in theme.enemies.items()
               if e.min_difficulty <= params.difficulty + 0.05}
    of_kind = lambda kind: [n for n, e in allowed.items() if e.kind == kind]
    walkers = of_kind(WALK)
    flyers = of_kind(FLY) or walkers
    hangers = of_kind(CEILING)

    def pick(names):
        return rng.choices(names, [allowed[n].official_count for n in names])[0]

    enemies = []
    for x, row, in_air in P.enemy_spots(draft):
        if ceiling and hangers and not in_air and rng.random() < CEILING_CHANCE:
            enemies.append(Enemy(pick(hangers), x, ceiling[x], flying=True))
            continue
        kind = pick(flyers if in_air else walkers)
        flying = allowed[kind].kind == FLY
        if not flying and draft.ground[x] is None:
            continue
        enemies.append(Enemy(kind, x, row, flying))
    return enemies


# ── Public API ───────────────────────────────────────────────────────────────
def generate_obstacles(params: LevelParams, theme_name) -> Layout:
    theme = THEMES[theme_name]
    rng = random.Random(params.seed)
    has_spikes = theme.spike is not None
    targets = targets_for(params)

    genes = evolve(params, has_spikes, targets)
    draft = P.decode(genes, params.length, has_spikes, params.gaps > 0)
    features, difficulty = measure(draft)
    width = len(draft.ground)

    ceiling = make_ceiling(width, rng) if theme.has_ceiling else None
    enemies = assign_enemies(draft, theme, params, ceiling, rng)
    coins, blocks, checkpoints = place_rewards(draft, params, rng)

    return Layout(
        width=width,
        height=P.HEIGHT,
        ground=draft.ground,
        ceiling=ceiling,
        islands=draft.islands,
        spikes=draft.spikes,
        bonus=blocks,
        coins=coins,
        enemies=enemies,
        checkpoints=checkpoints,
        spawn=(3, P.BASE_ROW),
        finish_x=width - P.END_RUN,
        difficulty=round(difficulty, 3),
        features={k: round(v, 3) for k, v in features.items()},
        targets={k: round(v, 3) for k, v in targets.items()},
        patterns=[P.PATTERNS[p] for p, _ in draft.patterns],
        fitness=round(genes.fitness.values[0], 3),
    )
