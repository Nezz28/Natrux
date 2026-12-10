"""Icônes dessinées par Natrux pour ce que Natro n'a pas en image (miel, Royal Jelly, ruche…)."""
import math
from PIL import Image, ImageDraw, ImageFilter

S = 256


def _drop(d, cx, top, w, h, fill, outline, ow):
    """Goutte : pointe en haut, ventre rond en bas."""
    r = w / 2
    cy = top + h - r
    pts = []
    for i in range(0, 181):
        a = math.radians(i)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))       # demi-cercle du bas
    # flancs vers la pointe (courbes)
    left, right = [], []
    for i in range(0, 41):
        t = i / 40
        y = cy - t * (h - r)
        k = math.sin((1 - t) * math.pi / 2) ** 0.9
        right.append((cx + r * k, y))
        left.append((cx - r * k, y))
    poly = pts + left + right[::-1]
    d.polygon(poly, fill=fill, outline=outline, width=ow)
    return cx, cy, r


def honey():
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx, cy, r = _drop(d, 128, 18, 170, 222, (250, 176, 20, 255), (122, 70, 0, 255), 10)
    d.ellipse([cx - r * 0.55, cy - r * 0.25, cx - r * 0.15, cy + r * 0.35], fill=(255, 226, 140, 255))
    d.ellipse([cx - r * 0.42, cy - r * 0.62, cx - r * 0.22, cy - r * 0.38], fill=(255, 240, 190, 255))
    return img


def royal_jelly():
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # gelée violette (blob)
    d.rounded_rectangle([34, 92, 222, 236], radius=60, fill=(186, 72, 210, 255), outline=(92, 24, 112, 255), width=10)
    d.ellipse([62, 118, 120, 162], fill=(232, 160, 246, 255))
    d.ellipse([76, 172, 96, 192], fill=(232, 160, 246, 255))
    # couronne dorée
    crown = [(70, 100), (78, 30), (108, 66), (128, 22), (148, 66), (178, 30), (186, 100)]
    d.polygon(crown, fill=(250, 204, 21, 255), outline=(133, 92, 0, 255), width=8)
    for x, y in ((78, 30), (128, 22), (178, 30)):
        d.ellipse([x - 11, y - 11, x + 11, y + 11], fill=(250, 204, 21, 255), outline=(133, 92, 0, 255), width=5)
    return img


def hive():
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    r = 46
    h = r * math.sqrt(3) / 2
    centers = [(128, 128), (128, 128 - 2 * h), (128, 128 + 2 * h),
               (128 - 1.5 * r, 128 - h), (128 + 1.5 * r, 128 - h),
               (128 - 1.5 * r, 128 + h), (128 + 1.5 * r, 128 + h)]
    for i, (x, y) in enumerate(centers):
        pts = [(x + (r - 4) * math.cos(math.radians(60 * k)), y + (r - 4) * math.sin(math.radians(60 * k)))
               for k in range(6)]
        fill = (250, 176, 20, 255) if i % 2 == 0 else (226, 146, 8, 255)
        d.polygon(pts, fill=fill, outline=(122, 70, 0, 255), width=8)
    return img


def gear():
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = 128
    pts = []
    for k in range(16):
        a = math.radians(k * 22.5 - 11.25)
        rr = 112 if k % 2 == 0 else 84
        for da in (-8, 8):
            b = a + math.radians(da)
            pts.append((c + rr * math.cos(b), c + rr * math.sin(b)))
    d.polygon(pts, fill=(100, 116, 139, 255), outline=(51, 65, 85, 255), width=8)
    d.ellipse([c - 38, c - 38, c + 38, c + 38], fill=(0, 0, 0, 0), outline=(51, 65, 85, 255), width=10)
    # trou transparent
    mask = Image.new("L", (S, S), 255)
    ImageDraw.Draw(mask).ellipse([c - 33, c - 33, c + 33, c + 33], fill=0)
    img.putalpha(Image.composite(img.getchannel("A"), Image.new("L", (S, S), 0), mask))
    return img


def honeystorm():
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    big = honey().resize((150, 150), Image.LANCZOS)
    for (x, y) in ((8, 96), (106, 0), (110, 106)):
        img.alpha_composite(big.resize((128, 128), Image.LANCZOS) if (x, y) != (106, 0) else big.resize((140, 140), Image.LANCZOS), (x, y))
    return img


def honey_dispenser():
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([40, 120, 216, 240], radius=26, fill=(250, 204, 21, 255), outline=(122, 70, 0, 255), width=10)
    d.rounded_rectangle([96, 150, 160, 186], radius=12, fill=(122, 70, 0, 255))
    small = honey().resize((150, 150), Image.LANCZOS)
    img.alpha_composite(small, (53, 0))
    return img


def royal_jelly_dispenser():
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([40, 140, 216, 240], radius=26, fill=(186, 72, 210, 255), outline=(92, 24, 112, 255), width=10)
    d.rounded_rectangle([96, 168, 160, 200], radius=12, fill=(92, 24, 112, 255))
    small = royal_jelly().resize((160, 160), Image.LANCZOS)
    img.alpha_composite(small, (48, 0))
    return img




OUT = (51, 65, 85, 255)


