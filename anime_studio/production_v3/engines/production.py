import argparse
import hashlib
import json
import shutil
import time
import urllib.request
from pathlib import Path
from PIL import Image, ImageFilter, ImageDraw
import numpy as np
import cv2

cv2.setNumThreads(2)

ROOT = Path(__file__).resolve().parent.parent
PROJECT = ROOT.parents[1]

CFG = json.loads(
    (ROOT/"config/production.json").read_text(
        encoding="utf-8-sig"
    )
)

FPS = CFG["fps"]

def save_json(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp = path.with_suffix(path.suffix+".tmp")
    tmp.write_text(
        json.dumps(data,indent=2,ensure_ascii=False),
        encoding="utf-8"
    )
    tmp.replace(path)

def load_json(path,default=None):
    if not path.exists():
        return default
    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )

def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def visual_hash(image):
    im = image.convert("RGBA")
    bg = Image.new("RGBA",im.size,(127,127,127,255))
    bg.alpha_composite(im)
    a = np.array(
        bg.convert("L").resize((17,16))
    )
    bits = a[:,1:] > a[:,:-1]
    return np.packbits(bits).tobytes().hex()

def inventory():
    sources = [
        PROJECT/"anime_studio/frame_library_v2/characters",
        ROOT/"characters",
        ROOT/"processed"
    ]

    records = []
    exact = {}
    visual = {}

    for folder in sources:
        if not folder.exists():
            continue

        for path in sorted(folder.rglob("*.png")):
            try:
                with Image.open(path) as im:
                    rgba = im.convert("RGBA")
                    digest = sha256(path)
                    vh = visual_hash(rgba)
                    box = rgba.getchannel("A").getbbox()

                    record = {
                        "path":str(path.relative_to(PROJECT)),
                        "width":im.width,
                        "height":im.height,
                        "alpha_box":box,
                        "sha256":digest,
                        "visual_hash":vh,
                        "exact_duplicate_of":exact.get(digest),
                        "possible_visual_duplicate":visual.get(vh)
                    }

                    records.append(record)

                    exact.setdefault(digest,record["path"])
                    visual.setdefault(vh,record["path"])

            except Exception as e:
                print("INVALID IMAGE:",path,e)

    save_json(ROOT/"reports/inventory.json",records)

    print("IMAGES INDEXED:",len(records))
    return records

def clean_image(path,destination,size=(2048,2400)):
    im = Image.open(path).convert("RGBA")
    arr = np.array(im)

    alpha = arr[:,:,3]

    if np.all(alpha == 255):
        raise ValueError(
            "Opaque source requires background segmentation"
        )

    mask = (alpha > 20).astype(np.uint8)

    n,labels,stats,_ = cv2.connectedComponentsWithStats(
        mask,8
    )

    if n < 2:
        raise ValueError("Empty silhouette")

    largest = int(stats[1:,cv2.CC_STAT_AREA].max())

    for i in range(1,n):
        area = stats[i,cv2.CC_STAT_AREA]

        if area < max(4,largest*.0002):
            arr[labels==i,3] = 0

    im = Image.fromarray(arr)

    box = im.getchannel("A").getbbox()

    if not box:
        raise ValueError("Empty alpha")

    im = im.crop(box)

    scale = min(
        size[0]*.80/im.width,
        size[1]*.84/im.height
    )

    im = im.resize(
        (
            max(1,round(im.width*scale)),
            max(1,round(im.height*scale))
        ),
        Image.Resampling.LANCZOS
    )

    alpha = im.getchannel("A")

    rgb = im.convert("RGB").filter(
        ImageFilter.UnsharpMask(
            radius=1.2,
            percent=65,
            threshold=3
        )
    )

    im = rgb.convert("RGBA")
    im.putalpha(alpha)

    canvas = Image.new("RGBA",size,(0,0,0,0))

    x = (size[0]-im.width)//2
    y = int(size[1]*.92)-im.height

    canvas.alpha_composite(im,(x,y))

    destination.parent.mkdir(
        parents=True,exist_ok=True
    )

    canvas.save(destination)

