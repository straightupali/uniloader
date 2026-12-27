"""The app icon: a play button dropping into a glowing U.

`python -m uniloader.icon` draws it again into assets/ and chrome_extension/icons/.
"""
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from .paths import APP_DIR, ASSETS

S = 1024  # drawn big, then shrunk = smooth edges
LAVA = ("#FFC93C", "#FF7A1A", "#FF2E63", "#B5179E")


def _shape(draw):
    m = Image.new("L", (S, S), 0)
    draw(ImageDraw.Draw(m))
    return m


def _gradient(colors):
    """The colors from top to bottom."""
    img = Image.new("RGB", (1, len(colors)))
    for y, color in enumerate(colors):
        img.putpixel((0, y), tuple(bytes.fromhex(color[1:])))
    return img.resize((S, S), Image.BILINEAR)


def _tile(d):
    d.rounded_rectangle([0, 0, S - 1, S - 1], radius=240, fill=255)


def make_icon(size=256):
    small = size <= 32  # tiny sizes: thicker shapes, no glow
    img = _gradient(("#1D1424", "#09080E"))
    lava, white = _gradient(LAVA), Image.new("RGB", (S, S), "white")
    mid, half, w = S // 2, 292 if small else 272, 168 if small else 152  # U: distance to each arm, thickness
    top, bottom, drop, r = 250 if small else 310, 910 if small else 866, 460 if small else 484, 40

    def u(d):
        out, x = half + w // 2, half - w // 2
        d.rounded_rectangle([mid - out, -S, mid + out, bottom], radius=out, fill=255)
        d.rounded_rectangle([mid - x + 1, -S, mid + x - 1, bottom - w], radius=x, fill=0)
        d.rectangle([0, 0, S, top], fill=0)
        for cx in (mid - half, mid + half):
            d.ellipse([cx - w // 2, top - w // 2, cx + w // 2, top + w // 2], fill=255)

    def play(d):  # points down: also a download arrow
        a, b = 134 if small else 114, 98 if small else 84
        pts = [(mid - a, drop - b), (mid + a, drop - b), (mid, drop + b)]
        d.polygon(pts, fill=255)
        d.line(pts + pts[:2], fill=255, width=2 * r)
        for x, y in pts:
            d.ellipse([x - r, y - r, x + r, y + r], fill=255)

    def trail(d):
        d.polygon([(mid - 26, 0), (mid + 26, 0), (mid + 140, drop - 90), (mid - 140, drop - 90)], fill=255)

    def put(paint, mask, strength=1.0, blur=0):
        if blur:
            mask = mask.filter(ImageFilter.GaussianBlur(blur))
        img.paste(paint, (0, 0), mask.point(lambda v: int(v * strength)))

    u, play = _shape(u), _shape(play)
    fade = Image.new("L", (S, S), 255)
    fade.paste(Image.linear_gradient("L").resize((S, drop - 90)))
    trail = ImageChops.multiply(_shape(trail), fade)
    if not small:
        put(lava, u, 0.55, blur=75)
        put(_gradient(("#FFB52E", "#FFB52E")), trail, 0.6, blur=34)
    put(white, trail, 0.55, blur=0 if small else 10)
    put(lava, u)
    if not small:
        put(_gradient(("#FFC896", "#FFC896")), play, 0.75, blur=36)
    put(white, play)
    inner = Image.new("L", (S, S), 0)
    inner.paste(_shape(_tile).resize((S - 16, S - 16)), (8, 8))
    put(_gradient(("#FFFFFF", "#30323F")), ImageChops.subtract(_shape(_tile), inner), 0.35)  # thin light edge
    img.putalpha(_shape(_tile))
    return img.resize((size, size), Image.LANCZOS)


def icon_image(size=64):
    try:
        if size <= 32:
            img = Image.open(ASSETS / "Uniloader.ico")
            img.size = (32, 32)  # the version drawn for small sizes
        else:
            img = Image.open(ASSETS / "icon.png")
        return img.convert("RGBA").resize((size, size), Image.LANCZOS)
    except Exception:
        return make_icon(size)


if __name__ == "__main__":
    sizes = {n: make_icon(n) for n in (16, 20, 24, 32, 40, 48, 64, 128, 256)}
    sizes[256].save(ASSETS / "icon.png")
    sizes[256].save(ASSETS / "Uniloader.ico", sizes=[(n, n) for n in sizes], append_images=list(sizes.values()))
    for n in (16, 32, 48, 128):
        sizes[n].save(APP_DIR / "chrome_extension" / "icons" / f"icon{n}.png")
