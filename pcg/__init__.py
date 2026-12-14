"""
SuperTux procedural content generation — COMP 4980, Thompson Rivers University.

Package layout
--------------
    pcg/
    ├── generators/      the components the level pipeline runs
    │   ├── obstacles.py     obstacle generator (GA): layout and enemies
    │   ├── patterns.py      the level building blocks the GA arranges
    │   ├── rewards.py       coins, power-ups, checkpoints (rules)
    │   ├── background.py    sky, lighting, scenery (rules)
    │   └── music.py         official track for the theme and intensity
    ├── obstacle_gen.py  older standalone obstacle GA, kept for reference (not used)
    ├── music_gen.py     Magdala's music generator (her file, untouched)
    ├── supertux/        everything that knows SuperTux's file formats
    ├── style/           measurements of the official levels (style_db.json)
    ├── evaluate/        evaluation of the generators (see evaluation/README.md)
    ├── tools/           the launcher window and the level previewer
    ├── model.py         the data passed between the parts (LevelParams, Layout...)
    ├── pipeline.py      runs the generators and saves the level
    ├── game.py          finding, configuring and launching the game
    ├── settings.py      paths and constants
    └── cli.py           command line (python -m pcg)
"""
