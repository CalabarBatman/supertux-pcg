"""
Shared test helpers.

Run all tests from the repo folder:   python -m pytest pcg/tests
Tests marked needs_game are skipped if game/ hasn't been set up.
"""
import pytest

from pcg.settings import GAME_DATA

needs_game = pytest.mark.skipif(not GAME_DATA.exists(), reason="game/ not set up (run setup_game.bat)")
