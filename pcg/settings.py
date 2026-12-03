"""
Paths and fixed constants. Everything is located relative to this file, so the
code works no matter which folder it is started from.

    supertux/                  REPO_ROOT
    ├── game/                  GAME_DIR   copy of SuperTux (setup_game.bat)
    │   ├── bin/supertux2.exe  GAME_EXE
    │   ├── data/              GAME_DATA  official images, music, levels
    │   └── user/              USER_DIR   portable-mode saves and config
    │       ├── levels/pcg/    LEVELSET_DIR  generated levels (in-game menu)
    │       └── pcg_reports/   REPORT_DIR    preview + metrics per level
    └── pcg/                   PCG_DIR    this package
"""
from pathlib import Path

PCG_DIR = Path(__file__).resolve().parent
REPO_ROOT = PCG_DIR.parent

GAME_DIR = REPO_ROOT / "game"
GAME_DATA = GAME_DIR / "data"
GAME_EXE = GAME_DIR / "bin" / "supertux2.exe"
USER_DIR = GAME_DIR / "user"
LEVELSET_DIR = USER_DIR / "levels" / "pcg"
REPORT_DIR = USER_DIR / "pcg_reports"
GAME_LOG = USER_DIR / "supertux_log.txt"

STYLE_DB = PCG_DIR / "style" / "style_db.json"

LEVELSET_TITLE = "PCG Generated Levels"
MENU_PATH = f"Start Game > Contrib Levels > User Contrib Levels > {LEVELSET_TITLE}"

TILE_SIZE = 32          # pixels per tile, fixed by the engine
