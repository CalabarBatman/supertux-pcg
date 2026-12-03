"""
The three PCG components. Each takes plain inputs and returns a model object:

    obstacles.generate_obstacles(params, theme)                    -> Layout
    background.generate_background(layout, theme, difficulty, ...) -> Scenery
    music.generate_music(theme, intensity, seed)                   -> Music

Teammates' own components live beside the package and are not modified here:
    pcg/obstacle_gen.py   Moses     obstacle GA
    pcg/music_gen.py      Magdala   music generation
"""
from pcg.generators.background import generate_background  # noqa: F401
from pcg.generators.music import generate_music  # noqa: F401
from pcg.generators.obstacles import generate_obstacles  # noqa: F401
