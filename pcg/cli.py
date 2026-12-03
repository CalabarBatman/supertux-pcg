"""
Command-line generator.

    python -m pcg                                  # easy + medium + hard, 300 tiles
    python -m pcg --difficulty 0.7 --length 500 --theme forest
    python -m pcg --enemies 1.5 --gaps 0.5 --coins 2 --play
    python -m pcg --help                           # every option
"""
import argparse
import random
import sys

from pcg import game, pipeline
from pcg.model import TIMES_OF_DAY, LevelParams
from pcg.settings import MENU_PATH
from pcg.supertux.themes import THEMES

DEFAULT_SET = (0.2, 0.5, 0.8)


def parse_args(argv=None):
    d = LevelParams()
    ap = argparse.ArgumentParser(prog="python -m pcg", description="SuperTux PCG level generator",
                                 formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    ap.add_argument("--difficulty", type=float, default=None,
                    help="0.0-1.0; omit to make an easy, a medium and a hard level")
    ap.add_argument("--length", type=int, default=d.length, help="length in tiles (80-1000)")
    ap.add_argument("--theme", default=d.theme, choices=["auto", *THEMES])
    ap.add_argument("--time-of-day", default=d.time_of_day, choices=TIMES_OF_DAY)
    ap.add_argument("--enemies", type=float, default=d.enemies, help="enemy multiplier 0-3")
    ap.add_argument("--gaps", type=float, default=d.gaps, help="pits/hazards multiplier 0-3")
    ap.add_argument("--verticality", type=float, default=d.verticality, help="hills multiplier 0-3")
    ap.add_argument("--coins", type=float, default=d.coins, help="coin multiplier 0-3")
    ap.add_argument("--powerups", type=int, default=None, help="power-up blocks (default auto)")
    ap.add_argument("--checkpoints", type=int, default=None, help="checkpoints (default auto)")
    ap.add_argument("--decoration", type=float, default=d.decoration, help="scenery multiplier 0-3")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--no-preview", action="store_true", help="skip the preview image")
    ap.add_argument("--play", action="store_true", help="open SuperTux afterwards")
    return ap.parse_args(argv)


def params_from(args, difficulty, seed):
    return LevelParams(difficulty=difficulty, length=args.length, theme=args.theme,
                       time_of_day=args.time_of_day, enemies=args.enemies, gaps=args.gaps,
                       verticality=args.verticality, coins=args.coins, powerups=args.powerups,
                       checkpoints=args.checkpoints, decoration=args.decoration, seed=seed)


def main(argv=None):
    args = parse_args(argv)
    seed = args.seed if args.seed is not None else random.randrange(100000)
    difficulties = [args.difficulty] if args.difficulty is not None else DEFAULT_SET
    try:
        for difficulty in difficulties:
            pipeline.generate(params_from(args, difficulty, seed), preview=not args.no_preview)
        print(f"\nIn the game: {MENU_PATH}")
        if args.play:
            game.launch()
    except (game.GameNotFound, pipeline.InvalidLevel) as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
