"""
Runs the whole pipeline for one level and saves it into the game.

    LevelParams
        │
        ▼
    obstacles   (GA)    ──► Layout, measured difficulty
        ├─────────────────► background (rules) ──► Scenery
        └─────────────────► music               ──► Music
                                  │
    supertux.level_writer ──► .stl text ──► supertux.validate
                                  │
    game/user/levels/pcg/<name>.stl          (in-game: Contrib Levels)
    game/user/pcg_reports/<name>.json/.png   (settings, metrics, preview)
"""
import json
import random
import time

from pcg import game
from pcg.generators import generate_background, generate_music, generate_obstacles
from pcg.model import GeneratedLevel, LevelParams
from pcg.settings import LEVELSET_DIR, REPORT_DIR, USER_DIR
from pcg.supertux.level_writer import level_text
from pcg.supertux.runtime_compat import normalize
from pcg.supertux.themes import THEMES
from pcg.supertux.validate import validate


class InvalidLevel(RuntimeError):
    pass


def resolve(params: LevelParams):
    """Copy of params with ranges enforced, a seed, and a concrete theme."""
    p = LevelParams(**params.as_dict()).clamp()
    if p.seed is None:
        p.seed = random.randrange(100000)
    if p.theme not in THEMES:
        p.theme = random.Random(p.seed).choice(sorted(THEMES))
    return p


def level_name(p: LevelParams):
    return f"{p.theme.capitalize()} d{int(p.difficulty * 100):02d} len{p.length} #{p.seed}"


def file_stem(p: LevelParams):
    return f"pcg_{p.theme}_d{int(p.difficulty * 100):03d}_l{p.length}_s{p.seed}"


def build(params: LevelParams, log=None) -> GeneratedLevel:
    """Generate one level in memory (nothing is saved). Raises InvalidLevel."""
    log = log or (lambda *a: None)
    start = time.time()
    p = resolve(params)
    log(f"\n=== {p.theme}  difficulty {p.difficulty:.2f}  length {p.length}  seed {p.seed} ===")

    layout = generate_obstacles(p, p.theme)
    log(f"  layout  : measured difficulty {layout.difficulty:.2f}, {len(layout.enemies)} enemies, "
        f"{len(layout.coins)} coins, {len(layout.bonus)} ? blocks, "
        f"{len(layout.checkpoints)} checkpoints")

    scenery = generate_background(layout, p.theme, layout.difficulty, p, seed=p.seed)
    log(f"  scenery : {scenery.mood} sky from {scenery.preset_source}, "
        f"{sum(1 for t in scenery.decor_tiles if t)} decoration tiles")

    music = generate_music(p.theme, layout.difficulty, seed=p.seed)
    log(f"  music   : {music.track}")

    name = level_name(p)
    stl = normalize(level_text(layout, scenery, music, p.theme, name, seed=p.seed))
    problems = validate(stl)
    if problems:
        raise InvalidLevel("level failed validation:\n  - " + "\n  - ".join(problems))

    return GeneratedLevel(name=name, theme=p.theme, params=p, layout=layout, scenery=scenery,
                          music=music, stl=stl, seconds=round(time.time() - start, 2))


def generate(params: LevelParams, preview=True, log=print) -> GeneratedLevel:
    """Generate one level and save it (+ report and preview) into the game."""
    game.require_game_data()
    game.ensure_levelset()
    level = build(params, log)

    stem = file_stem(level.params)
    from tools.music_generator import export_level_song
    song_path = export_level_song(
        level.layout, level.theme, level.params.seed, USER_DIR, stem
    )
    log(f"  song    : {song_path.name}")
    path = LEVELSET_DIR / f"{stem}.stl"
    path.write_text(level.stl, encoding="utf-8")
    level.path = str(path)
    if preview:
        from pcg.tools.preview import render
        level.preview = str(render(path, REPORT_DIR / f"{stem}.png", scale=0.35, strip=150))
    (REPORT_DIR / f"{stem}.json").write_text(json.dumps(level.report(), indent=1), encoding="utf-8")
    log(f'  saved   : "{level.name}"  ({level.seconds}s)')
    return level
