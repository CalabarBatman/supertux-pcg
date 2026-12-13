# Evaluation Briefing: GA Fitness Convergence (Obstacle Generator)

Checks that the obstacle GA (`pcg/generators/obstacles.py`) improves on random layouts and settles
on good solutions, for every theme and difficulty.

## How the levels are generated

This evaluation runs the obstacle genetic algorithm directly. For each theme,
difficulty, and seed, it starts with 80 random candidate layouts. Across 60
generations, the algorithm keeps layouts that better match the requested enemies,
hazards, pits, vertical movement, variety, and pacing. The evaluation records the
best, average, and worst score for every generation. It does not use hand-built
levels.

## Files

| File | Contents |
|---|---|
| `fitness_runs.csv` | best, average and worst fitness for every run and generation (150 runs x 61 generations) |
| `summary.md` | result tables for the report |
| `figures/fitness_convergence.png` | best fitness per generation, mean and standard deviation, one line per difficulty |
| `figures/fitness_by_theme.png` | final best fitness per theme and difficulty |

## To rerun the evaluation from scratch

From the repo root (`supertux-pcg-magdala-adaptive-music/`):

**1. Install dependencies**
```
pip install -r pcg/requirements.txt
```

**2. Run the GA for every theme, difficulty and seed, and make the graphs**
```
python -m pcg.evaluate.fitness
```

The run takes about 5 minutes. To split it, add `--budget 150` and run the same command again
until it finishes. Finished runs are cached in `evaluation/.cache/fitness/`; delete that folder
for a completely fresh run.

## GA settings used

| Parameter | Value |
|-----------|-------|
| Population | 80 |
| Generations | 60 |
| Crossover | two point, rate 0.6 |
| Mutation | uniform integer, rate 0.3 |
| Per gene mutation | 0.05 |
| Selection | Tournament, k=3 |
| Genes per segment | 4 (pattern, size, height change, enemy count) |
| Level length | 300 tiles |
| Themes | snow, forest, cave |
| Difficulties | 0.1, 0.3, 0.5, 0.7, 0.9 |
| Seeds tested | 0, 10, 20, 30, 40, 50, 60, 70, 80, 90 |

## How fitness is calculated

Fitness = minus 10 x (weighted error between measured and target features)
plus 1.5 x (pattern variety) minus 0.5 per pacing problem minus 0.5 per extra ? block per 100 tiles.

The four features are enemies, hazards, pits and verticality. Higher is better. The variety bonus
lets fitness go above 0.

Generation 0 is the best of 80 random chromosomes, so it works as a random search baseline.

## Results

| Difficulty | Gen 0 best (random) | Final best (mean ± sd) | Gen reaching 95% of final |
|---|---|---|---|
| 0.1 | -2.681 | 1.064 ± 0.070 | 40.4 |
| 0.3 | -0.808 | 1.188 ± 0.088 | 25.0 |
| 0.5 | 0.331 | 1.174 ± 0.096 | 36.4 |
| 0.7 | 0.363 | 1.084 ± 0.159 | 38.6 |
| 0.9 | -0.674 | 0.697 ± 0.167 | 35.0 |

* Every run ends well above its random starting point.
* Most of the improvement happens in the first 25 to 40 generations, then fitness levels off.
* Difficulty 0.9 ends lowest: the hardest targets are the hardest to reach.
* Snow and cave give identical numbers because both themes have spikes, so the GA builds the
  same layout for the same seed. Only tiles, enemy types and scenery differ.
