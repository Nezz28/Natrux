"""Sort les images de Natro (nm_image_assets/*/bitmaps.ahk, en base64) en fichiers PNG
dans natro/images/<groupe>/<nom>.png, pour les modèles de détection de Natrux.
Usage : python3 tools/extract_natro_images.py <dossier NatroMacro>"""
import base64
import zipfile
import os
import re
import sys

src = sys.argv[1]
dst = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "natro", "images", "natro")
# bitmaps["nom"] := … et bitmaps["groupe"]["nom"] := …  (le second nom devient groupe__nom)
pat = re.compile(r'(\w+)((?:\[(?:"[^"]+"|\d+)\])+)\s*:=\s*Gdip_BitmapFromBase64\("([^"]+)"\)')
n = 0
SKIP = {"webhook_gui", "perfstats", "mutator", "mutatorgui", "Styles"}   # interface de Natro
assets = os.path.join(src, "nm_image_assets")
for group in sorted(os.listdir(assets)):
    if group in SKIP:
        continue
    gdir = os.path.join(assets, group)
    if not os.path.isdir(gdir):
        continue
    text = ""
    for fname in sorted(os.listdir(gdir)):                 # bitmaps.ahk, blendershrine_bitmaps.ahk…
        if fname.endswith(".ahk"):
            text += open(os.path.join(gdir, fname), encoding="utf-8", errors="ignore").read() + "\n"
    for m, keys, b64 in pat.findall(text):
        parts = [k.strip('"') for k in re.findall(r'\[("[^"]+"|\d+)\]', keys)]
        name = "__".join(parts if m == "bitmaps" else [m] + parts)
        os.makedirs(os.path.join(dst, group), exist_ok=True)
        with open(os.path.join(dst, group, name + ".png"), "wb") as out:
            out.write(base64.b64decode(b64))
        n += 1
# et les images rangées en fichiers (nm_image_assets/*.png, sous-dossiers compris)
import shutil
for root, dirs, files in os.walk(assets):
    dirs[:] = [d for d in dirs if d not in SKIP]
    for name in files:
        if name.lower().endswith(".png"):
            rel = os.path.relpath(root, assets)
            out = os.path.join(dst, "files", "" if rel == "." else rel)
            os.makedirs(out, exist_ok=True)
            shutil.copy(os.path.join(root, name), os.path.join(out, name.lower()))
            n += 1
# un seul fichier natro/images/natro.zip (lu directement par core/vision.py)
zpath = dst + ".zip"
with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
    for root, _dirs, files in os.walk(dst):
        for name in files:
            full = os.path.join(root, name)
            z.write(full, os.path.relpath(full, dst))
shutil.rmtree(dst)
print(n, "images ->", zpath)
