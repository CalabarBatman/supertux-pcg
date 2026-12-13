"""Generate music for SuperTux using a genetic algorithm and musical rules.

Build 24-bar songs with melody, bass, chords, drums, and pauses, then
export initial and evolved songs as WAV files with settings and timing data.
Calm and intense versions share the same melody; switching between them
during gameplay is not implemented here.

Requires Python 3.9 or later and no third-party packages.
Sound and output folders are created beside this script.
"""


import argparse
import copy
import json
import math
from pathlib import Path
import random
import struct
import wave

SAMPLE_RATE = 22050
ROOT_FREQUENCY = 440
SCRIPT_FOLDER = Path(__file__).resolve().parent
SOUND_FOLDER = SCRIPT_FOLDER / "sounds"
OUTPUT_FOLDER = SCRIPT_FOLDER / "generated_music"
POPULATION_SIZE = 36
GENERATIONS = 40
ELITE_COUNT = 4

KEY_OFFSETS = {
    "C": 0, "C#": 1, "DB": 1, "D": 2, "D#": 3, "EB": 3,
    "E": 4, "F": 5, "F#": 6, "GB": 6, "G": 7, "G#": 8,
    "AB": 8, "A": 9, "A#": 10, "BB": 10, "B": 11,
}
SCALE_INTERVALS = {
    "major": [0, 2, 4, 5, 7, 9, 11],
    "minor": [0, 2, 3, 5, 7, 8, 10],
}
SOUND_DEFINITIONS = {
    "melody": {
        "soft_flute": [(1, 1.0), (2, 0.12), (3, 0.04)],
        "rounded_tone": [(1, 1.0), (3, 0.11), (5, 0.04)],
        "disco_keys": [(1, 1.0), (2, 0.35), (3, 0.15), (4, 0.06)],
    },
    "pads": {
        "warm_pad": [(1, 1.0), (2, 0.25), (3, 0.10)],
        "airy_pad": [(1, 1.0), (2, 0.08), (4, 0.14)],
        "warm_saw": [
            (harmonic, (-1) ** (harmonic + 1)
             * math.exp(-0.22 * (harmonic - 1)) / harmonic)
            for harmonic in range(1, 17)
        ],
        "disco_strings": [
            (1, 1.0), (2, 0.35), (3, 0.20), (4, 0.12), (5, 0.06)
        ],
    },
    "chimes": {
        "soft_bell": [(1, 1.0), (3, 0.25), (6, 0.08)],
        "bright_chime": [(1, 1.0), (2, 0.30), (5, 0.20), (8, 0.08)],
    },
    "bass": {
        "round_bass": [(1, 1.0), (2, 0.22), (3, 0.06)],
        "disco_bass": [
            (1, 1.0), (2, 0.45), (3, 0.22), (4, 0.10), (5, 0.04)
        ],
    },
}
SONG_STRUCTURE = [
    {"name": "intro", "bars": 4, "intensity": 0.20},
    {"name": "verse", "bars": 8, "intensity": 0.40},
    {"name": "pre_chorus", "bars": 4, "intensity": 0.65},
    {"name": "chorus", "bars": 8, "intensity": 0.85},
]


BASS_PATTERNS = {
    "long_roots": [(0, 7), (8, 7)],
    "quarter_pulse": [(step, 3) for step in range(0, 16, 4)],
    "eighth_pulse": [(step, 2) for step in range(0, 16, 2)],
    "eighth_offbeats": [(step, 2) for step in range(2, 16, 4)],
    "sixteenth_drive": [(step, 1) for step in range(16)],
    "sixteenth_gaps": [(step, 1) for step in (0, 1, 3, 6, 8, 9, 11, 14)],
    "eighth_sixteenth_combo": [(0, 2), (2, 1), (3, 1), (6, 2),
                                 (8, 2), (10, 1), (11, 1), (14, 2)],
    "long_short_combo": [(0, 5), (6, 1), (7, 1), (8, 4), (13, 1), (14, 2)],
    "disco_octaves": [(step, 2) for step in (0, 2, 6, 8, 10, 14)],
    "syncopated_fifths": [(0, 3), (6, 2), (9, 2), (14, 2)],
    "ending_run": [(0, 4), (6, 2), (8, 4), (12, 1), (13, 1), (14, 1), (15, 1)],
    "half_time": [(0, 6), (10, 5)],
}




SOUND_DEFINITIONS["melody"]["soft_square_lead"] = [
    (h, math.exp(-0.18 * (h - 1)) / h) for h in range(1, 16, 2)
]
SOUND_DEFINITIONS["melody"]["pulse_pluck"] = [
    (h, math.sin(math.pi * h * 0.3) * math.exp(-0.16 * h) / h)
    for h in range(1, 16)
]
SOUND_DEFINITIONS["bass"]["sub_808"] = [(1, 1.0), (2, 0.13), (3, 0.035)]
SOUND_DEFINITIONS["chorus"] = {
    "crystal_arpeggio": [(1, 1.0), (2, 0.12), (4, 0.18)],
    "sparkle_pluck": [(1, 1.0), (3, 0.30), (5, 0.12)],
    "octave_square": [(1, 1.0), (3, 0.16), (5, 0.05)],
}


CHORD_PATTERNS = {
    "sustain": [(0, 16, -1)],
    "half_chords": [(0, 7, -1), (8, 7, -1)],
    "quarter_stabs": [(step, 1, -1) for step in (0, 4, 8, 12)],
    "offbeat_stabs": [(step, 1, -1) for step in (2, 6, 10, 14)],
    "eighth_stabs": [(step, 1, -1) for step in range(0, 16, 2)],
    "syncopated_stabs": [(0, 2, -1), (6, 1, -1), (9, 1, -1), (14, 1, -1)],
    "sixteenth_burst": [(0, 1, -1), (1, 1, -1), (6, 2, -1),
                         (8, 1, -1), (9, 1, -1), (14, 2, -1)],
    "long_then_stabs": [(0, 6, -1), (8, 1, -1), (10, 1, -1), (14, 1, -1)],
    "stab_answer": [(0, 1, -1), (3, 1, -1), (8, 1, -1), (11, 1, -1)],
    "broken_chord": [(0, 3, 0), (4, 3, 1), (8, 3, 2), (12, 3, 1)],
    "rising_arpeggio": [(0, 2, 0), (2, 2, 1), (4, 2, 2), (6, 2, 1),
                         (8, 2, 0), (10, 2, 1), (12, 2, 2), (14, 2, 1)],
    "seventh_arpeggio": [(0, 2, 0), (2, 2, 1), (4, 2, 2), (6, 2, 3),
                          (8, 2, 2), (10, 2, 1), (12, 2, 3), (14, 2, 2)],
}
EFFECT_PRESETS = {
    "dry": {"delay": 0.0, "space": 0.0},
    "soft_space": {"delay": 0.07, "space": 0.06},
    "sparkle_echo": {"delay": 0.14, "space": 0.08},
}


SOUND_DEFINITIONS["intense_leads"] = {
    "bright_saw": [(h, (-1) ** (h + 1) * math.exp(-0.13 * h) / h) for h in range(1, 11)],
    "wide_saw": [(h, (-1) ** (h + 1) * math.exp(-0.18 * h) / h) for h in range(1, 10)],
    "pulse_saw": [(h, math.sin(math.pi * h * 0.35) * math.exp(-0.12 * h) / h) for h in range(1, 11)],
}
SOUND_DEFINITIONS["brass"] = {
    "synth_brass": [(1, 1), (2, 0.55), (3, 0.30), (4, 0.16), (5, 0.08)],
    "muted_brass": [(1, 1), (2, 0.30), (3, 0.18), (4, 0.06)],
    "bright_brass": [(1, 1), (2, 0.65), (3, 0.40), (4, 0.22), (5, 0.12), (6, 0.06)],
}

def write_wav(path, samples):
    frames = bytearray()
    for sample in samples:
        value = round(max(-1.0, min(1.0, sample)) * 32767)
        frames.extend(struct.pack("<h", value))
    with wave.open(str(path), "wb") as audio:
        audio.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        audio.writeframes(frames)


def load_sound(path):
    with wave.open(str(path), "rb") as audio:
        if (audio.getnchannels() != 1 or audio.getsampwidth() != 2
                or audio.getframerate() != SAMPLE_RATE
                or audio.getcomptype() != "NONE"):
            raise ValueError(
                f"{path.name} must be mono, 16-bit PCM at {SAMPLE_RATE} Hz."
            )
        data = audio.readframes(audio.getnframes())
    if not data:
        raise ValueError(f"{path.name} contains no audio.")
    values = struct.unpack(f"<{len(data) // 2}h", data)
    return [value / 32768 for value in values]


def create_sound_bank():
    for category, definitions in SOUND_DEFINITIONS.items():
        folder = SOUND_FOLDER / category
        folder.mkdir(parents=True, exist_ok=True)
        for name, harmonics in definitions.items():
            path = folder / f"{name}.wav"
            if path.exists():
                continue
            amplitude_total = sum(abs(amplitude) for _, amplitude in harmonics)
            samples = []
            for i in range(SAMPLE_RATE):
                time = i / SAMPLE_RATE
                value = sum(
                    amplitude * math.sin(
                        2 * math.pi * ROOT_FREQUENCY * multiplier * time
                    )
                    for multiplier, amplitude in harmonics
                )
                samples.append(0.8 * value / amplitude_total)
            write_wav(path, samples)
    create_percussion_bank()
    create_intensity_assets()


def create_percussion_bank():
    folder = SOUND_FOLDER / "percussion"
    folder.mkdir(parents=True, exist_ok=True)
    definitions = [
        ("soft_kick", 0.3), ("light_shaker", 0.08),
        ("soft_rim", 0.12), ("closed_hat", 0.07),
    ]
    for name, duration in definitions:
        path = folder / f"{name}.wav"
        if path.exists():
            continue
        rng = random.Random(123)
        samples = []
        previous_noise = 0.0
        for i in range(round(duration * SAMPLE_RATE)):
            time = i / SAMPLE_RATE
            remaining = duration - time
            if name == "soft_kick":
                phase = 2 * math.pi * (
                    55 * time + 65 * 0.025 * (1 - math.exp(-time / 0.025))
                )
                tone = math.sin(phase)
                envelope = math.exp(-18 * time)
            elif name in ("light_shaker", "closed_hat"):
                noise = rng.uniform(-1, 1)
                tone = (noise - previous_noise) * 0.5
                previous_noise = noise
                decay = 65 if name == "light_shaker" else 95
                envelope = math.exp(-decay * time)
            else:
                tone = (math.sin(2 * math.pi * 460 * time)
                        + 0.35 * math.sin(2 * math.pi * 1250 * time)) / 1.35
                envelope = math.exp(-55 * time)
            edge = max(0, min(1, time / 0.002, remaining / 0.01))
            samples.append(0.8 * tone * envelope * edge)
        write_wav(path, samples)


def read_integer(prompt, default, minimum=None, maximum=None):
    while True:
        try:
            value = int(input(prompt).strip() or str(default))
            if minimum is not None and value < minimum:
                print(f"Enter a value of at least {minimum}.")
                continue
            if maximum is not None and value > maximum:
                print(f"Enter a value no higher than {maximum}.")
                continue
            return value
        except ValueError:
            print("Please enter a whole number.")


def read_settings():
    while True:
        key = input("Key, such as C, F# or Bb [C]: ").strip()
        key = key.replace("♯", "#").replace("♭", "b").upper() or "C"
        if key in KEY_OFFSETS:
            break
        print("Please enter a key such as C, F#, or Bb.")
    mode = read_choice("Scale", ["major", "minor"], "major")
    song_style = read_choice("Song style", ["mellow", "upbeat"], "mellow")
    bpm = read_integer("Tempo in BPM [120]: ", 120, 40, 240)
    seed = read_integer("Seed [42]: ", 42)
    effects = read_choice("Effects", list(EFFECT_PRESETS), "soft_space")
    return key, mode, bpm, seed, song_style, effects



def choose_sound(category):
    files = sorted((SOUND_FOLDER / category).glob("*.wav"))
    print(f"\nChoose a sound for {category}:")
    for number, path in enumerate(files, start=1):
        print(f"{number}. {path.stem.replace('_', ' ')}")
    choice = read_integer("Selection [1]: ", 1, 1, len(files))
    selected = files[choice - 1]
    return load_sound(selected), selected.stem



def build_scale(key, mode):
    key = key.strip().replace("♯", "#").replace("♭", "b").upper()
    root = 60 + KEY_OFFSETS[key]
    return [root + interval for interval in SCALE_INTERVALS[mode]]