def _canvas():
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def bag():
    img, d = _canvas()
    d.rounded_rectangle([86, 20, 170, 80], radius=30, outline=(122, 70, 0, 255), width=16)
    d.rounded_rectangle([34, 58, 222, 238], radius=46, fill=(250, 176, 20, 255), outline=(122, 70, 0, 255), width=10)
    d.rounded_rectangle([78, 120, 178, 196], radius=20, fill=(226, 146, 8, 255), outline=(122, 70, 0, 255), width=8)
    d.ellipse([60, 84, 92, 104], fill=(255, 226, 140, 255))
    return img


def keyboard():
    img, d = _canvas()
    d.rounded_rectangle([14, 62, 242, 198], radius=26, fill=(226, 232, 240, 255), outline=OUT, width=10)
    for row, y in enumerate((84, 118)):
        for i in range(6):
            x = 34 + i * 33 + (8 if row else 0)
            d.rounded_rectangle([x, y, x + 24, y + 24], radius=6, fill=(100, 116, 139, 255))
    d.rounded_rectangle([70, 154, 186, 176], radius=8, fill=(100, 116, 139, 255))
    return img


def palette():
    img, d = _canvas()
    d.ellipse([18, 30, 238, 226], fill=(253, 230, 190, 255), outline=(133, 92, 0, 255), width=10)
    d.ellipse([140, 150, 188, 198], fill=(0, 0, 0, 0))
    m = Image.new("L", (S, S), 255)
    ImageDraw.Draw(m).ellipse([146, 156, 182, 192], fill=0)
    img.putalpha(Image.composite(img.getchannel("A"), Image.new("L", (S, S), 0), m))
    d = ImageDraw.Draw(img)
    for (x, y), c in zip(((70, 70), (126, 58), (182, 82), (60, 132)),
                         ((239, 68, 68), (250, 204, 21), (59, 130, 246), (34, 197, 94))):
        d.ellipse([x - 22, y - 22, x + 22, y + 22], fill=c + (255,), outline=OUT, width=5)
    return img


def monitor():
    img, d = _canvas()
    d.rounded_rectangle([16, 34, 240, 184], radius=20, fill=(51, 65, 85, 255))
    d.rounded_rectangle([32, 50, 224, 168], radius=10, fill=(125, 211, 252, 255))
    d.polygon([(44, 168), (104, 104), (140, 140), (168, 112), (212, 168)], fill=(34, 197, 94, 255))
    d.ellipse([170, 62, 202, 94], fill=(250, 204, 21, 255))
    d.rectangle([110, 184, 146, 214], fill=(51, 65, 85, 255))
    d.rounded_rectangle([70, 210, 186, 230], radius=8, fill=(51, 65, 85, 255))
    return img


def path():
    img, d = _canvas()
    pts = [(40, 220), (90, 160), (60, 110), (130, 70), (200, 40)]
    d.line(pts, fill=(250, 176, 20, 255), width=26, joint="curve")
    for x, y in pts[1:-1]:
        d.ellipse([x - 13, y - 13, x + 13, y + 13], fill=(250, 176, 20, 255))
    d.ellipse([18, 198, 62, 242], fill=(34, 197, 94, 255), outline=OUT, width=6)
    d.polygon([(200, 12), (230, 46), (200, 80), (170, 46)], fill=(239, 68, 68, 255), outline=OUT, width=6)
    return img


def log():
    img, d = _canvas()
    d.rounded_rectangle([40, 16, 216, 240], radius=22, fill=(248, 250, 252, 255), outline=OUT, width=10)
    for i, y in enumerate((60, 100, 140, 180)):
        d.ellipse([66, y - 9, 84, y + 9], fill=(59, 130, 246, 255))
        d.rounded_rectangle([96, y - 7, 190 - (i % 2) * 30, y + 7], radius=7, fill=(148, 163, 184, 255))
    return img


def memory():
    img, d = _canvas()
    d.rounded_rectangle([20, 50, 140, 220], radius=18, fill=(124, 58, 237, 255), outline=(76, 29, 149, 255), width=10)
    d.text((80, 135), "?", fill=(255, 255, 255, 255), anchor="mm", font=_font(90))
    d.rounded_rectangle([116, 30, 236, 200], radius=18, fill=(248, 250, 252, 255), outline=(76, 29, 149, 255), width=10)
    small = honey().resize((80, 80), Image.LANCZOS)
    img.alpha_composite(small, (136, 74))
    return img


def hotbar():
    img, d = _canvas()
    for i in range(3):
        x = 14 + i * 80
        d.rounded_rectangle([x, 78, x + 68, 178], radius=14, fill=(226, 232, 240, 255), outline=OUT, width=8)
        d.text((x + 34, 128), str(i + 1), fill=OUT, anchor="mm", font=_font(56))
    return img


def _font(size):
    import os
    from PIL import ImageFont
    try:
        return ImageFont.truetype(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                               "ui", "fonts", "Geist-Bold.ttf"), size)
    except OSError:
        return ImageFont.load_default()


def app_logo():
    import os
    try:
        return Image.open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                       "ui", "icon.png")).convert("RGBA")
    except OSError:
        return hive()


DRAWN = {
    "honey": honey, "Honey": honey, "Honey Dispenser": honey_dispenser, "Honeystorm": honeystorm,
    "Royal Jelly": royal_jelly, "Royal Jelly Dispenser": royal_jelly_dispenser,
    "page:hive": hive, "page:settings": gear, "Hive": hive, "Settings": gear, "General": gear,
    "bag": bag, "Bag": bag, "Keys": keyboard, "Appearance": palette, "Background": monitor,
    "Screen": monitor, "Paths": path, "Log": log, "Memory Match": memory, "Hotbar": hotbar, "app": app_logo,
}
