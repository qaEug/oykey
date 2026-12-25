"""Малює значки трею: python tools/make_icons.py (потрібні cairocffi і pillow)."""
import io
from pathlib import Path

import cairocffi as cairo
from PIL import Image

OUT = Path(__file__).resolve().parent.parent / "oykey/data/icons"
INK, YELLOW, WHITE, BLUE, GREY = (.043, .122, .227), (1, .843, 0), (1, 1, 1), (0, .341, .718), (.62, .69, .78)


def draw(size, fill, ink, text):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    c = cairo.Context(s)
    c.scale(size / 16, size / 16)

    def key(x, y, w, h, r, color):
        c.new_sub_path()
        for cx, cy, a in ((x + w - r, y + r, -1.5708), (x + w - r, y + h - r, 0),
                          (x + r, y + h - r, 1.5708), (x + r, y + r, 3.1416)):
            c.arc(cx, cy, r, a, a + 1.5708)
        c.close_path()
        c.set_source_rgb(*color)
        c.fill()
    key(0, 0, 16, 16, 3.5, INK)
    key(1, 1, 14, 12.5, 2.6, fill)
    c.set_source_rgb(*ink)
    if text:
        c.select_font_face("Open Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        c.set_font_size(9.5)
        x, y, w, h, *_ = c.text_extents(text)
        c.move_to(8 - w / 2 - x, 7.25 - h / 2 - y)
        c.show_text(text)
    else:
        for x in (4.6, 9.2):
            c.rectangle(x, 3.7, 2.2, 7)
        c.fill()
    buf = io.BytesIO()
    s.write_to_png(buf)
    return Image.open(buf).convert("RGBA")


OUT.mkdir(exist_ok=True)
for name, *args in (("uk", YELLOW, INK, "Ук"), ("en", WHITE, BLUE, "En"), ("off", GREY, INK, "")):
    images = [draw(n, *args) for n in (16, 20, 24, 32, 40, 48, 64)]
    images[-1].save(OUT / f"{name}.ico", append_images=images[:-1], sizes=[i.size for i in images])
