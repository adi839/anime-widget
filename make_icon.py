"""Generates icon.png / icon.ico for the widget (requires Pillow).

The icon: a Windows 11 style squircle with a blue -> violet -> pink gradient, a rounded
white play button and a small sakura blossom. The smallest sizes (16-24 px) drop the
blossom and use a bigger play button so they stay readable.
"""
import math

from PIL import Image, ImageChops, ImageDraw, ImageFilter

MASTER = 1024                                     # drawn at this size, then scaled down
ICO_SIZES = (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)
SMALL = 24                                        # sizes up to this use the simple version


def _lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(len(a)))


def _squircle_mask(s, n=4.6):
    """Superellipse |x|^n + |y|^n <= 1."""
    m = Image.new("L", (s, s), 0)
    d = ImageDraw.Draw(m)
    r, c = s / 2, s / 2 - 0.5
    for y in range(s):
        dy = abs(y - c) / r
        if dy < 1:
            w = r * (1 - dy ** n) ** (1 / n)
            d.line([(c - w, y), (c + w, y)], fill=255)
    return m


def _gradient(s, stops, angle_deg):
    """Linear gradient through (position, colour) stops; 0 deg = left -> right."""
    a = math.radians(angle_deg)
    dx, dy = math.cos(a), math.sin(a)
    proj = [x * dx + y * dy for x in (0, 1) for y in (0, 1)]
    lo, hi = min(proj), max(proj)

    def colour(t):
        for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
            if t <= t1:
                return _lerp(c0, c1, 0 if t1 == t0 else max(0.0, (t - t0) / (t1 - t0)))
        return stops[-1][1]

    n = 256                                       # smooth enough once scaled up
    small = Image.new("RGB", (n, n))
    px = small.load()
    for y in range(n):
        for x in range(n):
            px[x, y] = colour(((x + 0.5) / n * dx + (y + 0.5) / n * dy - lo) / (hi - lo))
    return small.resize((s, s), Image.BICUBIC)


def _rounded_triangle_mask(s, pts, radius):
    """Triangle with round corners, the same outer size as pts."""
    (ax, ay), (bx, by), (cx, cy) = pts
    la, lb, lc = math.dist(pts[1], pts[2]), math.dist(pts[0], pts[2]), math.dist(pts[0], pts[1])
    per = la + lb + lc
    ix, iy = (la * ax + lb * bx + lc * cx) / per, (la * ay + lb * by + lc * cy) / per
    rho = abs((bx - ax) * (cy - ay) - (cx - ax) * (by - ay)) / per      # inradius
    k = (rho - radius) / rho
    inner = [(ix + (x - ix) * k, iy + (y - iy) * k) for x, y in pts]
    m = Image.new("L", (s, s), 0)
    d = ImageDraw.Draw(m)
    d.polygon(inner, fill=255)
    for i in range(3):
        d.line([inner[i], inner[(i + 1) % 3]], fill=255, width=int(radius * 2))
    for x, y in inner:
        d.ellipse((x - radius, y - radius, x + radius, y + radius), fill=255)
    return m


def _petal_mask(s, cx, cy, length, width, angle):
    """One sakura petal (an oval with a notch at the tip), its base at (cx, cy)."""
    pw = Image.new("L", (int(width * 2) + 4, int(length) + 4), 0)
    pd = ImageDraw.Draw(pw)
    w, h = pw.size
    pd.ellipse((w / 2 - width / 2, 2, w / 2 + width / 2, h - 2), fill=255)
    notch = width * 0.26
    pd.polygon([(w / 2 - notch, 0), (w / 2 + notch, 0), (w / 2, length * 0.17)], fill=0)
    canvas = Image.new("L", (s, s), 0)
    canvas.paste(pw, (int(cx - w / 2), int(cy - h + 2 + length * 0.08)))
    return canvas.rotate(-angle, resample=Image.BICUBIC, center=(cx, cy))


def _solid(s, rgb, alpha):
    return Image.merge("RGBA", (*(Image.new("L", (s, s), v) for v in rgb), alpha))


def draw_master(detail=True):
    S = MASTER
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))

    mask = _squircle_mask(S)
    bg = _gradient(S, [(0.0, (72, 120, 255)), (0.52, (135, 84, 245)), (1.0, (255, 92, 160))], 52)
    img.paste(bg, (0, 0), mask)

    # soft light in the top-left corner
    glow = Image.new("L", (S, S), 0)
    ImageDraw.Draw(glow).ellipse((-S * 0.25, -S * 0.35, S * 0.75, S * 0.55), fill=70)
    glow = ImageChops.multiply(glow.filter(ImageFilter.GaussianBlur(S * 0.12)), mask)
    img = Image.alpha_composite(img, _solid(S, (255, 255, 255), glow))

    # play button, nudged right so it looks optically centred, with a soft shadow
    cx, cy = S * 0.485, S * 0.53
    r = S * (0.30 if detail else 0.34)
    tri = [(cx - r * 0.62, cy - r * 0.95), (cx - r * 0.62, cy + r * 0.95), (cx + r, cy)]
    tri_mask = _rounded_triangle_mask(S, tri, S * 0.06)
    shadow = ImageChops.offset(tri_mask.filter(ImageFilter.GaussianBlur(S * 0.022)), 0, int(S * 0.02))
    img = Image.alpha_composite(img, _solid(S, (40, 10, 90), shadow.point(lambda v: int(v * 0.38))))
    img = Image.alpha_composite(img, _solid(S, (255, 255, 255), tri_mask))

    if detail:                                    # sakura blossom, top-right
        fx, fy = S * 0.745, S * 0.255
        length, width = S * 0.125, S * 0.105
        petals = Image.new("L", (S, S), 0)
        for k in range(5):
            petals = ImageChops.lighter(petals, _petal_mask(S, fx, fy, length, width, k * 72))
        rim = petals.filter(ImageFilter.MaxFilter(2 * int(S * 0.012) + 1)).filter(ImageFilter.GaussianBlur(1.2))
        img = Image.alpha_composite(img, _solid(S, (255, 255, 255), rim))
        centre = Image.new("L", (S, S), 0)
        ImageDraw.Draw(centre).ellipse((fx - length * 0.55, fy - length * 0.55,
                                        fx + length * 0.55, fy + length * 0.55), fill=255)
        colour = Image.composite(Image.new("RGBA", (S, S), (255, 120, 172, 255)),
                                 Image.new("RGBA", (S, S), (255, 196, 222, 255)),
                                 centre.filter(ImageFilter.GaussianBlur(S * 0.02)))
        colour.putalpha(petals)
        img = Image.alpha_composite(img, colour)
        dot = S * 0.022
        ImageDraw.Draw(img).ellipse((fx - dot, fy - dot, fx + dot, fy + dot), fill=(255, 236, 140, 255))
    return img


def draw_icon(size=256, detail=None):
    if detail is None:
        detail = size > SMALL
    return draw_master(detail).resize((size, size), Image.LANCZOS)


def save_icons(png_path=None, ico_path=None):
    full, simple = draw_master(True), draw_master(False)
    frames = [(simple if s <= SMALL else full).resize((s, s), Image.LANCZOS) for s in ICO_SIZES]
    if png_path:
        frames[-1].save(png_path)
    if ico_path:
        frames[-1].save(ico_path, sizes=[(s, s) for s in ICO_SIZES], append_images=frames[:-1])


if __name__ == "__main__":
    save_icons("icon.png", "icon.ico")
    print("icon.png + icon.ico generated")
