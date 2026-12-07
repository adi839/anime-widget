"""Generates icon.png / icon.ico for the widget (requires Pillow)."""
from PIL import Image, ImageDraw


def draw_icon(size=256):
    s = size * 4
    grad = Image.new("RGBA", (s, s))
    d = ImageDraw.Draw(grad)
    top, bot = (61, 180, 242), (123, 97, 255)
    for y in range(s):
        t = y / (s - 1)
        d.line([(0, y), (s, y)], fill=tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)) + (255,))
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, s - 1, s - 1), radius=int(s * 0.22), fill=255)
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    img.paste(grad, (0, 0), mask)
    d = ImageDraw.Draw(img)
    cx, cy, r = s * 0.52, s * 0.54, s * 0.25
    d.polygon([(cx - r * 0.8, cy - r), (cx - r * 0.8, cy + r), (cx + r, cy)], fill=(255, 255, 255, 255))
    d.ellipse((s * 0.66, s * 0.10, s * 0.90, s * 0.34), fill=(255, 169, 77, 255),
              outline=(255, 255, 255, 255), width=int(s * 0.03))
    return img.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    icon = draw_icon(256)
    icon.save("icon.png")
    icon.save("icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("icon.png + icon.ico generated")
