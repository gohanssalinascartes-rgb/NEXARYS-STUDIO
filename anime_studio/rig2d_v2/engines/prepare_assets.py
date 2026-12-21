import json
import shutil
import hashlib
from pathlib import Path
from PIL import Image
import cv2
import numpy as np

root = Path("anime_studio/rig2d_v2")
char = root / "characters/Elytra"
source = Path("assets/characters/Elytra")

report = {
    "character": "Elytra",
    "video_generated": False,
    "references": [],
    "parts": [],
    "warnings": []
}

extensions = {".png", ".webp", ".jpg", ".jpeg"}

for p in source.rglob("*"):
    if not p.is_file() or p.suffix.lower() not in extensions:
        continue
    try:
        with Image.open(p) as im:
            report["references"].append({
                "path": str(p),
                "width": im.width,
                "height": im.height,
                "mode": im.mode,
                "sha256": hashlib.sha256(p.read_bytes()).hexdigest()
            })
    except Exception as e:
        report["warnings"].append(str(e))

print("[2/10] RECUPERACION DE REFERENCIAS")

candidates = [
    source / "sprites_hd/front.png",
    source / "sprites/front.png",
    source / "references/front.png",
    source / "elytra_reference.png"
]

reference = next((p for p in candidates if p.exists()), None)

if reference:
    im = Image.open(reference).convert("RGBA")
    im.save(char / "references/front.png")
    report["selected_reference"] = str(reference)
else:
    report["warnings"].append("No se encontro referencia frontal")

print("[3/10] PREPARACION DE PIEZAS Y CAPAS")

parts = {
    "head": "head",
    "neck": "neck",
    "torso": "chest",
    "pelvis": "pelvis",
    "hair_front": "head",
    "hair_back": "hair_back",
    "mouth": "jaw",
    "eye_left": "eye_L",
    "eye_right": "eye_R",
    "brow_left": "head",
    "brow_right": "head",
    "skirt_front": "skirt_front",
    "skirt_back": "skirt_back",
    "accessory": "chest"
}

for side, suffix in [("left","L"),("right","R")]:
    for part in ["upper_arm","forearm","hand","thigh","shin","foot"]:
        parts[part+"_"+side] = part+"_"+suffix

    parts["hair_"+side] = "hair_"+suffix
    parts["sleeve_"+side] = "upper_arm_"+suffix

existing = Path("anime_studio/rig2d/characters/Elytra/parts")
manifest = []

for name, bone in parts.items():
    dst = char / "parts" / (name+".png")
    src = existing / (name+".png")

    if src.exists() and not dst.exists():
        shutil.copy2(src, dst)

    available = dst.exists()

    if available:
        im = Image.open(dst).convert("RGBA")
        arr = np.array(im)
        alpha = arr[:,:,3]

        count, labels, stats, centers = cv2.connectedComponentsWithStats(
            (alpha > 16).astype(np.uint8), 8
        )

        for i in range(1, count):
            if stats[i, cv2.CC_STAT_AREA] < 8:
                arr[labels == i, 3] = 0

        Image.fromarray(arr).save(dst)

    manifest.append({
        "name": name,
        "bone": bone,
        "file": "parts/"+name+".png",
        "available": available
    })

report["parts"] = manifest
report["parts_available"] = sum(p["available"] for p in manifest)
report["parts_required"] = len(manifest)

(char/"manifest.json").write_text(
    json.dumps(manifest, indent=2), encoding="utf-8"
)

(root/"reports/assets.json").write_text(
    json.dumps(report, indent=2), encoding="utf-8"
)

print("Referencias:", len(report["references"]))
print("Piezas disponibles:", report["parts_available"])
print("Piezas necesarias:", report["parts_required"])