def build_chords(scale):

    lower_scale = [pitch - 12 for pitch in scale]
    chords = []
    for degree in range(7):
        chord = []
        for step in (0, 2, 4, 6):
            index = degree + step
            chord.append(lower_scale[index % 7] + 12 * (index // 7))
        chords.append(chord)
    return chords



def choose_progressions(rng, mode):
    if mode == "major":
        verse_options = [[0, 5, 3, 4], [0, 3, 1, 4]]
        chorus_options = [[0, 4, 5, 3], [0, 3, 5, 4]]
    else:
        verse_options = [[0, 5, 2, 6], [0, 3, 5, 6]]
        chorus_options = [[0, 6, 5, 6], [0, 2, 5, 6]]
    verse = list(rng.choice(verse_options))
    return {
        "intro": verse,
        "verse": verse,
        "pre_chorus": [3, 3, 4, 4],
        "chorus": list(rng.choice(chorus_options)),
    }


def make_bar_plan(progressions):
    plan = []
    for section in SONG_STRUCTURE:
        name = section["name"]
        progression = progressions[name]
        for local_bar in range(section["bars"]):
            progress = local_bar / max(1, section["bars"] - 1)
            intensity = section["intensity"]
            if name == "verse":
                intensity += 0.12 * progress
            elif name == "pre_chorus":
                intensity += 0.15 * progress
            plan.append({
                "section": name, "local_bar": local_bar,
                "section_bars": section["bars"],
                "degree": progression[local_bar % len(progression)],
                "intensity": intensity,
            })
    return plan


def allowed_bass_patterns(section, song_style):
    if section == "intro":
        return ["long_roots", "half_time"]
    sparse = ["long_roots", "quarter_pulse", "eighth_offbeats", "half_time"]
    medium = ["eighth_pulse", "disco_octaves", "syncopated_fifths",
              "long_short_combo", "eighth_sixteenth_combo"]
    dense = ["sixteenth_drive", "sixteenth_gaps", "ending_run"]
    if section == "verse":
        return sparse + medium if song_style == "upbeat" else sparse + medium[2:]
    if song_style == "mellow":
        return sparse + medium + ["sixteenth_gaps", "ending_run"]
    return medium + dense



def melody_target(info):
    return 0.20 + 0.40 * info["intensity"]


def drum_target(info):
    return 1 + 11 * info["intensity"]


def pitch_choices(scale, chord, step):
    if step in (0, 8):
        return [pitch + 12 for pitch in chord]
    return scale + [scale[0] + 12]


def create_melody(rng, scale, chord, info):
    melody = []
    step = 0
    previous_pitch = scale[0]
    while step < 16:
        duration = rng.choice([2, 2, 4, 4, 8])
        boundary = 8 if step < 8 else 16
        duration = min(duration, boundary - step)
        if rng.random() < melody_target(info):
            choices = pitch_choices(scale, chord, step)
            nearby = [pitch for pitch in choices if abs(pitch - previous_pitch) <= 5]
            pitch = rng.choice(nearby if nearby else choices)
            melody.append((step, pitch, duration))
            previous_pitch = pitch
        step += duration
    if not melody:
        melody.append((0, chord[0] + 12, 4))
    return melody


def drum_anchors(section, pattern="straight"):
    template = DRUM_GROOVES[pattern]
    if section == "intro":

        return {"kick": set(sorted(template["kick"])[:1]), "rim": set(), "hat": set()}
    return {"kick": set(template["anchors"]),
            "rim": set(template["rim"]), "hat": set()}



def drum_positions(info, instrument):
    if info["section"] == "intro":
        return list(range(0, 16, 2))
    if instrument == "hat" and info["section"] == "verse":
        return list(range(0, 16, 2))
    return list(range(16))



def create_drums(rng, info, pattern="straight"):
    template = DRUM_GROOVES[pattern]
    drums = drum_anchors(info["section"], pattern)
    for instrument in drums:
        permitted = set(drum_positions(info, instrument))
        for step in sorted(template[instrument]):
            if step in permitted:
                drums[instrument].add(step)
    if info["section"] == "intro":
        drums["rim"].clear()
        drums["hat"] = set(sorted(drums["hat"])[:2])
    return drums



def create_candidate(rng, scale, chords, plan, song_style):
    ensure_melody_plan(rng, plan)
    families = sorted({info["melody_family"] for info in plan})
    motifs = {family: create_phrase_motif(rng, plan[0]["signature"], family)
              for family in families}
    bars = []
    for info in plan:
        pattern = rng.choice(allowed_chord_patterns(info))
        voicing = rng.choice(["triad", "fifth", "seventh"])
        if pattern == "seventh_arpeggio":
            voicing = "seventh"
        chord = voiced_chord(chords[info["degree"]], voicing)
        template = motifs[info["melody_family"]][info["phrase_position"]]
        melody = realise_phrase_bar(template, scale, chord, info)
        bass_pattern = rng.choice(allowed_bass_patterns(info["section"], song_style))
        drum_pattern = rng.choice(allowed_drum_patterns(info))
        bars.append({
            "melody": melody, "melody_template": copy.deepcopy(template),
            "melody_family": info["melody_family"],
            "phrase_position": info["phrase_position"],
            "pause": choose_pause(rng, info), "drum_pattern": drum_pattern,
            "bass": create_bass(rng, scale, chord, bass_pattern),
            "bass_pattern": bass_pattern, "drums": create_drums(rng, info, drum_pattern),
            "chord_pattern": pattern, "voicing": voicing,
        })
    coordinate_arrangement(bars, plan)
    return bars





def closeness(actual, target, tolerance):
    return max(0.0, 1.0 - abs(actual - target) / tolerance)




def select_parent(rng, ranked):
    tournament = rng.sample(ranked, 3)
    return max(tournament, key=lambda entry: entry[0])[1]


def crossover(rng, parent_a, parent_b):

    child = []
    starts = [index for index, bar in enumerate(parent_a) if bar["phrase_position"] == 0]
    boundaries = starts + [len(parent_a)]
    for start, end in zip(boundaries, boundaries[1:]):
        source = parent_a if rng.random() < 0.5 else parent_b
        child.extend(copy.deepcopy(source[start:end]))
    return child



def mutate(rng, candidate, scale, chords, plan, song_style):
    for bar in candidate:
        restore_sources(bar)
    if rng.random() < 0.65:
        mutate_phrase(rng, candidate, plan)
    for bar, info in zip(candidate, plan):
        if rng.random() < 0.30:
            bar["pause"] = choose_pause(rng, info)
        if rng.random() < 0.20:
            bar["chord_pattern"] = rng.choice(allowed_chord_patterns(info))
        if rng.random() < 0.15:
            bar["voicing"] = rng.choice(["triad", "fifth", "seventh"])
        if bar["chord_pattern"] == "seventh_arpeggio":
            bar["voicing"] = "seventh"
        chord = voiced_chord(chords[info["degree"]], bar["voicing"])
        bar["melody"] = realise_phrase_bar(bar["melody_template"], scale, chord, info)

        if rng.random() < 0.50:
            mutate_bass(rng, bar, scale, chord, info, song_style)
        if rng.random() < 0.15:
            bar["drum_pattern"] = rng.choice(allowed_drum_patterns(info))
            bar["drums"] = create_drums(rng, info, bar["drum_pattern"])
        if rng.random() < 0.40:
            instrument = rng.choice(["kick", "rim", "hat"])
            step = rng.choice(drum_positions(info, instrument))
            if step not in drum_anchors(info["section"], bar["drum_pattern"])[instrument]:
                hits = bar["drums"][instrument]
                if step in hits:
                    hits.remove(step)
                else:
                    hits.add(step)

        for role in ("melody", "bass"):
            fixed = []
            for step, pitch, duration in bar[role]:
                if step in (0, 8):
                    choices = pitch_choices(scale, chord, step) if role == "melody" else bass_pitch_choices(scale, chord, step)
                    pitch = min(choices, key=lambda p: abs(p - pitch))
                fixed.append((step, pitch, duration))
            bar[role] = fixed



    coordinate_arrangement(candidate, plan)


def evolve_music(rng, scale, chords, plan, song_style,
                 population_size=POPULATION_SIZE, generations=GENERATIONS):
    population = [create_candidate(rng, scale, chords, plan, song_style)
                  for _ in range(population_size)]
    initial_best = None
    for generation in range(generations + 1):
        ranked = [(evaluate(candidate, chords, plan)[0], candidate)
                  for candidate in population]
        ranked.sort(key=lambda entry: entry[0], reverse=True)
        if generation == 0:
            initial_best = copy.deepcopy(ranked[0][1])
        if generation % 10 == 0 or generation == generations:
            average = sum(score for score, _ in ranked) / len(ranked)
            print(f"Generation {generation:02d}: best={ranked[0][0]:.3f}, average={average:.3f}")
        if generation == generations:
            return initial_best, ranked[0][1]
        next_population = [copy.deepcopy(candidate)
                           for _, candidate in ranked[:ELITE_COUNT]]
        while len(next_population) < population_size:
            child = crossover(rng, select_parent(rng, ranked), select_parent(rng, ranked))
            mutate(rng, child, scale, chords, plan, song_style)
            next_population.append(child)
        population = next_population


def add_instrument(mix, sound, pitch, start, duration, volume, instrument):
    frequency = 440 * 2 ** ((pitch - 69) / 12)
    rate = frequency / ROOT_FREQUENCY
    start_sample = round(start * SAMPLE_RATE)
    count = round(duration * SAMPLE_RATE)
    for i in range(count):
        destination = start_sample + i
        if destination >= len(mix):
            break
        time = i / SAMPLE_RATE
        remaining = (count - 1 - i) / SAMPLE_RATE
        if instrument == "bass808":

            cycles = frequency * (time + 0.12 * 0.018 * (1 - math.exp(-time / 0.018)))
            source = (cycles * SAMPLE_RATE / ROOT_FREQUENCY) % len(sound)
            left = int(source)
            fraction = source - left
            tone = sound[left] * (1 - fraction) + sound[(left + 1) % len(sound)] * fraction
            tone = math.tanh(1.4 * tone) / math.tanh(1.6)
            envelope = max(0, min(1, time / 0.006, remaining / 0.09))
            envelope *= math.exp(-1.6 * time)
        else:
            source = (i * rate) % len(sound)
            left = int(source)
            fraction = source - left
            tone = sound[left] * (1 - fraction) + sound[(left + 1) % len(sound)] * fraction
            if instrument == "intense_lead":
                alternate = (i * rate * 1.0025) % len(sound)
                aleft = int(alternate)
                blend = alternate - aleft
                other = sound[aleft] * (1 - blend) + sound[(aleft + 1) % len(sound)] * blend
                tone = 0.82 * tone + 0.18 * other
                envelope = max(0, min(1, time / 0.012, remaining / 0.06))
            elif instrument == "brass":
                envelope = max(0, min(1, time / 0.02, remaining / 0.06))
                envelope *= 0.45 + 0.55 * math.exp(-7 * time)
            elif instrument == "pad":
                envelope = max(0, min(1, time / 0.3, remaining / 0.4))
            elif instrument == "chime":
                envelope = max(0, min(1, time / 0.005, remaining / 0.05))
                envelope *= math.exp(-3 * time)
            elif instrument in ("stab", "chorus"):
                envelope = max(0, min(1, time / 0.006, remaining / 0.04))
                envelope *= math.exp(-5 * time)
            elif instrument == "bass":
                envelope = max(0, min(1, time / 0.008, remaining / 0.06))
                envelope *= 0.35 + 0.65 * math.exp(-8 * time)
            else:
                envelope = max(0, min(1, time / 0.015, remaining / 0.08))
        mix[destination] += volume * envelope * tone



def add_percussion(mix, sound, start, volume):
    start_sample = round(start * SAMPLE_RATE)
    for i, sample in enumerate(sound):
        destination = start_sample + i
        if destination >= len(mix):
            break
        mix[destination] += sample * volume


def render_candidate(candidate, chords, plan, bpm, sounds, output,
                     effects="soft_space", signature=None, energy="calm"):
    candidate, plan = prepare_energy_arrangement(candidate, plan, energy)
    if energy == "intense":
        sounds = intensity_sounds(sounds)
    seconds_per_step = 60 / bpm / 4
    song_seconds = len(plan) * 16 * seconds_per_step
    count = round((song_seconds + 2.0) * SAMPLE_RATE)
    music = [0.0] * count
    rhythm = [0.0] * count
    for index, (bar, info) in enumerate(zip(candidate, plan)):
        start_step = index * 16
        start = start_step * seconds_per_step
        intensity = info["intensity"]
        chord = voiced_chord(chords[info["degree"]], bar["voicing"])
        pattern_name = bar["chord_pattern"]
        for step, duration, note_index in bar["chord_events"]:
            pitches = chord if note_index == -1 else [chord[note_index % len(chord)] + 12]
            if energy == "intense":
                held = [pitch for start,pitch,length in bar["melody"]
                        if start < step+duration and start+length > step]
                safe = [pitch for pitch in pitches
                        if all(abs(pitch-lead) % 12 not in (1,11) for lead in held)]
                if safe:
                    pitches = safe
            role = "pad" if pattern_name == "sustain" else "stab"
            release = 0.35 if role == "pad" else 0.0
            for pitch in pitches:
                add_instrument(music, sounds["pad"], pitch,
                               (start_step + step) * seconds_per_step,
                               min(duration * seconds_per_step + release, (next_rest_boundary(bar, step) - step) * seconds_per_step),
                               (0.055 + 0.02 * intensity) * math.sqrt(3 / len(pitches)), role)
        for step, pitch, duration in bar["melody"]:
            add_instrument(music, sounds["melody"], pitch,
                           (start_step + step) * seconds_per_step,
                           duration * seconds_per_step,
                           0.12 + 0.14 * intensity, "intense_lead" if energy == "intense" else "melody")
        if info["section"] != "intro":
            bass_role = "bass808" if sounds["bass_name"] == "sub_808" else "bass"
            for step, pitch, duration in bar["bass"]:
                add_instrument(rhythm, sounds["bass"], pitch,
                               (start_step + step) * seconds_per_step,
                               duration * seconds_per_step,
                               (0.18 + 0.10 * intensity) if energy == "intense" else (0.14 + 0.08 * intensity), bass_role)
        drum_sounds = {
            "kick": sounds["kick"], "rim": sounds["rim"],
            "hat": sounds["hat"] if info["section"] in ("pre_chorus", "chorus")
            else sounds["shaker"],
        }
        volumes = {"kick": 0.07 + 0.08 * intensity,
                   "rim": 0.025 + 0.04 * intensity,
                   "hat": 0.015 + 0.025 * intensity}
        if energy == "intense":
            volumes = {"kick": 0.23, "rim": 0.13, "hat": 0.040}
        for instrument, hits in bar["drums"].items():
            for step in sorted(hits):
                accent = 1.0 if step % 4 == 0 else 0.65
                add_percussion(rhythm, drum_sounds[instrument],
                               (start_step + step) * seconds_per_step,
                               volumes[instrument] * accent)
        if energy == "intense":
            render_intense_accents(music, rhythm, bar, info, sounds,
                                   start, seconds_per_step, chord)
        if bar["allow_chime"]:
            add_instrument(music, sounds["chime"], chord[0] + 24,
                           start + 4 * seconds_per_step, min(1.0, (bar["active_until"] - 4) * seconds_per_step), 0.035, "chime")

        for step, duration, note_index in bar["chorus_events"]:
            add_instrument(music, sounds["chorus"], chord[note_index % len(chord)] + 12,
                           (start_step + step) * seconds_per_step,
                           duration * seconds_per_step, 0.025, "chorus")
        if info["local_bar"] == info["section_bars"] - 1 and info["section"] == "pre_chorus":
            add_riser(music, start + 8 * seconds_per_step, max(0, bar["active_until"] - 8) * seconds_per_step)
        if info["section"] == "chorus" and info["local_bar"] == 0:
            add_impact(rhythm, start)
    processed = apply_effects(music, bpm, effects, signature)


    mix = [musical + beat for musical, beat in zip(processed, rhythm)]

    fade_length = min(round(0.25 * SAMPLE_RATE), len(mix))
    for i in range(fade_length):
        mix[len(mix) - fade_length + i] *= 1 - i / max(1, fade_length - 1)
    peak = max(abs(sample) for sample in mix)
    gain = 0.9 / max(0.9, peak)
    write_wav(output, (sample * gain for sample in mix))





ARRANGEMENT_WEIGHTS = {
    "harmony_match": 1.3, "bass_harmony": 1.1,
    "melodic_movement": 1.0, "bass_movement": 0.7,
    "melody_bass_fit": 1.4, "rhythm_match": 1.5,
    "section_intensity": 1.4, "chord_rhythm": 1.0,
    "chord_motion": 0.5, "motif_connection": 0.8,
    "signature_connection": 1.2, "variety": 0.7,
}


def voiced_chord(seventh, voicing):
    if voicing == "fifth":
        return [seventh[0], seventh[2]]
    if voicing == "triad":
        return seventh[:3]

    return [seventh[0], seventh[2], seventh[1] + 12, seventh[3] + 12]



def bass_pitch_choices(scale, chord, step):
    low = scale[0] - 24
    high = low + 19
    pitch_classes = {p % 12 for p in chord} if step % 4 == 0 else {p % 12 for p in scale}
    return [pitch for pitch in range(low, high + 1) if pitch % 12 in pitch_classes]


def create_bass(rng, scale, chord, pattern):
    events = []
    previous = chord[0] - 12
    chord_classes = {p % 12 for p in chord}
    for index, (step, duration) in enumerate(BASS_PATTERNS[pattern]):
        choices = bass_pitch_choices(scale, chord, step)
        if step == 0:
            pitch = chord[0] - 12
        elif pattern == "disco_octaves":
            pitch = chord[0] - 12 + (12 if index % 2 else 0)
        else:
            nearby = [p for p in choices if abs(p - previous) <= 7]
            choices = nearby if nearby else choices
            chord_notes = [p for p in choices if p % 12 in chord_classes]
            pitch = rng.choice(choices + chord_notes * 2)
        events.append((step, pitch, duration))
        previous = pitch
    return events


def mutate_bass(rng, bar, scale, chord, info, song_style):
    operation = rng.choice(["pitch", "move", "split", "merge", "rest", "pattern"])
    events = bar["bass"]
    if not events:
        bar["bass"] = create_bass(rng, scale, chord, "long_roots")
        events = bar["bass"]
    index = rng.randrange(len(events))
    step, pitch, duration = events[index]
    if operation == "pattern":
        name = rng.choice(allowed_bass_patterns(info["section"], song_style))
        bar["bass"] = create_bass(rng, scale, chord, name)
        bar["bass_pattern"] = name
    elif operation == "pitch":
        choices = [p for p in bass_pitch_choices(scale, chord, step) if p != pitch]
        if choices:
            events[index] = (step, rng.choice(choices), duration)
    elif operation == "split" and duration >= 2:
        first_length = duration // 2
        next_step = step + first_length
        next_pitch = rng.choice(bass_pitch_choices(scale, chord, next_step))
        events[index:index + 1] = [(step, pitch, first_length),
                                   (next_step, next_pitch, duration - first_length)]
    elif operation == "merge" and index + 1 < len(events):
        next_step, next_pitch, next_duration = events[index + 1]
        events[index:index + 2] = [(step, pitch, next_step + next_duration - step)]
    elif operation == "rest" and len(events) > 1 and step != 0:
        del events[index]
    elif operation == "move":
        lower = events[index - 1][0] + events[index - 1][2] if index else 0
        upper = events[index + 1][0] if index + 1 < len(events) else 16
        moved = step + rng.choice([-1, 1])
        if lower <= moved and moved + duration <= upper:
            moved_pitch = min(bass_pitch_choices(scale, chord, moved), key=lambda p: abs(p - pitch))
            events[index] = (moved, moved_pitch, duration)


def sounding_grid(events):
    grid = [None] * 16
    for start, pitch, duration in events:
        for step in range(start, start + duration):
            grid[step] = pitch
    return grid


def movement_score(events, previous, small_step):
    pitches = [p for _, p, _ in events]
    if previous is not None:
        pitches.insert(0, previous)
    intervals = [abs(b - a) for a, b in zip(pitches, pitches[1:])]
    if not intervals:
        return 0.65
    total = 0.0
    for interval in intervals:
        if interval == 0:
            total += 0.7
        elif interval <= small_step:
            total += 1.0
        elif interval == 12:
            total += 0.8
        elif interval <= 9:
            total += 0.4
    return total / len(intervals)


def bass_note_target(info, melody):

    intensity = info["intensity"]
    target = 2 + 3 * intensity
    if info["song_style"] == "upbeat":
        target += 0.5
    target -= max(0, len(melody) - 3) * 0.8
    return max(1, min(5, target))


def read_choice(label, choices, default):
    while True:
        answer = input(f"{label} ({', '.join(choices)}) [{default}]: ")
        answer = answer.strip().lower() or default
        if answer in choices:
            return answer
        print("Choose one of:", ", ".join(choices))


def allowed_chord_patterns(info):
    if info["section"] == "intro":
        return ["sustain", "half_chords", "broken_chord"]
    stabs = ["quarter_stabs", "offbeat_stabs", "syncopated_stabs",
             "long_then_stabs", "stab_answer"]
    if info["section"] == "chorus":
        return stabs + ["eighth_stabs", "sixteenth_burst", "seventh_arpeggio"]
    if info["song_style"] == "mellow":
        return ["sustain", "half_chords", "broken_chord", "long_then_stabs", "stab_answer"]
    return stabs + ["broken_chord", "rising_arpeggio"]



def create_signature(rng):
    degrees = [rng.choice([0, 2, 4])]
    for _ in range(3):
        degrees.append(max(0, min(7, degrees[-1] + rng.choice([-2, -1, 1, 2]))))
    rhythm = rng.choice([
        [(0, 2), (4, 2), (6, 2), (10, 4)],
        [(0, 4), (6, 2), (8, 2), (12, 4)],
        [(2, 2), (4, 4), (10, 2), (12, 4)],
    ])
    return {"degrees": degrees, "rhythm": rhythm,
            "echo_beats": rng.choice([0.5, 0.75]),
            "echo_decay": rng.uniform(0.38, 0.52)}


def signature_melody(scale, chord, info):
    melody = []
    signature = info["signature"]
    for degree, (step, duration) in zip(signature["degrees"], signature["rhythm"]):
        target = scale[degree % 7] + 12 * (degree // 7)
        if step in (0, 8):
            target = min([p + 12 for p in chord], key=lambda pitch: abs(pitch - target))
        melody.append((step, target, duration))
    return melody


def evaluate_musical(candidate, chords, plan):
    scores = {name: 0.0 for name in ARRANGEMENT_WEIGHTS}
    signature_count = 0
    for index, (bar, info) in enumerate(zip(candidate, plan)):
        chord = voiced_chord(chords[info["degree"]], bar["voicing"])
        chord_classes = {p % 12 for p in chord}
        melody = bar["melody"]
        bass = bar["bass"] if info["section"] != "intro" else []

        for role, events in [("harmony_match", melody), ("bass_harmony", bass)]:
            if not events:
                scores[role] += 1.0
                continue
            weighted = [(duration * (2 if step in (0, 8) else 1), pitch)
                        for step, pitch, duration in events]
            scores[role] += sum(w for w, pitch in weighted if pitch % 12 in chord_classes) / sum(w for w, pitch in weighted)
        previous_melody = candidate[index - 1]["melody"][-1][1] if index else None
        previous_bass = None
        if index and plan[index - 1]["section"] != "intro":
            previous_bass = candidate[index - 1]["bass"][-1][1] if candidate[index - 1]["bass"] else None
        scores["melodic_movement"] += movement_score(melody, previous_melody, 5)
        scores["bass_movement"] += movement_score(bass, previous_bass, 7) if bass else 1.0

        mgrid = sounding_grid(melody)
        bgrid = sounding_grid(bass)
        consonance = []
        for step, (mpitch, bpitch) in enumerate(zip(mgrid, bgrid)):
            if mpitch is not None and bpitch is not None:
                interval = (mpitch - bpitch) % 12
                value = {0: 1.0, 3: 0.9, 4: 0.9, 5: 0.8, 7: 1.0,
                         8: 0.85, 9: 0.85, 2: 0.45, 10: 0.45}.get(interval, 0.15)
                consonance.extend([value] * (2 if step % 4 == 0 else 1))
        scores["melody_bass_fit"] += sum(consonance) / len(consonance) if consonance else 0.8
        hits = sum(len(x) for x in bar["drums"].values())
        melody_density = sum(d for _, _, d in melody) / 16
        intensity_scores = [closeness(melody_density, melody_target(info), 0.55),
                            closeness(hits, drum_target(info), 12)]
        if bass:
            intensity_scores.append(closeness(len(bass), bass_note_target(info, melody), 10))
        scores["section_intensity"] += sum(intensity_scores) / len(intensity_scores)
        kicks = bar["drums"]["kick"]
        bass_attacks = {step for step, _, _ in bass}
        melody_attacks = {step for step, _, _ in melody}
        if bass:
            kick_support = len(kicks & bass_attacks) / max(1, len(kicks))
            common = len(melody_attacks & bass_attacks) / max(1, len(melody_attacks))
            interlock = closeness(common, 0.45, 0.65)
            density_balance = closeness(len(bass), bass_note_target(info, melody), 10)
            scores["rhythm_match"] += 0.40 * kick_support + 0.30 * interlock + 0.30 * density_balance
        else:
            scores["rhythm_match"] += 0.8
        events = bar["chord_events"]
        chord_attacks = {step for step, _, _ in events}
        target = 3.5 if info["song_style"] == "upbeat" else 1.5
        if info["section"] == "intro":
            target = 1.0
        elif info["section"] == "chorus":
            target += 2.0
        collision = len(chord_attacks & melody_attacks) / max(1, len(chord_attacks))
        scores["chord_rhythm"] += (0.65 * closeness(len(events), target, 6)
                                   + 0.35 * closeness(collision, 0.4, 0.6))

        if index:
            prior = voiced_chord(chords[plan[index - 1]["degree"]], candidate[index - 1]["voicing"])
            distance = sum(min(abs(p - q) for q in prior) for p in chord) / len(chord)
            scores["chord_motion"] += max(0, 1 - distance / 12)
        else:
            scores["chord_motion"] += 1.0
        if index >= 2 and plan[index - 2]["section"] == info["section"]:
            current = {(step, duration) for step, pitch, duration in melody}
            earlier = {(step, duration) for step, pitch, duration in candidate[index - 2]["melody"]}
            similarity = len(current & earlier) / max(1, len(current | earlier))
            scores["motif_connection"] += closeness(similarity, 0.65, 0.65)
        else:
            scores["motif_connection"] += 0.6
        scores["variety"] += closeness(len({p for _, p, _ in melody}), min(4, len(melody)), 4)
        if info["signature_bar"]:
            expected = signature_melody(info["scale"], chord, info)
            actual = {step: (pitch, duration) for step, pitch, duration in melody}
            match = 0.0
            for step, pitch, duration in expected:
                if step in actual:
                    apitch, aduration = actual[step]
                    match += (0.5 * closeness(abs(apitch - pitch), 0, 7)
                              + 0.5 * closeness(aduration, duration, 4))
            scores["signature_connection"] += closeness(match / len(expected), 0.9, 0.9)
            signature_count += 1
    for name in scores:
        denominator = signature_count if name == "signature_connection" else len(candidate)
        scores[name] /= max(1, denominator)
    total = sum(scores[name] * w for name, w in ARRANGEMENT_WEIGHTS.items())
    return total / sum(ARRANGEMENT_WEIGHTS.values()), scores



def apply_effects(dry, bpm, preset, signature):
    settings = EFFECT_PRESETS[preset]
    if settings["delay"] == 0 and settings["space"] == 0:
        return dry
    wet = dry.copy()
    echo_beats = signature["echo_beats"] if signature else 0.75
    decay = signature["echo_decay"] if signature else 0.45
    for repeat in range(1, 4):
        delay = round(SAMPLE_RATE * 60 / bpm * echo_beats * repeat)
        gain = settings["delay"] * decay ** (repeat - 1)
        for i in range(delay, len(dry)):
            wet[i] += dry[i - delay] * gain

    for seconds, reflection_gain in [(0.037, 1.0), (0.061, 0.75), (0.101, 0.5)]:
        delay = round(seconds * SAMPLE_RATE)
        filtered = 0.0
        for i in range(delay, len(dry)):
            filtered += 0.22 * (dry[i - delay] - filtered)
            wet[i] += filtered * settings["space"] * reflection_gain
    return wet


def add_riser(mix, start, duration):
    rng = random.Random(819)
    count = round(duration * SAMPLE_RATE)
    offset = round(start * SAMPLE_RATE)
    filtered = 0.0
    for i in range(count):
        if offset + i >= len(mix):
            break
        progress = i / max(1, count - 1)
        noise = rng.uniform(-1, 1)
        filtered += (0.03 + 0.4 * progress) * (noise - filtered)
        release = min(1, (count - 1 - i) / max(1, 0.01 * SAMPLE_RATE))
        mix[offset + i] += 0.06 * filtered * progress * release


def add_impact(mix, start):
    rng = random.Random(927)
    offset = round(start * SAMPLE_RATE)
    count = round(0.65 * SAMPLE_RATE)
    for i in range(count):
        if offset + i >= len(mix):
            break
        time = i / SAMPLE_RATE
        envelope = math.exp(-9 * time) * min(1, time / 0.003)
        tone = 0.6 * math.sin(2 * math.pi * 65 * time) + 0.25 * rng.uniform(-1, 1)
        mix[offset + i] += tone * envelope * 0.09



def trim_events(events, end):
    return [(step, pitch, min(duration, end - step))
            for step, pitch, duration in events if step < end]


def thin_events(events, limit, blocked=None):
    blocked = blocked or set()

    ranked = sorted(events, key=lambda event: (
        event[0] in blocked, event[0] not in (0, 8), event[0]))
    return sorted(ranked[:limit])


def coordinate_arrangement(candidate, plan):

    for bar, info in zip(candidate, plan):
        restore_sources(bar)
        bar["source_events"] = copy.deepcopy({role: bar[role] for role in ("melody", "bass", "drums")})
        windows = [] if bar["pause"] is None else [tuple(bar["pause"])]
        bar["rest_windows"] = windows
        bar["active_until"] = 16
        melody = cut_notes(bar["melody"], windows)

        if not melody:
            melody = [(0, info["scale"][0], 2)]
        bar["melody"] = melody
        attacks = {step for step, pitch, duration in melody}
        occupancy = sum(duration for step, pitch, duration in melody) / 16
        foreground = len(melody) >= 4 or occupancy >= 0.6 or info["signature_bar"]
        bass_limit = 2 if foreground else 4
        if info["section"] == "intro":
            bass_limit = 0
        elif info["section"] == "chorus" and not foreground:
            bass_limit = 5
        bar["bass"] = thin_events(bar["bass"], bass_limit, attacks - {0})
        shortened = []
        for step, pitch, duration in bar["bass"]:
            later = [hit for hit in attacks if step < hit < step + duration]
            if later:
                duration = min(duration, max(1, min(later) - step))
            shortened.append((step, pitch, duration))
        bar["bass"] = shortened
        chord_events = list(CHORD_PATTERNS[bar["chord_pattern"]])
        if bar["chord_pattern"] == "sustain":
            chord_events = chord_events[:1]
        else:
            limit = 1 if foreground else (3 if info["section"] == "chorus" else 2)
            chord_events = sorted(sorted(chord_events, key=lambda e: (e[0] in attacks, e[0]))[:limit])

        notes = [(step, note, duration) for step, duration, note in chord_events]
        bar["chord_events"] = [(step, duration, note) for step, note, duration in cut_notes(notes, windows)]
        permitted = set(range(16))
        for instrument, hits in bar["drums"].items():
            hits.intersection_update(permitted)
            anchors = drum_anchors(info["section"], bar["drum_pattern"])[instrument] & permitted
            extras = hits - anchors
            limit = {"kick": 0 if foreground else 1,
                     "rim": 0 if foreground else 1,
                     "hat": 2 if foreground else (6 if info["section"] == "chorus" else 4)}[instrument]
            kept = sorted(extras, key=lambda step: (step in attacks, step % 2 != 0, step))[:limit]
            bar["drums"][instrument] = anchors | set(kept)
        mgrid = sounding_grid(melody)
        bar["chorus_events"] = []
        if info["section"] == "chorus" and not foreground and info["local_bar"] % 2 == 1:
            for step in (6, 10, 14):
                if all(p is None for p in mgrid[step:step + 2]) and all(not in_rest(t, windows) for t in range(step, step + 2)):
                    bar["chorus_events"] = [(step, 2, 1)]
                    break
        bar["allow_chime"] = (info["section"] in ("intro", "chorus")
                               and not foreground and info["local_bar"] % 4 == 2
                               and not any(start < 12 and start + length > 4 for start, length in windows))
        bar["lead_busy"] = foreground
        coordinate_harmony(bar, info)



def evaluate_space(candidate, chords, plan):
    _, scores = evaluate_musical(candidate, chords, plan)
    space = 0.0
    coordination = 0.0
    for bar, info in zip(candidate, plan):
        lead = {step for step, pitch, duration in bar["melody"]}
        bass = {step for step, pitch, duration in bar["bass"]}
        chord = {step for step, duration, note in bar["chord_events"]}
        drums = set().union(*bar["drums"].values())
        pileups = sum(max(0, sum(step in layer for layer in (lead, bass, chord, drums)) - 2)
                      for step in range(16))
        coordination += max(0, 1 - pileups / 6)
        rest_fraction = sum(p is None for p in sounding_grid(bar["melody"])) / 16
        target = lead_rest_target(bar, info)

        distance = max(0.0, abs(rest_fraction - target) - 0.12)
        space += max(0.0, 1 - distance / 0.5)
    scores["arrangement_space"] = space / len(candidate)
    scores["layer_coordination"] = coordination / len(candidate)
    weights = dict(ARRANGEMENT_WEIGHTS, arrangement_space=2.0, layer_coordination=2.2)
    total = sum(scores[name] * weight for name, weight in weights.items())
    return total / sum(weights.values()), scores





DRUM_GROOVES = {
    "straight": {"kick": {0, 8}, "anchors": {0}, "rim": {4, 12}, "hat": {2, 6, 10, 14}},
    "four_floor": {"kick": {0, 4, 8, 12}, "anchors": {0, 8}, "rim": {4, 12}, "hat": {2, 6, 10, 14}},
    "half_time": {"kick": {0, 10}, "anchors": {0}, "rim": {8}, "hat": {0, 6, 10, 14}},
    "syncopated": {"kick": {0, 6, 10}, "anchors": {0, 6}, "rim": {4, 12}, "hat": {2, 8, 14}},
    "broken_beat": {"kick": {0, 7, 10}, "anchors": {0, 7}, "rim": {4, 12}, "hat": {0, 6, 10, 14}},
    "offbeat_pulse": {"kick": {2, 8, 14}, "anchors": {2, 8}, "rim": {4, 12}, "hat": {0, 6, 10}},
    "sparse_backbeat": {"kick": {0}, "anchors": {0}, "rim": {12}, "hat": {6, 14}},
    "hat_skip": {"kick": {0, 8}, "anchors": {0}, "rim": {4, 12}, "hat": {2, 3, 6, 10, 11, 14}},
}


def allowed_drum_patterns(info):
    if info["section"] == "intro":
        return ["sparse_backbeat", "half_time", "offbeat_pulse"]
    if info["section"] == "pre_chorus":
        return ["straight", "syncopated", "hat_skip", "half_time"]
    if info["song_style"] == "upbeat":
        return ["four_floor", "syncopated", "broken_beat", "offbeat_pulse", "hat_skip"]
    return ["straight", "half_time", "broken_beat", "sparse_backbeat", "offbeat_pulse"]


def interval_fit(pitch, other):
    interval = abs(pitch - other) % 12
    return {0: 1.0, 3: 0.95, 4: 0.95, 5: 0.8, 7: 1.0,
            8: 0.85, 9: 0.85, 2: 0.4, 10: 0.4, 1: 0.05, 11: 0.05, 6: 0.15}[interval]


def chord_grid(bar, info):
    chord = voiced_chord(build_chords(info["scale"])[info["degree"]], bar["voicing"])
    grid = [[] for _ in range(16)]
    for step, duration, note_index in bar["chord_events"]:
        notes = chord if note_index == -1 else [chord[note_index % len(chord)] + 12]
        for position in range(step, step + duration):
            grid[position].extend(notes)
    return chord, grid


def coordinate_harmony(bar, info):
    chord, harmony = chord_grid(bar, info)
    scale = info["scale"]
    bass_grid = sounding_grid(bar["bass"])
    fixed = []
    for step, pitch, duration in bar["melody"]:
        overlaps = [note for position in range(step, step + duration)
                    for note in harmony[position]]

        if duration >= 4 or step % 4 == 0 or overlaps:
            choices = [p for p in range(scale[0], scale[0] + 20)
                       if p % 12 in {n % 12 for n in chord}]
            bass_notes = [p for p in bass_grid[step:step + duration] if p is not None]
            def cost(candidate):
                clashes = sum(1 - interval_fit(candidate, n) for n in overlaps + bass_notes)
                return clashes + 0.07 * abs(candidate - pitch)
            pitch = min(choices, key=cost)
        fixed.append((step, pitch, duration))
    bar["melody"] = fixed

    melody_grid = sounding_grid(fixed)
    cleaned = []
    for step, duration, note_index in bar["chord_events"]:
        if note_index >= 0:
            overlap = [p for p in melody_grid[step:step + duration] if p is not None]
            costs = []
            for index, note in enumerate(chord):
                played = note + 12
                costs.append((sum(1 - interval_fit(played, p) for p in overlap), index))
            note_index = min(costs)[1]
        cleaned.append((step, duration, note_index))
    bar["chord_events"] = cleaned

    safe_answers = []
    for step, duration, note_index in bar["chorus_events"]:
        overlap = [p for p in bass_grid[step:step + duration] if p is not None]
        note_index = min(range(len(chord)), key=lambda index:
                         sum(1 - interval_fit(chord[index] + 12, p) for p in overlap))
        safe_answers.append((step, duration, note_index))
    bar["chorus_events"] = safe_answers


def evaluate_harmony(candidate, chords, plan):
    _, scores = evaluate_space(candidate, chords, plan)
    harmony_total = 0.0
    groove_changes = []
    for index, (bar, info) in enumerate(zip(candidate, plan)):
        _, harmony = chord_grid(bar, info)
        melody = sounding_grid(bar["melody"])
        fits = [interval_fit(pitch, note)
                for pitch, notes in zip(melody, harmony) if pitch is not None
                for note in notes]
        harmony_total += sum(fits) / len(fits) if fits else 0.9
        if index and plan[index - 1]["section"] == info["section"]:
            left = {(name, step) for name,hits in bar["drums"].items() for step in hits}
            right = {(name, step) for name,hits in candidate[index - 1]["drums"].items() for step in hits}
            similarity = len(left & right) / max(1, len(left | right))

            groove_changes.append(closeness(similarity, 0.6, 0.65))
    scores["accompaniment_fit"] = harmony_total / len(candidate)
    scores["drum_variation"] = sum(groove_changes) / max(1, len(groove_changes))
    weights = dict(ARRANGEMENT_WEIGHTS, arrangement_space=2.0, layer_coordination=2.2,
                   accompaniment_fit=1.5, drum_variation=1.0)
    return sum(scores[k] * w for k,w in weights.items()) / sum(weights.values()), scores



def restore_sources(bar):

    source = bar.pop("source_events", None)
    if source is not None:
        for role in ("melody", "bass", "drums"):
            bar[role] = copy.deepcopy(source[role])


def choose_pause(rng, info):

    chance = 0.35 if info["song_style"] == "mellow" else 0.22
    if info["signature_bar"]:
        chance *= 0.5
    if info["local_bar"] == info["section_bars"] - 1:
        chance += 0.15
    if rng.random() > chance:
        return None
    length = rng.choice([2, 2, 4])
    start = rng.choice([4, 6, 8, 10, 12, 14])
    return (start, min(length, 16 - start))


def next_rest_boundary(bar, step):
    return min([start for start, length in bar["rest_windows"] if start > step] + [16])


def in_rest(step, windows):
    return any(start <= step < start + length for start, length in windows)


def cut_notes(events, windows):

    result = []
    for step, pitch, duration in events:
        if in_rest(step, windows):
            continue
        boundaries = [start for start, length in windows if step < start < step + duration]
        if boundaries:
            duration = min(boundaries) - step
        result.append((step, pitch, duration))
    return result


def lead_rest_target(bar, info):

    signature_density = sum(duration for step, duration in info["signature"]["rhythm"]) / 16
    target = 0.58 - 0.28 * info["intensity"]
    target += 0.08 * signature_density
    if info.get("sustained_lead", False):
        target += 0.06
    if info["song_style"] == "upbeat":
        target -= 0.05
    if bar["drum_pattern"] in ("half_time", "sparse_backbeat"):
        target += 0.06
    return max(0.2, min(0.75, target))


def evaluate_pauses(candidate, chords, plan):
    _, scores = evaluate_harmony(candidate, chords, plan)
    placement = []
    for bar, info in zip(candidate, plan):
        if bar["pause"] is None:
            continue
        start, length = bar["pause"]
        source = bar["source_events"]
        lead_events = source["melody"]

        prior_ends = [step + duration for step, pitch, duration in lead_events if step < start]
        following = [step for step, pitch, duration in lead_events if step >= start + length]
        nearby_end = max(0, 1 - abs(start - max(prior_ends)) / 8) if prior_ends else 0.2
        restart = 1.0 if following or start + length == 16 else 0.5
        cuts = sum(step < start < step + duration for step, pitch, duration in lead_events)
        placement.append(max(0, 0.65 * nearby_end + 0.35 * restart - 0.20 * cuts))

    totals = []
    repetitiveness = []
    for section in SONG_STRUCTURE:
        pairs = [(bar, info) for bar, info in zip(candidate, plan) if info["section"] == section["name"]]
        units = sum(sum(length for start, length in bar["rest_windows"]) for bar, info in pairs)
        target = 0.06 if pairs[0][1]["song_style"] == "mellow" else 0.035
        target += 0.025 * (1 - section["intensity"])
        if pairs[0][1].get("long_bass", False):
            target += 0.015
        ratio = units / (16 * len(pairs))
        excess = max(0, abs(ratio - target) - 0.025)
        totals.append(max(0, 1 - excess / 0.15))
        pauses = [tuple(bar["pause"]) for bar, info in pairs if bar["pause"] is not None]
        repetitiveness.append(1.0 if len(pauses) < 2 else len(set(pauses)) / len(pauses))
    scores["pause_fit"] = (0.55 * sum(totals) / len(totals)
                           + 0.30 * (sum(placement) / len(placement) if placement else 0.7)
                           + 0.15 * sum(repetitiveness) / len(repetitiveness))
    weights = dict(ARRANGEMENT_WEIGHTS, arrangement_space=2.0, layer_coordination=2.2,
                   accompaniment_fit=1.5, drum_variation=1.0, pause_fit=1.5)
    return sum(scores[name] * weight for name, weight in weights.items()) / sum(weights.values()), scores



def ensure_melody_plan(rng, plan):
    if "melody_family" in plan[0]:
        return

    for section in SONG_STRUCTURE:
        bars = [info for info in plan if info["section"] == section["name"]]
        length = rng.choice([2, 4])
        count = len(bars) // length
        if section["name"] == "intro":
            labels = ["A"] * count
        elif section["name"] == "verse":
            options = [["A", "B", "A", "B"], ["A", "A", "B", "A"],
                       ["A", "B", "B", "A"]]
            labels = rng.choice(options)[:count]
        elif section["name"] == "pre_chorus":
            labels = ["C"] * count
        else:
            labels = rng.choice([["D", "D", "A", "D"],
                                  ["D", "A", "D", "B"],
                                  ["A", "D", "B", "D"]])[:count]
        seen = {}
        for index, info in enumerate(bars):
            phrase_index = index // length
            family = labels[phrase_index]
            occurrence = seen.get(family, 0)
            if index % length == 0:
                seen[family] = occurrence + 1
            else:
                occurrence = seen[family] - 1
            info.update(melody_family=family, phrase_position=index % length,
                        phrase_length=length,
                        phrase_role="answer" if phrase_index % 2 or phrase_index == count - 1 else "question",
                        phrase_variant=occurrence % 3)
            info["signature_bar"] = family in ("A", "D") and index % length == 0


def create_phrase_motif(rng, signature, family):
    contour = rng.choice(["arch", "rising", "falling", "valley"])
    motif = []
    previous = rng.choice(signature["degrees"])
    for bar in range(4):
        events = []
        step = rng.choice([0, 0, 2])
        while step < 14:
            duration = min(rng.choice([2, 2, 4, 4, 6]), 16 - step)
            phase = (bar * 16 + step) / 64
            target = {"arch": 6 * math.sin(math.pi * phase),
                      "rising": 1 + 5 * phase,
                      "falling": 6 - 5 * phase,
                      "valley": 5 - 5 * math.sin(math.pi * phase)}[contour]
            options = [max(0, min(9, previous + move)) for move in (-2, -1, 0, 1, 2)]
            degree = min(rng.sample(options, len(options)), key=lambda p: abs(p - target))
            events.append((step, degree, duration))
            previous = degree
            step += duration + rng.choice([0, 2, 2, 4])
        motif.append(events)

    if family in ("A", "D"):
        motif[0] = [(step, degree, duration) for degree, (step, duration)
                    in zip(signature["degrees"], signature["rhythm"])]
        if family == "D":

            start, degree, duration = motif[0][-1]
            motif[0][-1] = (start, min(9, degree + 2), duration)
    return motif


def realise_phrase_bar(template, scale, chord, info):
    events = []
    last_bar = info["phrase_position"] == info["phrase_length"] - 1
    for index, (step, degree, duration) in enumerate(template):

        if info["phrase_variant"] and index >= max(1, len(template) // 2):
            degree += (1 if info["phrase_variant"] == 1 else -1)
        if info["section"] == "pre_chorus":
            degree += info["phrase_position"] // 2
        degree = max(0, min(9, degree))
        pitch = scale[degree % 7] + 12 * (degree // 7)
        if step % 4 == 0 or duration >= 4:
            options = [p + 12 for p in chord]
            pitch = min(options, key=lambda p: abs(p - pitch))
        if last_bar and index == len(template) - 1:

            if info["phrase_role"] == "answer":
                pitch = chord[0] + 12
            else:
                pitch = chord[min(1, len(chord) - 1)] + 12
            duration = min(max(4, duration), 16 - step)
        events.append((step, pitch, duration))
    return events


def mutate_phrase(rng, candidate, plan):
    family = rng.choice(sorted({bar["melody_family"] for bar in candidate}))
    part = rng.choice([bar["phrase_position"] for bar in candidate if bar["melody_family"] == family])
    reference = next(bar for bar in candidate if bar["melody_family"] == family and bar["phrase_position"] == part)
    template = copy.deepcopy(reference["melody_template"])
    index = rng.randrange(len(template))
    start, degree, duration = template[index]
    operation = rng.choice(["pitch", "duration", "rest", "contour"])
    if operation == "pitch":
        template[index] = (start, max(0, min(9, degree + rng.choice([-2, -1, 1, 2]))), duration)
    elif operation == "duration":
        next_start = template[index + 1][0] if index + 1 < len(template) else 16
        duration = max(2, min(next_start - start, duration + rng.choice([-2, 2])))
        template[index] = (start, degree, duration)
    elif operation == "rest" and len(template) > 2 and index > 0:
        del template[index]
    elif operation == "contour":
        shift = rng.choice([-1, 1])
        template = [(s, max(0, min(9, d + shift)), length) for s,d,length in template]

    for bar in candidate:
        if bar["melody_family"] == family and bar["phrase_position"] == part:
            bar["melody_template"] = copy.deepcopy(template)


def melody_shape(events):
    pitches = [pitch for step,pitch,duration in events]
    return [max(-2, min(2, b - a)) for a,b in zip(pitches,pitches[1:])]


def evaluate_phrases(candidate, chords, plan):
    _, scores = evaluate_pauses(candidate, chords, plan)
    recurrence = []
    cadence = []
    references = {}
    phrase_fingerprints = []
    for bar, info in zip(candidate, plan):
        key = (info["melody_family"], info["phrase_position"])
        melody = bar["melody"]
        rhythm = {(step,duration) for step,pitch,duration in melody}
        shape = melody_shape(melody)
        if key in references:
            earlier_rhythm, earlier_shape = references[key]
            rhythmic_fit = len(rhythm & earlier_rhythm) / max(1, len(rhythm | earlier_rhythm))
            pairs = list(zip(shape,earlier_shape))
            contour_fit = sum(a == b for a,b in pairs) / max(1,len(pairs))
            recurrence.append(0.55 * rhythmic_fit + 0.45 * contour_fit)
        else:
            references[key] = (rhythm,shape)
        if info["phrase_position"] == info["phrase_length"] - 1:
            chord = voiced_chord(chords[info["degree"]],bar["voicing"])
            final_pitch = melody[-1][1]
            goal = chord[0] + 12 if info["phrase_role"] == "answer" else chord[min(1,len(chord)-1)] + 12
            cadence.append(closeness(abs(final_pitch-goal),0,12))
        if info["phrase_position"] == 0:
            fingerprint = tuple((step, pitch - melody[0][1], duration) for step,pitch,duration in melody)
            phrase_fingerprints.append(fingerprint)
    unique_ratio = len(set(phrase_fingerprints)) / max(1,len(phrase_fingerprints))

    scores["phrase_coherence"] = sum(recurrence) / len(recurrence) if recurrence else 0.7
    scores["phrase_endings"] = sum(cadence) / max(1,len(cadence))
    scores["thematic_variety"] = closeness(unique_ratio,0.65,0.65)
    weights = dict(ARRANGEMENT_WEIGHTS, arrangement_space=2.0,layer_coordination=2.2,
                   accompaniment_fit=1.5,drum_variation=1.0,pause_fit=1.5,
                   phrase_coherence=1.8,phrase_endings=0.9,thematic_variety=1.0)
    return sum(scores[name]*weight for name,weight in weights.items())/sum(weights.values()),scores



def create_intensity_assets():
    definitions = [("punch_kick", 0.35), ("snare", 0.22), ("clap", 0.20),
                   ("low_tom", 0.35), ("open_hat", 0.32), ("crash", 1.0)]
    folder = SOUND_FOLDER / "percussion"
    folder.mkdir(parents=True, exist_ok=True)
    for name, duration in definitions:
        path = folder / f"{name}.wav"
        if path.exists():
            continue
        rng = random.Random(name)
        samples = []
        previous = 0.0
        for i in range(round(duration * SAMPLE_RATE)):
            t = i / SAMPLE_RATE
            noise = rng.uniform(-1, 1)
            high_noise = (noise - previous) * 0.5
            previous = noise
            if name in ("punch_kick", "low_tom"):
                base = 52 if name == "punch_kick" else 115
                angle = 2 * math.pi * (base * t + 90 * 0.02 * (1 - math.exp(-t / 0.02)))
                value = math.tanh(1.5 * math.sin(angle)) * math.exp(-14 * t)
            elif name == "snare":
                value = (0.65 * noise + 0.3 * math.sin(2 * math.pi * 185 * t)) * math.exp(-22 * t)
            elif name == "clap":
                bursts = sum(math.exp(-110 * (t - offset)) for offset in (0, .012, .024) if t >= offset)
                value = high_noise * bursts * .5
            else:
                decay = 12 if name == "open_hat" else 5
                metallic = math.sin(2 * math.pi * 3200 * t) * math.sin(2 * math.pi * 4217 * t)
                value = (0.75 * high_noise + 0.2 * metallic) * math.exp(-decay * t)
            edge = max(0, min(1, t / .002, (duration - t) / .02))
            samples.append(.75 * value * edge)
        write_wav(path, samples)
    folder = SOUND_FOLDER / "effects"
    folder.mkdir(parents=True, exist_ok=True)
    for name in ("noise_riser", "downlifter"):
        path = folder / f"{name}.wav"
        if path.exists():
            continue
        rng = random.Random(name)
        samples = []
        filtered = 0.0
        for i in range(2 * SAMPLE_RATE):
            t = i / SAMPLE_RATE
            progress = i / (2 * SAMPLE_RATE - 1)
            sweep = progress if name == "noise_riser" else 1 - progress
            filtered += (.025 + .6 * sweep) * (rng.uniform(-1, 1) - filtered)
            envelope = sweep ** 1.5 * min(1, t / .02, (2 - t) / .03)
            samples.append(.65 * filtered * envelope)
        write_wav(path, samples)


def prepare_energy_arrangement(candidate, plan, energy):
    if energy not in ("calm", "intense"):
        raise ValueError("Render intensity must be calm or intense.")
    bars = copy.deepcopy(candidate)
    arrangement_plan = copy.deepcopy(plan)
    for bar, info in zip(bars, arrangement_plan):
        bar["energy_accents"] = {"open_hat": [], "clap": [], "low_tom": []}
        bar["brass_events"] = []
        if energy == "calm":
            continue
        info["intensity"] = min(1.0, info["intensity"] + .25)
        forbidden = {step for start,length in bar["rest_windows"] for step in range(start,start+length)}
        if info["section"] == "intro":
            continue

        kicks = [0,4,8,12] if info["song_style"] == "upbeat" else [0,6,8,14]
        bar["drums"]["kick"] = {step for step in kicks if step not in forbidden}
        bar["drums"]["rim"] = {step for step in (4,12) if step not in forbidden}
        bar["drums"]["hat"] = {step for step in range(0,16,2) if step not in forbidden}
        foreground = bar["lead_busy"]
        lead_attacks = {step for step,pitch,duration in bar["melody"]}
        final = info["phrase_position"] == info["phrase_length"]-1
        if info["section"] in ("pre_chorus","chorus"):
            bar["energy_accents"]["open_hat"] = [step for step in (6,14) if step not in forbidden][:1 if foreground else 2]

            if final:
                for step in (13,15):
                    if step not in forbidden:
                        bar["drums"]["hat"].add(step)
            if info["section"] == "chorus":
                bar["energy_accents"]["clap"] = sorted(bar["drums"]["rim"])
        if final and not foreground:
            bar["energy_accents"]["low_tom"] = [step for step in (10,14)
                if step not in forbidden and step not in lead_attacks]
        chord = voiced_chord(build_chords(info["scale"])[info["degree"]],bar["voicing"])

        bass = list(bar["bass"])
        for step in (0,4,8,12):
            if step in forbidden or any(start<=step<start+duration for start,pitch,duration in bass):
                continue
            next_bass_start = min([start for start,pitch,duration in bass if start > step] + [16])
            length = min(2,next_rest_boundary(bar,step)-step,next_bass_start-step)
            if any(t in forbidden for t in range(step,step+length)):
                continue
            pitch = chord[0]-12
            bass.append((step,pitch,length))
        bar["bass"] = sorted(bass, key=lambda event: event[0])

        pattern_name = bar["chord_pattern"]
        replacements = {"sustain": "offbeat_stabs", "half_chords": "quarter_stabs",
                        "broken_chord": "stab_answer", "rising_arpeggio": "syncopated_stabs",
                        "seventh_arpeggio": "offbeat_stabs"}
        pattern_name = replacements.get(pattern_name, pattern_name)
        candidates = [(step,min(2,length),note) for step,length,note in CHORD_PATTERNS[pattern_name]
                      if step not in forbidden and step+min(2,length)<=16
                      and not any(t in forbidden for t in range(step,step+min(2,length)))]
        candidates.sort(key=lambda event:(event[0] in lead_attacks,event[0]))
        bar["chord_pattern"] = pattern_name
        bar["chord_events"] = sorted(candidates[:2 if foreground else 3])

        grid = sounding_grid(bar["melody"])
        if not foreground:
            for step in (6,10,14):
                if step+2<=16 and all(grid[t] is None and t not in forbidden for t in range(step,step+2)):
                    bar["brass_events"] = [(step,2)]
                    bar["chorus_events"] = []
                    break
    return bars, arrangement_plan



def intensity_sounds(sounds):
    needed = ["intense_lead", "brass", "punch_kick", "snare", "clap", "low_tom",
              "open_hat", "crash", "noise_riser", "downlifter"]
    missing = [name for name in needed if name not in sounds]
    if missing:
        raise ValueError("Missing intense sounds: " + ", ".join(missing))
    selected = dict(sounds)
    selected["melody"] = sounds["intense_lead"]
    selected["kick"] = sounds["punch_kick"]
    selected["rim"] = sounds["snare"]
    return selected


def add_effect(mix, sound, start, duration, volume):
    count = round(duration * SAMPLE_RATE)
    offset = round(start * SAMPLE_RATE)
    if count <= 1:
        return
    for i in range(count):
        if offset+i >= len(mix):
            break
        position = i * (len(sound)-1) / (count-1)
        left = int(position)
        fraction = position-left
        value = sound[left]*(1-fraction) + sound[min(left+1,len(sound)-1)]*fraction
        edge = min(1, i / (.01*SAMPLE_RATE), (count-1-i) / (.02*SAMPLE_RATE))
        mix[offset+i] += value * volume * max(0,edge)


def render_intense_accents(music, rhythm, bar, info, sounds, start, step_seconds, chord):
    for instrument, steps in bar["energy_accents"].items():
        volume = {"open_hat": .045, "clap": .06, "low_tom": .08}[instrument]
        for step in steps:
            add_percussion(rhythm, sounds[instrument], start+step*step_seconds, volume)
    for step, duration in bar["brass_events"]:

        fifth = min(chord[1:], key=lambda note: abs((note-chord[0]) % 12 - 7))
        for pitch in (chord[0]+12, fifth+12):
            add_instrument(music, sounds["brass"], pitch, start+step*step_seconds,
                           duration*step_seconds, .045, "brass")

    if info["local_bar"] == info["section_bars"]-1:
        length = min(8,bar["active_until"])
        add_effect(music,sounds["noise_riser"],start+(bar["active_until"]-length)*step_seconds,
                   length*step_seconds,.12)
    if info["local_bar"] == 0 and info["section"] != "intro":
        add_percussion(rhythm,sounds["crash"],start,.06)
        add_effect(music,sounds["downlifter"],start,4*step_seconds,.08)


def playback_manifest(tracks, plan, bpm, key, mode):
    sections = []
    for index, info in enumerate(plan):
        if info["local_bar"] == 0:
            sections.append({"name":info["section"],"start_bar":index,
                             "start_sample":round(index*4*60/bpm*SAMPLE_RATE),
                             "bars":info["section_bars"]})
    frames = round((len(plan)*4*60/bpm+2)*SAMPLE_RATE)
    return {"tracks":tracks,"sample_rate":SAMPLE_RATE,"frames":frames,
            "bpm":bpm,"key":key,"mode":mode,"beats_per_bar":4,
            "seconds_per_bar":4*60/bpm,"musical_bars":len(plan),
            "release_tail_seconds":2,"sections":sections,
            "switching":"Keep paired tracks at the same playback position and crossfade near a bar boundary.",
            "looping":"Complete-song exports include a release tail; seamless section loops require separate handling."}



def evaluate(candidate, chords, plan):
    _, scores = evaluate_phrases(candidate,chords,plan)
    pulse = []
    for bar in candidate:
        attacks = [step for step,pitch,duration in bar["melody"]]
        anchored = sum(step % 4 == 0 for step in attacks)
        eighths = sum(step % 2 == 0 for step in attacks)
        pulse.append(0.65 * eighths / max(1,len(attacks))
                     + 0.35 * min(1,anchored / 2))
    scores["melody_pulse"] = sum(pulse)/len(pulse)
    weights = dict(ARRANGEMENT_WEIGHTS, arrangement_space=2.0,layer_coordination=2.2,
                   accompaniment_fit=1.5,drum_variation=1.0,pause_fit=1.5,
                   phrase_coherence=1.8,phrase_endings=0.9,thematic_variety=1.0,
                   melody_pulse=1.0)
    return sum(scores[name]*weight for name,weight in weights.items())/sum(weights.values()),scores



LEVEL_KITS = {
    "snow": {
        "composition": ("major", "mellow"),
        "voices": {
            "lead": ("glass_tines", .48, .003, .10, ((1, 1, 4), (2, .23, 9), (3, .17, 13), (7, .08, 32))),
            "pad": ("chorused_keys", .70, .024, .20, ((1, 1, 2), (.995, .30, 2), (1.006, .28, 2), (2, .18, 5), (3, .09, 8))),
            "accent": ("music_box", .32, .004, .13, ((1, 1, 7), (2, .3, 12), (4, .14, 16))),
        },
        "drums": ("soft_kick", "soft_rim", "light_shaker", "soft_kick", "soft_rim", "noise_riser"),
        "gains": (.28, .22, .15, .19, .18, .07),
    },
    "forest": {
        "composition": ("major", "upbeat"),
        "voices": {
            "glitch": ("glitch_pluck", .075, .004, .035, ((1, 1, 9), (3, .5, 16), (7, .35, 24))),
        },
        "drums": ("punch_kick", "clap", "closed_hat", "low_tom", "snare", "downlifter"),
        "gains": (.35, .44, .24, .29, .32, .12),
    },
    "cave": {
        "composition": ("minor", "mellow"),
        "voices": {
            "lead": ("stone_mallet", .38, .005, .14, ((1, 1, 6), (2.01, .19, 11), (3, .26, 12), (4.17, .11, 14))),
            "pad": ("cavern_pulse", .90, .065, .26, ((1, 1, 1.6), (.993, .40, 1.6), (1.008, .32, 1.6), (2, .23, 4), (5, .07, 9))),
            "accent": ("saturated_brass", .38, .010, .08, ((1, 1, 2), (2, .53, 4), (3, .28, 5), (5, .11, 9))),
            "strings": ("bowed_strings", .46, .047, .15, ((1, 1, 2), (1.004, .45, 2), (2, .50, 4), (3, .36, 5), (4, .23, 7), (6, .12, 9))),
        },
        "drums": ("low_tom", "soft_rim", "closed_hat", "punch_kick", "low_tom", "downlifter"),
        "gains": (.32, .16, .09, .32, .24, .13),
    },
}


# The kick and bass share this four-bar groove. The last bar leads into the loop.
FOREST_KICKS = ((0, 6, 10), (0, 7, 10), (0, 6, 11), (0, 6, 10, 14))


# Each option supplies a different harmonic and rhythmic starting point.
# Adjacent seeds cycle through the three options for the same theme.
THEME_ARRANGEMENTS = {
    "snow": (
        ("C", 104, None),
        ("F", 98, (0, 1, 5, 4)),
        ("D", 108, (5, 3, 0, 4)),
    ),
    "forest": (
        ("G", 112, None),
        ("E", 116, (5, 3, 0, 4)),
        ("Bb", 120, (0, 4, 1, 3)),
    ),
    "cave": (
        ("A", 100, None),
        ("D", 94, (0, 1, 5, 6)),
        ("E", 106, (0, 3, 6, 4)),
    ),
}

FOREST_KICK_VARIANTS = (
    FOREST_KICKS,
    ((0, 3, 8, 12), (0, 5, 8), (0, 3, 10, 13), (0, 5, 8, 12)),
    ((0, 4, 8, 12), (0, 4, 10, 13), (0, 4, 8, 12), (0, 4, 8, 11, 14)),
)

SNOW_BASS_VARIANTS = (
    (
        ((7, 0, 3), (11, 7, 2), (14, 12, 2)),
        ((0, 0, 3), (5, 12, 2), (8, 0, 3), (12, 7, 2), (15, 12, 1)),
        ((0, 0, 3), (4, 7, 2), (7, 0, 2), (10, 12, 2), (14, 7, 2)),
    ),
    (
        ((4, 0, 3), (10, 7, 3)),
        ((0, 0, 4), (6, 7, 2), (10, 0, 3), (14, 12, 2)),
        ((0, 0, 3), (5, 7, 3), (11, 12, 2)),
    ),
    (
        ((2, 0, 3), (8, 12, 2), (12, 7, 3)),
        ((2, 0, 2), (6, 12, 2), (10, 7, 2), (14, 0, 2)),
        ((0, 0, 2), (3, 7, 2), (8, 12, 2), (11, 0, 2), (14, 7, 2)),
    ),
)

CAVE_BASS_VARIANTS = (
    (((0, 0, 12),), ((10, 7, 4),), ((0, 0, 12),), ((0, 0, 9), (10, 7, 4))),
    (((2, 0, 10),), ((0, 0, 5),), ((2, 0, 6), (10, 12, 4)), ((7, 7, 7),)),
    (((0, 0, 6), (9, 0, 5)), ((4, 7, 8),), ((0, 0, 5), (8, 12, 5)), ((0, 0, 12),)),
)


def forest_kick():
    for index in range(round(.18 * SAMPLE_RATE)):
        time = index / SAMPLE_RATE
        cycles = 54 * time + 115 * .016 * (1 - math.exp(-time / .016))
        envelope = min(1.0, time / .002, max(0, .18 - time) / .018)
        body = math.sin(2 * math.pi * cycles) * math.exp(-18 * time)
        click = math.sin(2 * math.pi * 1550 * time) * math.exp(-210 * time)
        yield envelope * (.75 * body + .25 * click)


def forest_bass(pitch, steps, bpm, user_dir, bass_samples):
    key = (pitch, steps)
    if key in bass_samples:
        return bass_samples[key]

    # Render at the final pitch, so dropping an octave cannot stretch the sample.
    # Size the sustain for the existing 20% gameplay tempo increase.
    duration = steps * 60 / (4 * bpm * 1.20)
    frequency = ROOT_FREQUENCY * 2 ** ((pitch - 69) / 12)
    filename = f"music/pcg/samples/forest_pulse_bass_{pitch}_{steps}_{bpm}.wav"
    count = round(duration * SAMPLE_RATE)

    def waveform():
        for index in range(count):
            time = index / SAMPLE_RATE
            tail = (count - 1 - index) / SAMPLE_RATE
            envelope = min(1.0, time / .023, tail / .025)
            phase = 2 * math.pi * frequency * time
            yield envelope * (.54 * math.sin(phase) + .22 * math.sin(phase * 2)
                              + .15 * math.sin(phase * 3) + .09 * math.sin(phase * 5))

    write_wav(user_dir / filename, waveform())
    bass_samples[key] = filename
    return filename


def theme_bass_sample(theme, pitch, steps, bpm, user_dir, cache):
    key = (pitch, steps)
    if key in cache:
        return cache[key]

    name = "finger_bass" if theme == "snow" else "growl_bass"
    path = f"music/pcg/samples/{theme}_{name}_{pitch}_{steps}_{bpm}.wav"
    count = round(steps * 60 * SAMPLE_RATE / (4 * bpm * 1.20))
    frequency = ROOT_FREQUENCY * 2 ** ((pitch - 69) / 12)

    def waveform():
        for index in range(count):
            time = index / SAMPLE_RATE
            tail = (count - 1 - index) / SAMPLE_RATE
            phase = 2 * math.pi * frequency * time
            if theme == "snow":
                # String harmonics speak quickly and fall away into a rounded note.
                body = .57 * math.sin(phase) + .21 * math.sin(2 * phase)
                pluck = (.32 * math.sin(3 * phase) + .20 * math.sin(5 * phase)
                         + .12 * math.sin(7 * phase)) * math.exp(-time * 19)
                envelope = min(1.0, time / .007, tail / .026)
                yield (body + pluck) * math.exp(-time * 3) * envelope
            else:
                # Slightly detuned saw voices beat against one another over a stable sub.
                bloom = min(1.0, time / .16)
                buzz = sum(
                    math.sin(phase * detune * harmonic) * bloom ** (harmonic / 4) / harmonic
                    for detune in (.985, 1.015)
                    for harmonic in range(2, 8)
                )
                envelope = min(1.0, time / .055, tail / .075)
                yield .77 * math.tanh(.86 * math.sin(phase) + .62 * buzz) * envelope

    write_wav(user_dir / path, waveform())
    cache[key] = path
    return path


def theme_voice(duration, attack, release, partials):
    """Create a faded A4 instrument sample with independently decaying partials."""
    count = round(duration * SAMPLE_RATE)
    total = sum(gain for _, gain, _ in partials)
    for index in range(count):
        time = index / SAMPLE_RATE
        tail = (count - 1 - index) / SAMPLE_RATE
        envelope = min(1.0, time / attack, tail / release)
        tone = sum(
            gain * math.exp(-decay * time) *
            math.sin(2 * math.pi * ROOT_FREQUENCY * ratio * time)
            for ratio, gain, decay in partials
        )
        yield .8 * envelope * tone / total


def forest_synth(role):
    durations = {"lead": .24, "pad": .40, "accent": .18}
    duration = durations[role]
    count = round(duration * SAMPLE_RATE)
    for index in range(count):
        time = index / SAMPLE_RATE
        tail = (count - 1 - index) / SAMPLE_RATE
        phase = 2 * math.pi * ROOT_FREQUENCY * time
        if role == "pad":
            attack = .025
            # Three detuned saws with a closing harmonic envelope.
            tone = sum(
                math.sin(phase * ratio * harmonic) * math.exp(-harmonic * time * 3) / harmonic
                for ratio in (.994, 1.0, 1.007)
                for harmonic in range(1, 9)
            ) / 5
        else:
            attack = .004
            # A fast-decaying modulation index gives each pluck a brighter attack.
            index_depth = 3.5 if role == "lead" else 4.5
            fm = math.sin(phase + index_depth * math.exp(-time * 29) * math.sin(phase * 2))
            overtone = math.sin(phase * 3) * math.exp(-time * 16)
            tone = (.68 * fm + .26 * overtone) * math.exp(-time * 5)
        yield min(1.0, time / attack, tail / .045) * tone


def forest_percussion(role):
    rng = random.Random(f"forest-{role}")
    duration = .18 if role == "rim" else .065
    previous = 0.0
    for index in range(round(duration * SAMPLE_RATE)):
        time = index / SAMPLE_RATE
        noise = rng.uniform(-1, 1)
        bright_noise = .5 * (noise - previous)
        previous = noise
        if role == "rim":
            bursts = sum(math.exp(-145 * (time - offset))
                         for offset in (0, .011, .023) if time >= offset)
            body = math.sin(2 * math.pi * 184 * time) * math.exp(-25 * time)
            tone = .64 * bright_noise * bursts + .23 * body
        else:
            metal = math.sin(2 * math.pi * 4871 * time) * math.sin(2 * math.pi * 6581 * time)
            tone = (.68 * bright_noise + .27 * metal) * math.exp(-53 * time)
        yield min(1.0, max(0, duration - time) / .012) * tone


def snow_tine_voice(duration, attack, release, partials):
    for index, warm_body in enumerate(theme_voice(duration, attack, release, partials)):
        time = index / SAMPLE_RATE
        phase = 2 * math.pi * ROOT_FREQUENCY * time
        # A bright metallic strike decays faster than the warm, beating lower tones.
        strike = math.sin(phase + 5.1 * math.exp(-time * 32) * math.sin(phase * 2.005))
        sparkle = math.sin(phase * 6.97) * math.exp(-time * 49)
        chorus = .5 * (math.sin(phase * .994) + math.sin(phase * 1.007))
        envelope = min(1.0, time / attack, max(0, duration - time) / release)
        yield (.32 * warm_body + envelope * (
            .40 * strike * math.exp(-time * 8) + .15 * sparkle
            + .19 * chorus * math.exp(-time * 4)
        ))


def cave_brass_voice(duration, attack, release, partials):
    for index, body in enumerate(theme_voice(duration, attack, release, partials)):
        time = index / SAMPLE_RATE
        phase = 2 * math.pi * ROOT_FREQUENCY * time
        # The swell opens the upper harmonics before the sound cuts away.
        bloom = min(1.0, time / .085) * math.exp(-time * 3.5)
        buzz = sum(
            math.sin(phase * detune * harmonic) * bloom ** (harmonic / 3) / harmonic
            for detune in (.992, 1.008)
            for harmonic in range(2, 10)
        )
        envelope = min(1.0, time / attack, max(0, duration - time) / release)
        yield .77 * math.tanh(1.6 * body + 1.3 * buzz) * envelope


def cave_room(waveform):
    # Short, diffuse reflections add space without a rhythmic echo.
    dry = list(waveform)
    taps = [(round(SAMPLE_RATE * seconds), gain) for seconds, gain in
            ((.029, .19), (.047, -.12), (.071, .09), (.109, .06), (.157, -.04))]
    wet = [0.0] * (len(dry) + taps[-1][0])
    for index, sample in enumerate(dry):
        wet[index] += .70 * sample
        for delay, gain in taps:
            wet[index + delay] += gain * sample
    return wet


def export_theme_samples(theme, kit, user_dir):
    sample_dir = user_dir / "music" / "pcg" / "samples"
    sample_dir.mkdir(parents=True, exist_ok=True)
    samples = {}
    for role, (name, *voice) in kit["voices"].items():
        filename = f"{theme}_{name}.wav"
        waveform = theme_voice(*voice)
        if theme == "snow" and role == "lead":
            waveform = snow_tine_voice(*voice)
        elif theme == "cave" and role in ("lead", "strings", "accent"):
            filename = f"{theme}_{name}_room.wav"
            if role == "accent":
                waveform = cave_brass_voice(*voice)
            waveform = cave_room(waveform)
        write_wav(sample_dir / filename, waveform)
        samples[role] = f"music/pcg/samples/{filename}"

    if theme == "forest":
        for role, name in (("lead", "fm_pluck"), ("pad", "detuned_saws"), ("accent", "fm_answer")):
            filename = f"forest_{name}.wav"
            write_wav(sample_dir / filename, forest_synth(role))
            samples[role] = f"music/pcg/samples/{filename}"

    roles = ("kick", "rim", "hat", "punch", "snare", "effect")
    for role, name in zip(roles, kit["drums"]):
        category = "effects" if role == "effect" else "percussion"
        filename = f"{theme}_{role}.wav"
        if theme == "forest" and role == "kick":
            filename = "forest_click_kick.wav"
            write_wav(sample_dir / filename, forest_kick())
        elif theme == "forest" and role in ("rim", "hat"):
            filename = f"forest_crisp_{role}.wav"
            write_wav(sample_dir / filename, forest_percussion(role))
        else:
            waveform = load_sound(SOUND_FOLDER / category / f"{name}.wav")
            if theme == "cave" and role in ("kick", "snare"):
                filename = f"cave_room_{role}.wav"
                waveform = cave_room(waveform)
            write_wav(sample_dir / filename, waveform)
        samples[role] = f"music/pcg/samples/{filename}"
    return samples


def level_music_profile(layout, bar_count):
    first = layout.spawn[0]
    span = max(1, layout.finish_x - first)
    hazards = [enemy.x for enemy in layout.enemies] + [x for x, _ in layout.spikes]
    profile = []
    for bar in range(bar_count):
        left = first + span * bar / bar_count
        right = first + span * (bar + 1) / bar_count
        # Use the densest local window in each stretch, like the runtime check.
        peak = max(
            (sum(x - 2 <= hazard <= x + 12 for hazard in hazards)
             for x in range(math.floor(left), math.ceil(right))),
            default=0,
        )
        profile.append(min(1.0, 0.20 + 0.15 * peak))
    return profile


def arrange_snow_bar(note, bass_note, bar, chord, root, index, intensity, drum_gains, variation):
    rests = bar["rest_windows"]
    quiet_opening = index < (2, 3, 1)[variation] and intensity < .5

    for step, pitch, _ in bar["melody"]:
        if variation == 1 and index % 4 == 1:
            note(step, pitch, "accent", .24)
        else:
            note(step, pitch, "lead", .35)
        if step % 8 == 0:
            note(step, pitch + 12, "accent", .10, 1)

    # Bright octave answers and a dry rim give Snow a crisp identity from bar one.
    bell_pitch = 72 + (root - 72) % 12
    bell_steps = ((2, 6), (4, 12), (3, 9))[variation]
    for step, pitch in zip(bell_steps, (bell_pitch, bell_pitch + 7)):
        if not in_rest(step, rests):
            note(step, pitch, "accent", .25 if index % 2 == 0 else .17)
    if quiet_opening:
        note(4, 69, "rim", .19)

    # Offbeat chord pushes and a soft backbeat give Snow a steady pop pocket.
    chord_steps = ((0, 6, 10), (0, 8), (2, 6, 14))[variation]
    for step in chord_steps if not quiet_opening else chord_steps[:2]:
        if not in_rest(step, rests):
            for pitch in chord:
                note(step, pitch, "pad", .10 if step == 0 else .07)

    bass_root = 43 + (root - 43) % 12
    bassline = SNOW_BASS_VARIANTS[variation][0 if quiet_opening else 1 + index % 2]
    for step, interval, steps in bassline:
        if not in_rest(step, rests):
            steps = min(steps, next_rest_boundary(bar, step) - step)
            bass_note(step, bass_root + interval, steps, .42 if interval == 0 else .32)

    if not quiet_opening:
        kick_steps = ((0, 8, 10), (0, 7, 10), (0, 6, 8, 14))[variation]
        for role, steps in (("kick", kick_steps), ("rim", (4, 12)), ("hat", (2, 6, 10, 14))):
            for step in steps:
                if not in_rest(step, rests):
                    note(step, 69, role, drum_gains[role])
        if index % 2 == 1 and not in_rest(14, rests):
            note(14, chord[-1] + 12, "accent", .10)

    for step, role in ((8, "punch"), (12, "snare")):
        if not in_rest(step, rests):
            note(step, 69, role, drum_gains[role], 1)


def arrange_cave_bar(note, bass_note, bar, chord, root, index, intensity, drum_gains, variation):
    rests = bar["rest_windows"]
    bass_root = 37 + (root - 37) % 12
    note(0, bass_root + 12, "pad", .23)

    # Establish the brass silhouette in the base music, with room between calls.
    phrase_bar = index % 4
    if phrase_bar == 0:
        note(0, bass_root + 12, "accent", .57)
        if not in_rest(6, rests):
            note(6, bass_root + 19, "accent", .34)
    elif phrase_bar == 2 and not in_rest(11, rests):
        note(11, bass_root + 12, "accent", .47)

    # Alternate a low mallet call with a string reply.
    mallet_bars = ((0, 2), (0, 1), (1, 3))[variation]
    if phrase_bar in mallet_bars:
        melody = bar["melody"]
        steps = (0, 6) if phrase_bar == 0 else (2, 7)
        for step, (_, pitch, _) in zip(steps, melody):
            if not in_rest(step, rests):
                note(step, 53 + (pitch - 53) % 12, "lead", .34)
    else:
        steps = (8, 12) if phrase_bar == 1 else (6, 8, 12)
        for step, pitch in zip(steps, reversed(chord)):
            if not in_rest(step, rests):
                note(step, pitch, "strings", .18)

    # Vary the gaps between growls without losing the long, swelling tone.
    bassline = CAVE_BASS_VARIANTS[variation][phrase_bar]
    for step, interval, steps in bassline:
        bass_note(step, bass_root + interval, steps, .50 if step == 0 else .36)
    if phrase_bar == 1 and intensity >= .5 and bassline[0][0] >= 8:
        bass_note(0, bass_root, 7, .40)
    if not in_rest(13, rests):
        bass_note(13, bass_root, 3, .39, 1)

    kick_steps = ((0,), (0, 11)) if variation == 0 else (
        ((2,), (2, 10)) if variation == 1 else ((0, 8), (0, 7, 12))
    )
    for step in kick_steps[phrase_bar // 2]:
        if not in_rest(step, rests):
            note(step, 69, "kick", drum_gains["kick"])
    if phrase_bar in (1, 3) and not in_rest(8, rests):
        note(8, 69, "rim", drum_gains["rim"])

    for step, role in ((0, "punch"), (10, "punch"), (14, "snare")):
        if not in_rest(step, rests):
            note(step, 69, role, drum_gains[role], 1)
    for step in (4, 10):
        if not in_rest(step, rests):
            note(step, bass_root + 12, "accent", .32, 1)


def export_level_song(layout, theme, seed, user_dir, stem):
    kit = LEVEL_KITS[theme]
    mode, style = kit["composition"]
    arrangements = THEME_ARRANGEMENTS[theme]
    variation = seed % len(arrangements)
    key, bpm, progression = arrangements[variation]
    rng = random.Random(seed)
    scale = build_scale(key, mode)
    chords = build_chords(scale)
    signature = create_signature(rng)
    progressions = choose_progressions(rng, mode)
    if progression is not None:
        progressions["intro"] = progressions["verse"] = progression
        progressions["chorus"] = progression[2:] + progression[:2]
    plan = make_bar_plan(progressions)
    profile = level_music_profile(layout, len(plan))
    for info, intensity in zip(plan, profile):
        info.update(intensity=intensity, song_style=style, signature=signature,
                    scale=scale, signature_bar=info["local_bar"] % 4 == 0,
                    sustained_lead=False, long_bass=theme == "cave")

    _, winner = evolve_music(rng, scale, chords, plan, style)
    create_sound_bank()
    samples = export_theme_samples(theme, kit, user_dir)
    drum_gains = dict(zip(("kick", "rim", "hat", "punch", "snare", "effect"), kit["gains"]))
    bass_samples = {}
    events = []
    for index, (bar, info) in enumerate(zip(winner, plan)):
        start = index * 4

        def note(step, pitch, role, gain, high=0):
            events.append((start + step / 4, pitch, samples[role], gain, high))

        chord_notes = chords[info["degree"]]
        chord = voiced_chord(chord_notes, bar["voicing"])
        root = chord_notes[0]
        if theme in ("snow", "cave"):
            arrange_bar = arrange_snow_bar if theme == "snow" else arrange_cave_bar
            def bass_note(step, pitch, steps, gain, layer=0):
                sample = theme_bass_sample(theme, pitch, steps, bpm, user_dir, bass_samples)
                events.append((start + step / 4, 69, sample, gain, layer))

            arrange_bar(note, bass_note, bar, chord, root, index, info["intensity"], drum_gains, variation)
            note(0, 69, "effect", drum_gains["effect"], 2)
            continue

        rests = bar["rest_windows"]
        melody = bar["melody"]
        for index_in_bar, (step, pitch, _) in enumerate(melody):
            if variation == 1 and index % 4 in (1, 3):
                note(step, pitch, "accent", .23)
            else:
                note(step, pitch, "lead", .29)
            if step % 4 == 0:
                next_attack = melody[index_in_bar + 1][0] if index_in_bar + 1 < len(melody) else 16
                if step + 2 < min(next_attack, next_rest_boundary(bar, step)):
                    note(step + 2, pitch + 12, "accent", .09)

        for step, _, note_index in bar["chord_events"]:
            if note_index == -1:
                for offset, pitch in enumerate(chord):
                    if step + offset < next_rest_boundary(bar, step):
                        note(step + offset, pitch, "pad", .075)
            else:
                note(step, chord[note_index % len(chord)] + 12, "pad", .075)

        kicks = FOREST_KICK_VARIANTS[variation][index % 4]
        for step, next_kick in zip(kicks, kicks[1:] + (16,)):
            note(step, 69, "kick", drum_gains["kick"])
            # Leave the kick a sixteenth on its own, then hold the bass.
            bass_step = step + 1
            steps = next_kick - bass_step
            pitch = 34 + (root - 34) % 12
            if index % 4 == 3 and step == kicks[-1]:
                pitch = 34 + (root + 7 - 34) % 12
            sample = forest_bass(pitch, steps, bpm, user_dir, bass_samples)
            events.append((start + bass_step / 4, 69, sample, .30, 0))

        for step in (4, 12):
            note(step, 69, "rim", drum_gains["rim"])
        hat_steps = ((2, 6, 10, 14), (1, 5, 9, 13), (2, 4, 6, 10, 12, 14))[variation]
        hats = bar["drums"]["hat"].union(hat_steps)
        for step in sorted(hats):
            if not in_rest(step, rests):
                note(step, 69, "hat", drum_gains["hat"] * (.65 if step % 4 else .45))

        if index % 2 == 1:
            for step, pitch in ((12, chord[-1]), (13, chord[-1]), (15, chord[0] + 12)):
                if not in_rest(step, rests):
                    note(step, pitch + 12, "glitch", .17, 1)
            if not in_rest(14, rests):
                note(14, 69, "rim", .31, 1)
        for step, role in ((3, "punch"), (9, "punch"), (15, "hat")):
            if not in_rest(step, rests):
                note(step, 69, role, drum_gains[role], 1)
        note(0, 69, "effect", drum_gains["effect"], 2)

    events.sort(key=lambda event: event[0])
    fields = ("beats", "pitches", "samples", "gains", "layers")
    rows = ["(adaptive-song", f"  (bpm {bpm})", f"  (bars {len(plan)})",
            f"  (start-column {layout.spawn[0]})", f"  (finish-column {layout.finish_x})"]
    for field, values in zip(fields, zip(*events)):
        rows.append(f"  ({field} " + " ".join(json.dumps(value) for value in values) + ")")
    rows.append(")")
    song_path = user_dir / "music" / "pcg" / f"{stem}.song"
    song_path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return song_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generations", type=int, default=GENERATIONS)
    parser.add_argument("--intensity", choices=["calm", "intense", "both"],
                        help="Export one intensity or a synchronised pair.")
    parser.add_argument(
    "--export-events",
    action="store_true",
    help="Export the evolved melody as beat-based events.",
    )
    parser.add_argument("--theme", choices=["snow", "forest", "cave"], default="snow")
    parser.add_argument(
        "--sound-preset",
        choices=["auto", "sweet", "retro", "aggressive"],
        default="auto",
    )
    args = parser.parse_args()
    if args.generations < 1:
        parser.error("--generations must be at least 1")
    create_sound_bank()
    key, mode, bpm, seed, song_style, effects = read_settings()
    theme_presets = {"snow": "sweet", "forest": "retro", "cave": "aggressive"}
    kits = {
        # Lead, pad, chime, bass, chorus
        "sweet": ("soft_flute", "airy_pad", "soft_bell", "round_bass", "crystal_arpeggio"),
        "retro": ("soft_square_lead", "warm_pad", "bright_chime", "disco_bass", "octave_square"),
        "aggressive": ("pulse_pluck", "warm_saw", "bright_chime", "sub_808", "sparkle_pluck"),
    }
    preset = (
        theme_presets[args.theme]
        if args.sound_preset == "auto"
        else args.sound_preset
    )

    energy = "calm" if args.export_events else (
        args.intensity or read_choice("Intensity", ["calm", "intense", "both"], "calm")
    )
    energies = ["calm", "intense"] if energy == "both" else [energy]

    roles = [
        ("melody", "melody"),
        ("pad", "pads"),
        ("chime", "chimes"),
        ("bass", "bass"),
        ("chorus", "chorus"),
    ]
    sounds = {}
    instrument_names = {}
    for (role, category), name in zip(roles, kits[preset]):
        sounds[role] = load_sound(SOUND_FOLDER / category / f"{name}.wav")
        instrument_names[role] = name

    print(f"Sound preset: {preset} (lead: {instrument_names['melody']})")
    sounds["bass_name"] = instrument_names["bass"]
    if "intense" in energies:
        sounds["intense_lead"], instrument_names["intense_lead"] = choose_sound("intense_leads")
        sounds["brass"], instrument_names["brass"] = choose_sound("brass")
    for role, filename in [("kick", "soft_kick"), ("shaker", "light_shaker"),
                           ("rim", "soft_rim"), ("hat", "closed_hat")]:
        sounds[role] = load_sound(SOUND_FOLDER / "percussion" / f"{filename}.wav")
    if "intense" in energies:
        for name in ("punch_kick", "snare", "clap", "low_tom", "open_hat", "crash"):
            sounds[name] = load_sound(SOUND_FOLDER / "percussion" / f"{name}.wav")
        sounds["noise_riser"] = load_sound(SOUND_FOLDER / "effects" / "noise_riser.wav")
        sounds["downlifter"] = load_sound(SOUND_FOLDER / "effects" / "downlifter.wav")
    rng = random.Random(seed)
    scale = build_scale(key, mode)
    chords = build_chords(scale)
    signature = create_signature(rng)
    progressions = choose_progressions(rng, mode)
    plan = make_bar_plan(progressions)
    for info in plan:
        info["song_style"] = song_style
        info["signature"] = signature
        info["scale"] = scale
        info["signature_bar"] = info["local_bar"] % 4 == 0
        info["sustained_lead"] = instrument_names["melody"] in ("soft_flute", "soft_square_lead")
        info["long_bass"] = instrument_names["bass"] == "sub_808"
    print("\nSignature scale degrees:", signature["degrees"])
    print("Signature timing:", signature["rhythm"])
    initial, winner = evolve_music(rng, scale, chords, plan, song_style,
                                  generations=args.generations)
    OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)
    filename = f"{key.replace('#', '_sharp')}_{mode}_{bpm}_{seed}_{song_style}_{effects}"
    if args.export_events:
        events = []


        for bar_index, bar in enumerate(winner):
            for step, pitch, duration in bar["melody"]:
                events.append({
                    "beat": bar_index * 4 + step / 4,
                    "duration_beats": duration / 4,
                    "pitch": pitch,
                    "instrument": "melody",
                })

        song = {
            "bpm": bpm,
            "loop_beats": len(winner) * 4,
            "events": sorted(events, key=lambda event: event["beat"]),
        }

        output = OUTPUT_FOLDER / f"song_{filename}.json"
        output.write_text(json.dumps(song, indent=2), encoding="utf-8")
        print(f"Saved song events to {output}")


        song_path = SCRIPT_FOLDER.parent / "data" / "music" / "adaptive_test.song"
        song_path.parent.mkdir(parents=True, exist_ok=True)

        beats = " ".join(str(event["beat"]) for event in song["events"])
        pitches = " ".join(str(event["pitch"]) for event in song["events"])


        lead_name = instrument_names["melody"]
        lead_path = f"sounds/pcg/{lead_name}_a4.wav"
        lead_output = SCRIPT_FOLDER.parent / "data" / lead_path
        lead_output.parent.mkdir(parents=True, exist_ok=True)

        # Make a short, softly faded note from the selected A4 waveform.
        duration = 0.12
        attack = 0.015
        release = 0.025
        sample_count = round(duration * SAMPLE_RATE)

        write_wav(
            lead_output,
            (
                sample * min(1.0, t / attack, (duration - t) / release)
                for i, sample in enumerate(sounds["melody"][:sample_count])
                for t in [i / SAMPLE_RATE]
            ),
        )

        song_path.write_text(
            f"(adaptive-song\n"
            f"  (bpm {song['bpm']})\n"
            f"  (loop-beats {song['loop_beats']})\n"
            f'  (lead-sample "{lead_path}")\n'
            f"  (beats {beats})\n"
            f"  (pitches {pitches})\n"
            f")\n",
            encoding="utf-8",
        )
        print(f"Saved SuperTux song to {song_path}")


        return
    metadata = {
        "key": key, "mode": mode, "bpm": bpm, "seed": seed,
        "song_style": song_style, "effects": effects, "intensity": energy,
        "instruments": instrument_names, "signature": signature,
        "generations": args.generations, "sections": SONG_STRUCTURE,
        "progressions": progressions,
        "melody_form": [{key: info[key] for key in ("section", "local_bar", "melody_family",
                         "phrase_position", "phrase_length", "phrase_role", "phrase_variant")}
                        for info in plan], "results": {},
    }
    tracks = {}
    for label, candidate in [("initial", initial), ("evolved", winner)]:
        total, scores = evaluate(candidate, chords, plan)
        metadata["results"][label] = {
            "total": total, "scores": scores,
            "bars": [dict(bar, drums={name: sorted(hits) for name, hits in bar["drums"].items()})
                     for bar in candidate],
        }
        for level in energies:
            output = OUTPUT_FOLDER / f"{label}_{filename}_{level}.wav"
            print(f"\nRendering {label} {level} track...")
            render_candidate(candidate, chords, plan, bpm, sounds, output, effects, signature, level)
            if label == "evolved":
                tracks[level] = output.name
            print(f"Created {output}")
        print(f"Core composition fitness: {total:.3f}")
    manifest = playback_manifest(tracks, plan, bpm, key, mode)
    metadata["playback"] = manifest
    report = OUTPUT_FOLDER / f"settings_{filename}_{energy}.json"
    report.write_text(json.dumps(metadata, indent=2, default=sorted), encoding="utf-8")
    print(f"\nSaved settings, scores and playback timing to {report}")
    print("Intensity changes the orchestration. Song style controls the underlying groove.")
    print("Paired exports share melody, pauses, key, tempo and sample length.")
    print("Game-side synchronised playback/crossfading must be connected separately.")




if __name__ == "__main__":
    main()
