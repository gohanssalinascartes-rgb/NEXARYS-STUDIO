import json
import cv2
import numpy as np
from PIL import Image
from pathlib import Path

root = Path("anime_studio/rig2d_v2")
char = root / "characters/Elytra"

source = Path(
    "assets/characters/Elytra/references/body_parts.png"
)

parts = char / "parts"
library = char / "library"

for p in [parts,library]:
    p.mkdir(parents=True,exist_ok=True)

im = Image.open(source).convert("RGBA")

print("[11/20] EXTRACCION DE PIEZAS ORIGINALES")

boxes = {
    "head": (5,8,85,100),
    "hair_front": (91,4,176,109),
    "hair_accessory": (177,2,219,108),
    "hair_front_long": (207,0,323,153),
    "hair_strand": (312,5,346,99),
    "hair_back": (329,0,449,207),
    "torso": (5,102,112,229),
    "sleeve_original": (108,113,185,209),
    "skirt_front": (2,234,115,370),
    "skirt_variant": (112,211,219,348),
    "skirt_back": (210,211,386,446),
    "arm_guard": (354,211,428,332),
    "boot_variant_01": (430,237,463,334),
    "boot_variant_02": (466,236,502,334),
    "pelvis": (106,349,203,446),
    "belt_variant": (10,382,99,435),
    "belt": (427,199,502,230),
    "hand_01": (392,333,427,382),
    "hand_02": (432,333,462,379),
    "hand_03": (465,333,500,382),
    "hand_04": (393,382,427,434),
    "hand_05": (431,380,464,434),
    "hand_06": (465,382,501,434)
}

sx = im.width/503
sy = im.height/447

report = {
    "extracted": [],
    "warnings": [],
    "video_generated": False
}

print("[12/20] TRANSPARENCIA Y LIMPIEZA")

for name,box in boxes.items():

    coords = tuple(
        round(v*(sx if i%2==0 else sy))
        for i,v in enumerate(box)
    )

    crop = im.crop(coords)
    rgb = np.array(crop.convert("RGB"))

    border = np.concatenate([
        rgb[0],rgb[-1],rgb[:,0],rgb[:,-1]
    ]).astype(np.float32)

    bg = np.median(border,axis=0)

    dist = np.linalg.norm(
        rgb.astype(np.float32)-bg,axis=2
    )

    mask = np.where(
        dist>38,cv2.GC_PR_FGD,cv2.GC_PR_BGD
    ).astype(np.uint8)

    mask[0,:] = cv2.GC_BGD
    mask[-1,:] = cv2.GC_BGD
    mask[:,0] = cv2.GC_BGD
    mask[:,-1] = cv2.GC_BGD

    try:
        cv2.grabCut(
            rgb,mask,None,
            np.zeros((1,65),np.float64),
            np.zeros((1,65),np.float64),
            4,cv2.GC_INIT_WITH_MASK
        )

        alpha = np.where(
            (mask==1)|(mask==3),255,0
        ).astype(np.uint8)

    except cv2.error:
        alpha = (dist>38).astype(np.uint8)*255

    rgba = np.dstack([rgb,alpha])
    result = Image.fromarray(rgba)

    bbox = result.getbbox()

    if bbox is None:
        report["warnings"].append(
            "Empty component: "+name
        )
        continue

    result = result.crop(bbox)

    result.save(library/(name+".png"))

    report["extracted"].append({
        "name": name,
        "source_box": list(coords),
        "width": result.width,
        "height": result.height,
        "visual_validated": False
    })

print("[13/20] CLASIFICACION DE RECURSOS")

mapping = {
    "head": "head",
    "hair_front": "hair_front",
    "hair_back": "hair_back",
    "torso": "torso",
    "pelvis": "pelvis",
    "skirt_front": "skirt_front",
    "skirt_back": "skirt_back",
    "hand_left": "hand_01",
    "hand_right": "hand_03",
    "foot_left": "boot_variant_01",
    "foot_right": "boot_variant_02"
}

import shutil

for target,original in mapping.items():
    p = library/(original+".png")

    if p.exists():
        shutil.copy2(p,parts/(target+".png"))

print("[14/20] BIBLIOTECA FACIAL Y MANOS")

facial = char/"expressions"
facial.mkdir(exist_ok=True)

for name in [
    "eyes.png",
    "mouth_shapes.png",
    "expressions.png"
]:
    p = Path("assets/characters/Elytra/references")/name

    if p.exists():
        shutil.copy2(p,facial/name)

manifest_path = char/"manifest.json"

manifest = json.loads(
    manifest_path.read_text(encoding="utf-8-sig")
)

for item in manifest:
    item["available"] = (
        char/item["file"]
    ).exists()

manifest_path.write_text(
    json.dumps(manifest,indent=2),
    encoding="utf-8"
)

report["available_parts"] = sum(
    p["available"] for p in manifest
)

report["missing_parts"] = [
    p["name"] for p in manifest
    if not p["available"]
]

(root/"reports/extraction_v2.json").write_text(
    json.dumps(report,indent=2),
    encoding="utf-8"
)

print(json.dumps(report,indent=2))
