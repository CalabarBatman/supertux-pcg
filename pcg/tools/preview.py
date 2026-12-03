"""
Draw a level to a PNG without opening the game.

    python -m pcg.tools.preview path/to/level.stl [--scale 0.5] [--strip 120]

Long levels are cut into strips stacked top to bottom so the picture stays
readable. Works on official levels too, which makes side-by-side comparisons
for the report easy. Parallax is drawn flat, so the sky is an approximation.
"""
import argparse
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw

from pcg.settings import GAME_DATA, TILE_SIZE as T
from pcg.supertux import sexpr
from pcg.supertux.themes import SPRITES
from pcg.supertux.tiles import decode_tiles, load_tileset

MARKERS = {"spawnpoint", "sequencetrigger", "secretarea", "scripttrigger"}
DEFAULT_SKY = (120, 170, 230, 255)
STRIP_GAP = 8


# ── Image loading (cached) ───────────────────────────────────────────────────
@lru_cache(maxsize=None)
def _image(rel):
    path = GAME_DATA / rel.lstrip("/")
    if not rel or not path.is_file():
        return None
    return Image.open(path).convert("RGBA")


@lru_cache(maxsize=None)
def _tile_image(tid):
    tile = load_tileset().get(tid)
    sheet = _image("images/" + tile.image) if tile else None
    if sheet is None:
        return None
    x, y, w, h = tile.rect
    return sheet.crop((x, y, x + w, y + h))


@lru_cache(maxsize=None)
def _sprite(rel):
    """(first frame, hitbox offset) of a .sprite file, or of a plain image."""
    rel = rel.lstrip("/")
    if not rel.endswith(".sprite"):
        return _image(rel), (0, 0)
    path = GAME_DATA / rel
    if not path.exists():
        return None, (0, 0)
    for action in sexpr.children(sexpr.parse_file(path), "action"):
        images = sexpr.get(action, "images")
        if images and len(images) > 1 and isinstance(images[1], str):
            hitbox = sexpr.numbers(action, "hitbox", 2) or [0, 0]
            frame = _image(str(Path(rel).parent / images[1].strip('"')))
            return frame, (int(hitbox[0]), int(hitbox[1]))
    return None, (0, 0)


def _tint(img, color):
    if not color or all(abs(c - 1) < 1e-3 for c in color[:3]):
        return img
    r, g, b, a = img.split()
    bands = [band.point(lambda v, f=f: int(v * f)) for band, f in zip((r, g, b), color)]
    return Image.merge("RGBA", (*bands, a))


# ── Drawing ──────────────────────────────────────────────────────────────────
def _draw_gradient(canvas, sector):
    grads = sexpr.children(sector, "gradient")
    if not grads:
        return
    top = sexpr.numbers(grads[0], "top_color", 3) or [0.5, 0.7, 1]
    bottom = sexpr.numbers(grads[0], "bottom_color", 3) or [1, 1, 1]
    draw = ImageDraw.Draw(canvas)
    w, h = canvas.size
    for y in range(h):
        f = y / max(1, h - 1)
        draw.line([(0, y), (w, y)], fill=tuple(int(255 * (top[i] + (bottom[i] - top[i]) * f))
                                               for i in range(3)))


def _repeat_across(canvas, img, y):
    for x in range(0, canvas.size[0], img.size[0]):
        canvas.alpha_composite(img, (x, y))


