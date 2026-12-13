# Evaluation

Results are organised by segment, then by method. Every run uses fixed seeds, so it can be repeated.

Each method folder has the same layout:

```
<method>/
    Evaluation_Briefing.md   what the evaluation is, settings, results, how to rerun it
    summary.md               result tables for the report
    *.csv                    raw data
    figures/                 graphs
```

## How the evaluation levels are made

The levels used in the evaluations are made by the level generator. They are not
hand-built test levels. For each level, the generator receives a theme, a target
difficulty, a length, and a fixed seed. Its genetic algorithm creates possible
layouts, scores them against the requested features (enemies, hazards, pits, and
vertical movement), and keeps improving the best layout. The finished layout is
then given its theme-specific enemies, rewards, scenery, and music.

The persona and expressive-range evaluations share the same 225 generated levels:
3 themes x 5 difficulties x 15 fixed seeds. The levels are cached so both
evaluations measure the same data. The fitness-convergence evaluation separately
runs the genetic algorithm 150 times and records how its scores improve from the
initial random population to the final generation.

```
evaluation/
    obstacle_gen/
        fitness_convergence/
        persona_agents/
    level_gen/
        expressive_range/
    music_gen/
```

## Obstacle generator (Moses)

| Method | Command | Folder |
|---|---|---|
| GA fitness convergence | `python -m pcg.evaluate.fitness` | `obstacle_gen/fitness_convergence/` |
| Persona agents | `python -m pcg.evaluate.personas` | `obstacle_gen/persona_agents/` |

**GA fitness convergence.** The obstacle GA runs 150 times (3 themes, 5 difficulties,
10 seeds) and the best, average and worst fitness of every generation is saved.
Generation 0 is the best of 80 random layouts, which works as a random search baseline.

**Persona agents.** Four simulated players play all 225 grid levels on the tile grid:
rusher (fastest route), cautious (avoids enemies, spikes and risky jumps), collector
(goes for coins) and fighter (stomps enemies). For each run we save finished, path
length, jumps, risky jumps, damage, coins collected, enemies defeated and an enjoyment
score. Balance is how much the four enjoyment scores disagree on a level.

## Level generator

| Method | Command | Folder |
|---|---|---|
| Expressive range | `python -m pcg.evaluate.expressive_range` | `level_gen/expressive_range/` |

**Expressive range** (Smith and Whitehead 2010, Horn et al. 2014). 225 levels
(3 themes, 5 difficulties, 15 seeds) are measured for leniency, linearity, density,
pits, enemies, spikes and coins per 100 tiles, pattern variety and novelty between
seeds, then plotted as heatmaps.

## Music generator

`music_gen/` is for the music evaluations (fitness convergence and the second method).

## Running

`python -m pcg.evaluate` runs everything. A long run can be split with `--budget 150`;
run the same command again and it continues where it stopped (levels are cached in `.cache/`).
The persona agents and expressive range share the same 225 cached levels.

## Limitations

* The agents play a tile graph model of the level (walks and jumps within Tux's reach),
  not the SuperTux engine, so physics and enemy movement are simplified.
* Snow and cave levels with the same seed have the same obstacle layout (both themes have
  spikes); only tiles, enemy types and scenery differ.
