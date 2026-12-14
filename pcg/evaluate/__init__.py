"""
Evaluation of the generators, organised by who owns what.

    Obstacle generator (generators/obstacles.py)
        fitness.py            GA fitness convergence
        personas.py           persona agents play every level (rules in agents.py)

    Level generator (the full pipeline)
        expressive_range.py   expressive range analysis (metrics in metrics.py)

    python -m pcg.evaluate                       run everything (resumable)
    python -m pcg.evaluate.fitness
    python -m pcg.evaluate.personas
    python -m pcg.evaluate.expressive_range

Results go to evaluation/<segment>/<method>/. Long runs can be split with
--budget SECONDS and resumed by running the same command again.
"""
