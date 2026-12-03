# SuperTux PCG — COMP 4980 | Thompson Rivers University

**Team:** Daniel Anyogo · Moses Kpughur-Tule · Magdala Nwuke

Procedural content generation for [SuperTux](https://github.com/SuperTux/supertux).
Generates playable levels using genetic algorithms (obstacles, music) and a rule-based approach (backgrounds).

---


## How the project fits together

We do **not** modify or compile SuperTux. We run the official SuperTux game and
feed it level files (`.stl`) that our Python package `pcg` generates. Generated
levels are saved into the game's own level folder, so they show up in the menu.

```
supertux/                          <- this repo
├── play.bat                       <- double-click: opens the generator window
├── setup_game.bat                 <- one-time setup (run again after updating SuperTux)
├── run_tests.bat                  <- checks everything still works
├── game/                          <- the playable game (NOT in git)
│   └── user/levels/pcg/           <- generated levels   (in game: Contrib Levels)
│   └── user/pcg_reports/          <- preview .png + settings/metrics .json per level
└── pcg/                           <- our code (a Python package)
    ├── obstacle_gen.py            <- Moses    his obstacle GA
    ├── music_gen.py               <- Magdala  her music generator
    ├── generators/                <- Daniel   the level pipeline's components
    │   ├── obstacles.py             GA: evolves the layout, assigns enemies
    │   ├── patterns.py              the 8 building blocks + gene decoding
    │   ├── rewards.py               coins, power-ups, checkpoints (rules)
    │   ├── background.py            sky, lighting, decorations (rules)
    │   └── music.py                 official track for the theme and intensity
    ├── model.py                   <- the data passed between parts (the team contract)
    ├── pipeline.py                <- runs the generators, validates, saves
    ├── supertux/                  <- SuperTux file format, tiles, themes, level writer, validator
    ├── style/                     <- measurements of the official levels (style_db.json)
    ├── tools/                     <- launcher window, level previewer
    ├── tests/                     <- automated tests (python -m pytest pcg/tests)
    ├── game.py, settings.py, cli.py
    └── requirements.txt
```

**The pipeline.** `LevelParams` (your controls) → `obstacles` returns a `Layout`
→ `background` returns `Scenery` and `music` returns `Music` → the level writer
turns them into a `.stl`, which is validated against the game's real files and saved.

1. **Layout.** A GA evolves a sequence of level patterns (run, step,
   gap, stairs, islands, spikes, bonus, plateau). Fitness is how close the
   level's measured features (enemies, hazards, pits, verticality) are to the
   targets from your controls, plus variety, minus pacing problems. The decoder
   repairs impossible jumps, so every level can be finished.
2. **Background.** Rules pick the mood from the difficulty (or the
   time-of-day control), choose a matching official sky, and stamp official
   decorations onto flat ground.
3. **Music.** Picks a track that fits the theme and intensity.

**Learning from the official levels.** `pcg/style/learn.py` scans the 99 levels
that ship with the game and records every sky setup, every decoration that
stands on ground, and enemies/coins/blocks per 100 tiles.

**Who edits what.** Each person only edits their own files, so branches merge
without conflicts. Moses's `pcg/obstacle_gen.py` and Magdala's `pcg/music_gen.py`
are theirs; everything else under `pcg/` is the level pipeline (Daniel). The
pipeline currently uses its own layout GA and track picker. To plug a
teammate's generator in, it needs to return the objects defined in
`pcg/model.py` (`Layout` for obstacles, `Music` for music).

---

## Team setup (do this once)

1. Install [Git](https://git-scm.com/), [Python 3](https://www.python.org/downloads/)
   (tick "Add Python to PATH"), and [SuperTux 0.7.0](https://www.supertux.org/download.html)
   to the default location (`C:\Program Files\SuperTux`).
2. Clone the repo and switch to your branch:
   ```cmd
   git clone https://github.com/CalabarBatman/supertux-pcg.git supertux
   cd supertux
   git checkout <your-name>/<your-part>
   ```
3. Double-click **`setup_game.bat`**. It copies the game into `game\` and installs
   the Python packages.

---

## Generating and playing a level

Double-click **`play.bat`**. The generator window opens:

| Control | What it does |
|---|---|
| Difficulty | 0 = easy, 1 = hard. Sets the baseline for everything else |
| Length | Level length in tiles (official levels are ~300–500) |
| Enemies / Pits & hazards / Hills & steps | Multipliers on top of the difficulty (0 turns it off) |
| Coins, Scenery | Multipliers (1 = like the official levels) |
| Power-up blocks, Checkpoints | Exact number, or auto |
| Theme | snow, forest, cave, or auto |
| Time of day | day, dusk, night, or auto (harder = darker) |
| Seed | Same seed + same settings = same level |

Click **Generate** to build a level and see a preview, then **Open game** and go to
**Start Game → Contrib Levels → User Contrib Levels → PCG Generated Levels**.
If the game is already open, back out of the menu and go in again to see new levels.

Command line (run from the repo folder, same controls):

```cmd
python -m pcg --difficulty 0.7 --length 500 --theme forest --enemies 1.5
python -m pcg --help
python -m pcg.tools.preview game\data\levels\world1\journey_begins.stl   REM picture of any level
```

## Checking nothing broke

Double-click **`run_tests.bat`** (or `python -m pytest pcg\tests`). The tests check
the file format, that thousands of random chromosomes all decode to levels that
can be crossed, that the GA hits its targets, that every theme and setting
produces a level the game can load, and that fixed settings still produce exactly
the same levels as before. If you change a generator on purpose, refresh those
reference levels with `set PCG_UPDATE_GOLDEN=1` before running the tests once.

Every level also gets a `.json` in `game\user\pcg_reports\` with its settings,
target vs measured features, patterns used and counts. Use these for the report.

Open the game through `play.bat` (not the Start Menu shortcut), since that is the
copy that has the levels.

---

## Daily workflow

```cmd
git pull                        # get teammates' latest changes
# ... work on your file in pcg/ ...
git add pcg/your_file.py
git commit -m "describe what you changed"
git push
```

After pulling changes, re-run `git submodule update --init --recursive` only if
someone updated the submodules (rare).

---

## Who does what

| Component | File | Method | Owner |
|-----------|------|--------|-------|
| Obstacle generation | `pcg/obstacle_gen.py` | Genetic Algorithm (DEAP) | Moses |
| Music generation | `pcg/music_gen.py` | Genetic Algorithm (DEAP) | Magdala |
| Level generation | everything else in `pcg/` (generators, pipeline, supertux, style, tools, tests) | Layout GA + rule-based scenery, writes + validates levels | Daniel |

---

## References

1. Broadbent & Corradini (2024) — GA terrain generation, IEEE EAIS
2. Yap et al. (2021) — GA music composition, IEEE SCOReD
3. Togelius et al. (2011) — Search-based PCG taxonomy
4. Schaa & Barriga (2024) — Platform level generator evaluation