def process_incoming():
    results = []

    for path in sorted((ROOT/"incoming").rglob("*")):

        if path.suffix.lower() not in [".png",".webp"]:
            continue

        relative = path.relative_to(ROOT/"incoming")

        destination = (
            ROOT/"processed"/relative
        ).with_suffix(".png")

        try:
            clean_image(path,destination)

            results.append({
                "source":str(relative),
                "output":str(destination),
                "status":"processed"
            })

        except Exception as e:
            results.append({
                "source":str(relative),
                "status":"needs_review",
                "reason":str(e)
            })

    save_json(
        ROOT/"reports/processing.json",
        results
    )

    print("INCOMING PROCESSED:",len(results))

def build_animation_library():

    base = (
        PROJECT/
        "anime_studio/frame_library_v2/characters"
    )

    clips = []

    for folder in sorted(base.rglob("*")):

        if not folder.is_dir():
            continue

        frames = sorted(folder.glob("*.png"))

        if not frames:
            continue

        exposure = 2
        name = folder.name.lower()

        if "run" in name or "combat" in name:
            exposure = 1

        clip = {
            "id":str(folder.relative_to(base)).replace("\\","/"),
            "frames":[
                str(p.relative_to(PROJECT))
                for p in frames
            ],
            "frame_count":len(frames),
            "exposure":exposure,
            "fps":FPS,
            "duration_seconds":len(frames)*exposure/FPS,
            "loop":True
        }

        clips.append(clip)

    save_json(
        ROOT/"sequences/library.json",
        clips
    )

    print("ANIMATION CLIPS:",len(clips))
    return clips

def create_xsheets(clips):

    for clip in clips:

        name = clip["id"].replace("/","_")

        lines = ["frame,image"]

        cursor = 1

        for image in clip["frames"]:
            for _ in range(clip["exposure"]):
                lines.append(
                    str(cursor)+',"'+image+'"'
                )
                cursor += 1

        path = (
            ROOT/"exports/opentoonz"/
            (name+"_xsheet.csv")
        )

        path.write_text(
            "\n".join(lines),
            encoding="utf-8"
        )

def create_season():

    for ep in range(1,16):

        episode = ROOT/"scenes"/("EP%02d"%ep)

        for name in [
            "shots","dialogue","backgrounds",
            "characters","effects","audio",
            "frames","exports","continuity"
        ]:
            (episode/name).mkdir(
                parents=True,exist_ok=True
            )

        manifest = episode/"episode.json"

        if not manifest.exists():

            save_json(manifest,{
                "episode":ep,
                "season":1,
                "duration_target_seconds":2400,
                "duration_min_seconds":2100,
                "duration_max_seconds":2700,
                "fps":FPS,
                "shots":[],
                "status":"awaiting_script"
            })

def qwen_request(prompt):

    base = CFG["qwen"]["url"]

    with urllib.request.urlopen(
        base+"/models",timeout=10
    ) as response:
        model = json.load(response)["data"][0]["id"]

    payload = {
        "model":model,
        "messages":[
            {
                "role":"system",
                "content":(
                    "Eres el planificador de NEXARYS. "
                    "Responde solamente JSON valido. "
                    "No inventes recursos disponibles."
                )
            },
            {
                "role":"user",
                "content":prompt
            }
        ],
        "temperature":0.2,
        "max_tokens":1800
    }

    req = urllib.request.Request(
        base+"/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type":"application/json",
            "Authorization":"Bearer local-only"
        }
    )

    with urllib.request.urlopen(
        req,timeout=600
    ) as response:
        result = json.load(response)

    content = result["choices"][0]["message"]["content"]

    content = content.strip()

    if content.startswith("```"):
        content = content.split("\n",1)[1]
        content = content.rsplit("```",1)[0]

    return json.loads(content)

def plan_scene(scene_id,description):

    clips = load_json(
        ROOT/"sequences/library.json",[]
    )

    prompt = (
        "Planifica una escena de anime NEXARYS. "
        "Devuelve un objeto JSON con scene_id, "
        "shots, dialogue y missing_assets. "
        "Cada shot debe contener duration_seconds, "
        "character, animation, background, camera. "
        "Utiliza solamente animaciones existentes "
        "o declara las faltantes. "
        "Escena: "+description+
        "\nID: "+scene_id+
        "\nAnimaciones: "+
        json.dumps([c["id"] for c in clips])
    )

    plan = qwen_request(prompt)

    save_json(
        ROOT/"storyboards"/(scene_id+".json"),
        plan
    )

    print("SCENE PLAN SAVED:",scene_id)

