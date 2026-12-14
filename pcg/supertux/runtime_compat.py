"""Small compatibility normalizations for the bundled SuperTux data set."""
import re

from pcg.settings import GAME_DATA


def normalize(text):
    """Replace generated references unavailable in this repo's game data."""
    replacements = {
        "/images/decal/snow/igloo_bg.png": "/images/decal/snow/exitbg.png",
        "/images/decal/snow/igloo_fg.png": "/images/decal/snow/exitfg.png",
        "/images/decal/forest/rock_house_bg.png": "/images/decal/snow/exitbg.png",
        "/images/decal/forest/rock_house_fg.png": "/images/decal/snow/exitfg.png",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)

    def music_fallback(match):
        path = match.group(1)
        if (GAME_DATA / path.lstrip("/")).is_file():
            return match.group(0)
        return '"/music/antarctic/salcon.music"'

    text = re.sub(r'"(/music/[^\"]+\.music)"', music_fallback, text)
    return text
