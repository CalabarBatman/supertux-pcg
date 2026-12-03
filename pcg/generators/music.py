"""
Music for the level pipeline: picks an official track by theme and intensity.

(Magdala's own music generator is pcg/music_gen.py; this package doesn't modify it.)

    generate_music(theme, intensity, seed) -> model.Music

"""
import random

from pcg.model import Music

TRACKS = {
    "snow": {
        "calm":     ["antarctic/chipdisko", "antarctic/midday", "antarctic/midday_alt",
                     "antarctic/arctic_breeze"],
        "moderate": ["antarctic/sunset", "antarctic/late_sunset", "antarctic/salcon",
                     "antarctic/glacier"],
        "intense":  ["antarctic/night", "antarctic/voc-night", "antarctic/voc-dark",
                     "antarctic/snowfort"],
    },
    "forest": {
        "calm":     ["forest/forest", "forest/forest_midday", "forest/shallow-green",
                     "forest/call_of_the_winding_path"],
        "moderate": ["forest/forest2", "forest/forest3", "forest/forest-sprint",
                     "forest/bright_thunders"],
        "intense":  ["forest/march_of_the_malevolent", "forest/wisphunt",
                     "forest/ghostforest", "castle/darkforestkeep"],
    },
    "cave": {
        "calm":     ["antarctic/cave", "antarctic/jewels"],
        "moderate": ["antarctic/cavetheme", "antarctic/crystalmine_main", "antarctic/arctic_cave"],
        "intense":  ["antarctic/cavetheme_alt", "misc/bonuscave", "castle/icecastle"],
    },
}
CALM_BELOW, MODERATE_BELOW = 0.34, 0.67


def tier_for(intensity):
    return "calm" if intensity < CALM_BELOW else "moderate" if intensity < MODERATE_BELOW else "intense"


def track_path(name):
    return f"/music/{name}.music"


def generate_music(theme_name, intensity, seed=None) -> Music:
    rng = random.Random(seed)
    tier = tier_for(intensity)
    return Music(track=track_path(rng.choice(TRACKS[theme_name][tier])),
                 tier=tier, intensity=intensity)
