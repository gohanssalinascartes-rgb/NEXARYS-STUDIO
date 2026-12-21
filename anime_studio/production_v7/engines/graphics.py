import json
import hashlib
from pathlib import Path
from PIL import Image, ImageFilter
import numpy as np
import cv2

cv2.setNumThreads(2)

ROOT = Path(__file__).resolve().parent.parent
PROJECT = ROOT.parents[1]

def save_json(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp = path.with_suffix(path.suffix+".tmp")
    tmp.write_text(
        json.dumps(data,indent=2,ensure_ascii=False),
        encoding="utf-8"
    )
    tmp.replace(path)

def read_json(path):
    return json.loads(
        Path(path).read_text(encoding="utf-8-sig")
    )

def digest(path):
    return hashlib.sha256(
        Path(path).read_bytes()
    ).hexdigest()

def remove_background(im):

    rgba = np.array(im.convert("RGBA"))

    if rgba[:,:,3].min() < 240:
        return Image.fromarray(rgba)

    rgb = rgba[:,:,:3].astype(np.float32)

    border = np.concatenate([
        rgb[0],rgb[-1],rgb[:,0],rgb[:,-1]
    ])

    bg = np.median(border,axis=0)

    distance = np.linalg.norm(
        rgb-bg,axis=2
    )

    mask = (distance < 25).astype(np.uint8)

    n,labels,stats,_ = cv2.connectedComponentsWithStats(
        mask,connectivity=8
    )

    edges = np.unique(np.concatenate([
        labels[0],labels[-1],
        labels[:,0],labels[:,-1]
    ]))

    for label in edges:

        if label != 0:
            rgba[labels==label,3] = 0

    return Image.fromarray(rgba)

def clean(im):

    a = np.array(im.convert("RGBA"))
    mask = (a[:,:,3]>20).astype(np.uint8)

    n,labels,stats,_ = cv2.connectedComponentsWithStats(
        mask,connectivity=8
    )

    if n < 2:
        raise ValueError("Empty drawing")

    largest = max(stats[1:,4])

    for i in range(1,n):

        if stats[i,4] < max(8,largest*.0005):
            a[labels==i,3] = 0

    im = Image.fromarray(a)

    box = im.getchannel("A").getbbox()

    if not box:
        raise ValueError("Empty alpha")

    return im.crop(box)

def split_sheet(source,character,action,rows,cols):

    source = Path(source)

    if rows < 1 or cols < 1:
        raise ValueError("Invalid sheet grid")

    destination = ROOT/"characters"/character/"frames"/action

    destination.mkdir(parents=True,exist_ok=True)

    im = Image.open(source).convert("RGBA")

    pieces = []
    warnings = []

    for row in range(rows):
        for col in range(cols):

            box = (
                round(col*im.width/cols),
                round(row*im.height/rows),
                round((col+1)*im.width/cols),
                round((row+1)*im.height/rows)
            )

            cell = remove_background(im.crop(box))

            alpha = np.array(cell.getchannel("A"))

            if (
                alpha[0].max()>50 or
                alpha[-1].max()>50 or
                alpha[:,0].max()>50 or
                alpha[:,-1].max()>50
            ):
                warnings.append({
                    "cell":row*cols+col+1,
                    "reason":"Artwork touches cell boundary"
                })

            pieces.append(clean(cell))

    width,height = 2048,2400

    # Shared scale prevents artificial size changes.
    scale = min(
        width*.75/max(p.width for p in pieces),
        height*.84/max(p.height for p in pieces)
    )

    outputs = []

    for i,piece in enumerate(pieces,1):

        piece = piece.resize((
            max(1,round(piece.width*scale)),
            max(1,round(piece.height*scale))
        ),Image.Resampling.LANCZOS)

        alpha = piece.getchannel("A")

        rgb = piece.convert("RGB").filter(
            ImageFilter.UnsharpMask(
                radius=1.1,
                percent=55,
                threshold=4
            )
        )

        piece = rgb.convert("RGBA")
        piece.putalpha(alpha)

        canvas = Image.new(
            "RGBA",(width,height),(0,0,0,0)
        )

        canvas.alpha_composite(piece,(
            (width-piece.width)//2,
            int(height*.92)-piece.height
        ))

        path = destination/(
            action+".%04d.png"%i
        )

        canvas.save(path)
        outputs.append(str(path.relative_to(PROJECT)))

    report = {
        "source":str(source),
        "sha256":digest(source),
        "character":character,
        "action":action,
        "frames":outputs,
        "warnings":warnings,
        "visual_review_required":True,
        "native_resolution_increased":False
    }

    save_json(
        ROOT/"reports"/(
            character+"_"+action+"_sheet.json"
        ),report
    )

    return report

def process_sheets():

    reports = []

    for job in sorted(
        (ROOT/"incoming/sheets").glob("*.json")
    ):

        try:

            spec = read_json(job)
            source = job.parent/spec["file"]

            key = hashlib.sha256(
                (digest(source)+digest(job)).encode()
            ).hexdigest()

            cache = ROOT/"cache"/(key+".json")

            if cache.exists():

                previous = read_json(cache)

                if all(
                    (PROJECT/p).exists()
                    for p in previous["frames"]
                ):
                    reports.append(previous)
                    continue

            result = split_sheet(
                source,
                spec["character"],
                spec["action"],
                int(spec["rows"]),
                int(spec["cols"])
            )

            save_json(cache,result)
            reports.append(result)

        except Exception as e:

            reports.append({
                "job":job.name,
                "error":str(e)
            })

    save_json(
        ROOT/"reports/sheets.json",reports
    )

    return reports
