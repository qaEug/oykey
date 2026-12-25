"""Малює значки трею: python tools/make_icons.py (потрібні cairocffi і pillow)."""
import io
import math
from pathlib import Path

import cairocffi as cairo
from PIL import Image

OUT = Path(__file__).resolve().parent.parent / "oykey/data/icons"

# ── Спільний стиль «Горизонт» (однаковий в usbpeek і oykey), сітка 64×64 ─────
INK, BLUE, YELLOW, WHITE = "0B1F3A", "0057B7", "FFD700", "FFFFFF"
GREEN, SKY, ORANGE, GREY = "35C77B", "7FD0FF", "FF6A3D", "C9CED6"


def tile(size, body, fill, marks, small_marks):
    """body — (x, y, ширина, висота, радіус) предмета; marks — [(колір, товщина, [ламані])].
    До 20 пікселів беремо small_marks: їхні краї лягають рівно на пікселі, тому знак не розмитий."""
    small = size <= 20
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    c = cairo.Context(surf)
    c.scale(size / 64, size / 64)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)

    def color(value):
        c.set_source_rgb(*(int(value[i:i + 2], 16) / 255 for i in (0, 2, 4)))

    def box(x, y, w, h, r):
        c.new_sub_path()
        for cx, cy, a in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0),
                          (x + r, y + h - r, 90), (x + r, y + r, 180)):
            c.arc(cx, cy, r, math.radians(a), math.radians(a + 90))
        c.close_path()

    c.save()
    box(0, 0, 64, 64, 15)
    c.clip()
    for value, y in ((BLUE, 0), (YELLOW, 32)):
        color(value)
        c.rectangle(0, y, 64, 32)
        c.fill()
    c.restore()
    box(*body[small])
    color(fill)
    c.fill_preserve()
    color(INK)
    c.set_line_width(4 if small else 5)
    c.stroke()
    for value, width, lines in (small_marks if small else marks):
        color(value)
        c.set_line_width(width)
        for points in lines:
            c.new_path()
            for x, y in points:
                c.line_to(x, y)
            if len(points) == 1:                # крапка — лінія нульової довжини з круглими кінцями
                c.line_to(points[0][0] + .01, points[0][1])
            c.stroke()
    buf = io.BytesIO()
    surf.write_to_png(buf)
    return Image.open(buf).convert("RGBA")


def save_ico(path, render, sizes):
    images = [render(n) for n in sizes]
    images[-1].save(path, append_images=images[:-1], sizes=[i.size for i in images])


# ── oykey: клавіша. «Ї» і «Y» мають спільну ніжку, крапки «Ї» стають «руками» «Y» ──
KEY = ((9, 7, 46, 50, 11), (10, 6, 44, 52, 10))
ICONS = {
    "uk": (WHITE, [(INK, 8, [[(32, 32), (32, 46)]]), (INK, 9, [[(22, 19)], [(42, 19)]])],
           [(INK, 8, [[(32, 32), (32, 46)]]), (INK, 9.5, [[(20, 16)], [(44, 16)]])]),
    "en": (WHITE, [(INK, 8, [[(32, 32), (32, 46)], [(22, 18), (32, 32), (42, 18)]])],
           [(INK, 8, [[(32, 32), (32, 46)], [(21, 17), (32, 31), (43, 17)]])]),
    "off": (GREY, [(INK, 7, [[(25, 24), (25, 40)], [(39, 24), (39, 40)]])],
            [(INK, 8, [[(24, 24), (24, 40)], [(40, 24), (40, 40)]])]),
}

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for name, (fill, marks, small) in ICONS.items():
        save_ico(OUT / f"{name}.ico", lambda n: tile(n, KEY, fill, marks, small), (16, 20, 24, 32, 40, 48, 64, 256))