def _draw_backgrounds(canvas, sector):
    w, h = canvas.size
    layers = sorted(sexpr.children(sector, "background"),
                    key=lambda b: sexpr.value(b, "z-pos", -200, float))
    for bg in layers:
        color = sexpr.numbers(bg, "color", 3)
        img = _image(sexpr.value(bg, "image", ""))
        if img is None:
            continue
        img = _tint(img, color)
        y = h - img.size[1] if sexpr.value(bg, "alignment") == "bottom" else max(0, (h - img.size[1]) // 2)
        _repeat_across(canvas, img, max(0, y))
        below = _image(sexpr.value(bg, "image-bottom", "") or "")
        if below is not None and y + img.size[1] < h:
            below = _tint(below, color)
            for yy in range(y + img.size[1], h, below.size[1]):
                _repeat_across(canvas, below, yy)


def _draw_tilemap(canvas, width, tiles):
    for i, tid in enumerate(tiles):
        if tid:
            img = _tile_image(tid)
            if img is not None:
                canvas.alpha_composite(img, ((i % width) * T, (i // width) * T))


def _draw_object(canvas, obj):
    name = obj[0]
    if name in MARKERS:
        return
    rel = sexpr.value(obj, "sprite") if name == "decal" else SPRITES.get(name)
    if not rel:
        return
    img, (ox, oy) = _sprite(rel)
    if img is not None:
        x, y = sexpr.value(obj, "x", 0, float), sexpr.value(obj, "y", 0, float)
        canvas.alpha_composite(img, (int(x - ox), int(y - oy)))


def _draw_markers(canvas, objects):
    draw = ImageDraw.Draw(canvas)
    h = canvas.size[1]
    for o in objects:
        x, y = sexpr.value(o, "x", 0, float), sexpr.value(o, "y", 0, float)
        if o[0] == "spawnpoint":
            draw.rectangle([x, y, x + 32, y + 64], outline=(0, 255, 0, 255), width=4)
        elif o[0] == "sequencetrigger":
            draw.line([(x, 0), (x, h)], fill=(255, 60, 60, 255), width=4)


def _strips(canvas, strip_tiles):
    w, h = canvas.size
    span = strip_tiles * T
    count = (w + span - 1) // span
    out = Image.new("RGBA", (min(w, span), h * count + STRIP_GAP * (count - 1)), (40, 40, 40, 255))
    for i in range(count):
        out.paste(canvas.crop((i * span, 0, min(w, (i + 1) * span), h)), (0, i * (h + STRIP_GAP)))
    return out


def render(level_path, out_path=None, scale=0.5, strip=120):
    """Draw the first sector of a level; returns the PNG path."""
    sector = sexpr.children(sexpr.parse_file(level_path), "sector")[0]
    tilemaps = []
    for tm in sexpr.children(sector, "tilemap"):
        tilemaps.append((sexpr.value(tm, "z-pos", 0, float), sexpr.value(tm, "width", 0, int),
                         sexpr.value(tm, "height", 0, int), decode_tiles(sexpr.get(tm, "tiles")[1:])))
    W = max(t[1] for t in tilemaps)
    H = max(t[2] for t in tilemaps)
    canvas = Image.new("RGBA", (W * T, H * T), DEFAULT_SKY)

    _draw_gradient(canvas, sector)
    _draw_backgrounds(canvas, sector)

    objects = [o for o in sector[1:] if isinstance(o, list) and o and sexpr.get(o, "x")]
    behind = [o for o in objects if o[0] == "decal" and sexpr.value(o, "z-pos", 0, float) < 0]
    front = [o for o in objects if o not in behind]
    for z, width, _, tiles in sorted(tilemaps, key=lambda t: t[0]):
        if z >= 0:                       # decals behind the ground go in first
            for o in behind:
                _draw_object(canvas, o)
            behind = []
        _draw_tilemap(canvas, width, tiles)
    for o in behind + front:
        _draw_object(canvas, o)

    ambient = sexpr.get(sector, "ambient-light")
    if ambient:
        canvas = _tint(canvas, sexpr.numbers(ambient, "color", 3))
    _draw_markers(canvas, objects)

    out = _strips(canvas, strip)
    out = out.resize((int(out.size[0] * scale), int(out.size[1] * scale)), Image.LANCZOS)
    out_path = Path(out_path or Path(level_path).with_suffix(".png"))
    out.convert("RGB").save(out_path)
    return out_path


def main():
    ap = argparse.ArgumentParser(prog="python -m pcg.tools.preview")
    ap.add_argument("level")
    ap.add_argument("--out")
    ap.add_argument("--scale", type=float, default=0.5)
    ap.add_argument("--strip", type=int, default=120, help="tiles per row")
    a = ap.parse_args()
    print(render(a.level, a.out, a.scale, a.strip))


if __name__ == "__main__":
    main()
