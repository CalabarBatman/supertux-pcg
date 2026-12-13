"""
The three PCG components. Each takes plain inputs and returns a model object:

    obstacles.generate_obstacles(params, theme)                    -> Layout
    background.generate_background(layout, theme, difficulty, ...) -> Scenery
    music.generate_music(theme, intensity, seed)                   -> Music

Owners:
    obstacles.py, patterns.py, rewards.py   Moses     obstacle generator (GA)
    music.py (and pcg/music_gen.py)         Magdala   music
    background.py                           Daniel    background and scenery

pcg/obstacle_gen.py is an older standalone obstacle GA kept for reference.
The pipeline does not use it.
"""
from pcg.generators.background import generate_background  # noqa: F401
from pcg.generators.music import generate_music  # noqa: F401
from pcg.generators.obstacles import generate_obstacles  # noqa: F401