def compose_frame(shot,destination):

    width,height = CFG["resolution"]

    background = shot.get("background")

    if background:
        canvas = Image.open(
            PROJECT/background
        ).convert("RGBA").resize(
            (width,height),
            Image.Resampling.LANCZOS
        )
    else:
        canvas = Image.new(
            "RGBA",(width,height),(0,0,0,0)
        )

    layers = sorted(
        shot.get("layers",[]),
        key=lambda x:x.get("depth",0)
    )

    for layer in layers:

        im = Image.open(
            PROJECT/layer["image"]
        ).convert("RGBA")

        target_height = int(
            layer.get("height",height*.85)
        )

        target_width = max(
            1,round(im.width*target_height/im.height)
        )

        im = im.resize(
            (target_width,target_height),
            Image.Resampling.LANCZOS
        )

        if layer.get("flip",False):
            im = im.transpose(
                Image.Transpose.FLIP_LEFT_RIGHT
            )

        x = int(layer.get("x",width/2))
        y = int(layer.get("ground",height*.95))

        canvas.alpha_composite(
            im,(x-target_width//2,y-target_height)
        )

    camera = shot.get("camera",{})
    zoom = max(1.0,float(camera.get("zoom",1.0)))

    if zoom > 1:

        cw = int(width/zoom)
        ch = int(height/zoom)

        cx = int(camera.get("x",width/2))
        cy = int(camera.get("y",height/2))

        left = max(0,min(width-cw,cx-cw//2))
        top = max(0,min(height-ch,cy-ch//2))

        canvas = canvas.crop(
            (left,top,left+cw,top+ch)
        ).resize(
            (width,height),
            Image.Resampling.LANCZOS
        )

    destination.parent.mkdir(
        parents=True,exist_ok=True
    )

    canvas.save(destination)

def create_queue():

    tasks = []

    for ep in range(1,16):

        for stage in [
            "script",
            "storyboard",
            "asset_selection",
            "missing_drawings",
            "layout",
            "animation",
            "dialogue",
            "soundscape",
            "composition",
            "quality_review"
        ]:

            tasks.append({
                "id":"EP%02d_%s"%(ep,stage),
                "episode":ep,
                "stage":stage,
                "status":"pending"
            })

    path = ROOT/"queue/tasks.json"

    if not path.exists():
        save_json(path,tasks)

def initialize():

    records = inventory()
    process_incoming()
    clips = build_animation_library()
    create_xsheets(clips)
    create_season()
    create_queue()

    report = {
        "version":3,
        "images_indexed":len(records),
        "animation_clips":len(clips),
        "episodes_prepared":15,
        "target_episode_minutes":40,
        "exact_duplicates":sum(
            bool(r["exact_duplicate_of"])
            for r in records
        ),
        "possible_visual_duplicates":sum(
            bool(r["possible_visual_duplicate"])
            for r in records
        ),
        "video_generated":False,
        "new_drawings_generated":0,
        "production_ready":False
    }

    save_json(
        ROOT/"reports/production_status.json",
        report
    )

    print(json.dumps(report,indent=2))

parser = argparse.ArgumentParser()

parser.add_argument(
    "command",
    choices=[
        "init","inventory","process",
        "plan","compose"
    ]
)

parser.add_argument("--id",default="EP01_SC001")
parser.add_argument("--description",default="")
parser.add_argument("--shot")
parser.add_argument("--output")

args = parser.parse_args()

if args.command=="init":
    initialize()

elif args.command=="inventory":
    inventory()

elif args.command=="process":
    process_incoming()

elif args.command=="plan":
    plan_scene(args.id,args.description)

elif args.command=="compose":

    if not args.shot or not args.output:
        parser.error("--shot and --output required")

    compose_frame(
        load_json(Path(args.shot)),
        Path(args.output)
    )
