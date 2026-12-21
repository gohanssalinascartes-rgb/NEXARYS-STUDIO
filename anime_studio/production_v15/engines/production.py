import sys
import json
import math
import hashlib
import argparse
import subprocess
from pathlib import Path
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
PROJECT = ROOT.parents[1]
V7 = ROOT.parent / "production_v7"

sys.path.insert(0,str(V7/"engines"))

import animation
import audio
from graphics import save_json, read_json

cv2.setNumThreads(2)

FPS = 24

# V8 - NORMALIZACION DE ACCIONES

ALIASES = {
    "caminata":"walk",
    "caminar":"walk",
    "carrera":"run",
    "correr":"run",
    "reposo":"idle",
    "dialogo":"talk",
    "salto":"jump",
    "magia":"magic",
    "espada":"combat",
    "giro":"turnaround",
    "expresiones":"expressions",
    "transformacion":"transformation",
    "batalla":"battle"
}

TARGETS = {
    "idle":24,
    "walk":32,
    "run":36,
    "talk":48,
    "jump":48,
    "magic":96,
    "combat":72,
    "turnaround":48,
    "expressions":32,
    "transformation":144,
    "battle":240
}

LOOPS = {"idle","walk","run","talk"}

def library():
    clips = {}

    for key,clip in animation.library().items():
        clip = dict(clip)
        action = ALIASES.get(
            clip["action"].lower(),
            clip["action"].lower()
        )

        key = clip["character"]+"/"+action

        clip["action"] = action
        clip["id"] = key
        clip["loop"] = action in LOOPS
        clip["exposure"] = (
            1 if action in {
                "run","combat","battle","magic"
            } else 2
        )

        if key not in clips or len(
            clip["frames"]
        ) > len(clips[key]["frames"]):
            clips[key] = clip

    save_json(
        ROOT/"config/library.json",clips
    )
    return clips

# V9 - INTERPOLACION SELECTIVA

def interpolate_pair(a,b,t):
    a = np.asarray(a.convert("RGBA"))
    b = np.asarray(b.convert("RGBA"))

    if a.shape != b.shape:
        raise ValueError("Different frame dimensions")

    def gray(im):
        alpha = im[:,:,3:4]/255.0
        rgb = (
            im[:,:,:3]*alpha+
            127*(1-alpha)
        ).astype(np.uint8)
        return cv2.cvtColor(
            rgb,cv2.COLOR_RGB2GRAY
        )

    ga,gb = gray(a),gray(b)

    flow_ab = cv2.calcOpticalFlowFarneback(
        ga,gb,None,.5,4,21,4,7,1.5,0
    )

    flow_ba = cv2.calcOpticalFlowFarneback(
        gb,ga,None,.5,4,21,4,7,1.5,0
    )

    h,w = ga.shape

    x,y = np.meshgrid(
        np.arange(w,dtype=np.float32),
        np.arange(h,dtype=np.float32)
    )

    def warp(im,flow,factor):
        im = im.astype(np.float32)/255
        im[:,:,:3] *= im[:,:,3:4]

        return cv2.remap(
            im,
            x-flow[:,:,0]*factor,
            y-flow[:,:,1]*factor,
            cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT
        )

    wa = warp(a,flow_ab,t)
    wb = warp(b,flow_ba,1-t)

    result = wa*(1-t)+wb*t

    result[:,:,:3] /= np.maximum(
        result[:,:,3:4],1e-6
    )

    return Image.fromarray(
        np.clip(result*255,0,255).astype(np.uint8)
    )

def expand_clip(key,target):
    clips = library()
    clip = clips[key]
    paths = clip["frames"]

    if target <= len(paths):
        raise ValueError(
            "Target must exceed original frame count"
        )

    if len(paths) < 2:
        raise ValueError("Need at least two drawings")

    fingerprint = hashlib.sha256()

    for path in paths:
        fingerprint.update(
            (PROJECT/path).read_bytes()
        )

    fingerprint.update(str(target).encode())

    dest = (
        ROOT/"interpolated"/key/
        fingerprint.hexdigest()[:12]
    )

    dest.mkdir(parents=True,exist_ok=True)

    n = len(paths)
    intervals = n if clip["loop"] else n-1

    for i in range(target):
        position = (
            i*intervals/target
            if clip["loop"]
            else i*intervals/(target-1)
        )

        left = min(int(position),n-1)
        right = (
            (left+1)%n
            if clip["loop"]
            else min(left+1,n-1)
        )

        t = position-left

        output = dest/("frame.%04d.png"%(i+1))

        if output.exists():
            continue

        with Image.open(PROJECT/paths[left]) as a:
            if t < 1e-6:
                result = a.convert("RGBA")
            else:
                with Image.open(
                    PROJECT/paths[right]
                ) as b:
                    result = interpolate_pair(a,b,t)

        tmp = output.with_suffix(".tmp.png")
        result.save(tmp)
        tmp.replace(output)

    save_json(dest/"manifest.json",{
        "clip":key,
        "original_drawings":n,
        "output_frames":target,
        "method":"optical_flow",
        "visual_review_required":True,
        "new_original_art":False
    })

    print("INTERPOLATED:",dest)

# V10 - SECUENCIAS DE ACCIONES

def build_timeline(spec):
    clips = library()
    result = []
    cursor = 0

    for action in spec["actions"]:
        clip = clips[action["clip"]]

        duration = float(action["duration"])

        if duration <= 0:
            raise ValueError("Invalid duration")

        exposure = max(
            1,int(action.get(
                "exposure",clip["exposure"]
            ))
        )

        count = round(duration*FPS)

        for i in range(count):
            index = i//exposure

            if clip["loop"]:
                index %= len(clip["frames"])
            else:
                index = min(
                    index,len(clip["frames"])-1
                )

            result.append({
                "frame":cursor+1,
                "image":clip["frames"][index],
                "clip":clip["id"]
            })

            cursor += 1

    return result

# V11 - SINCRONIZACION LABIAL

def mouth_at(cues,index):
    for cue in cues:
        if (
            cue["start_frame"] <= index
            <= cue["end_frame"]
        ):
            return cue["viseme"]

    return "X"

def apply_mouth(canvas,layer,index):
    if not layer.get("visemes"):
        return canvas

    cues = read_json(
        PROJECT/layer["visemes"]
    )

    mouth = mouth_at(cues,index)

    path = layer.get(
        "mouth_images",{}
    ).get(mouth)

    if not path:
        raise ValueError(
            "Missing mouth drawing: "+mouth
        )

    with Image.open(PROJECT/path) as im:
        mouth_image = im.convert("RGBA")

    width = int(layer.get("mouth_width",100))

    height = max(
        1,round(
            mouth_image.height*width/
            mouth_image.width
        )
    )

    mouth_image = mouth_image.resize(
        (width,height),
        Image.Resampling.LANCZOS
    )

    canvas.alpha_composite(
        mouth_image,
        (
            int(layer["mouth_x"]),
            int(layer["mouth_y"])
        )
    )

    return canvas

# V12 - PERFILES DE VOZ

def voice_profiles():
    path = ROOT/"config/voices.json"

    if path.exists():
        return read_json(path)

    profiles = {
        "Narradora":{
            "type":"authorized_clone",
            "reference":None,
            "allow_generic_fallback":False
        },
        "Kaeryn_Vhal":{
            "type":"authorized_clone",
            "reference":None,
            "allow_generic_fallback":False
        },
        "Rhaiven":{
            "type":"authorized_clone",
            "reference":None,
            "allow_generic_fallback":False
        },
        "Elytra":{
            "type":"original_synthesis",
            "reference":None
        }
    }

    save_json(path,profiles)
    return profiles

def voice_inventory():
    paths = []

    for folder in [
        PROJECT/"production_data/voices",
        V7/"audio/voices",
        ROOT/"voices"
    ]:
        if folder.exists():
            for p in folder.rglob("*"):
                if p.suffix.lower() in {
                    ".wav",".opus",".mp3",".flac"
                }:
                    paths.append(
                        str(p.relative_to(PROJECT))
                    )

    save_json(
        ROOT/"reports/voice_inventory.json",
        paths
    )

    return paths

# V13 - EFECTOS CINEMATOGRAFICOS

def effects(canvas,settings,index):
    canvas = canvas.convert("RGBA")
    w,h = canvas.size

    darkness = max(
        0,min(180,int(
            settings.get("darkness",0)
        ))
    )

    if darkness:
        canvas = Image.alpha_composite(
            canvas,
            Image.new(
                "RGBA",(w,h),
                (10,15,40,darkness)
            )
        )

    overlay = Image.new(
        "RGBA",(w,h),(0,0,0,0)
    )

    draw = ImageDraw.Draw(overlay)

    for light in settings.get("lights",[]):
        x,y = light["position"]
        radius = max(1,int(light["radius"]))

        draw.ellipse(
            (x-radius,y-radius,
             x+radius,y+radius),
            fill=tuple(light.get(
                "color",[150,100,255,100]
            ))
        )

    overlay = overlay.filter(
        ImageFilter.GaussianBlur(35)
    )

    canvas = Image.alpha_composite(
        canvas,overlay
    )

    particles = Image.new(
        "RGBA",(w,h),(0,0,0,0)
    )

    draw = ImageDraw.Draw(particles)

    rng = np.random.default_rng(73)

    for _ in range(min(
        300,int(settings.get("particles",0))
    )):
        x = int(rng.integers(0,w))
        y = int(
            (rng.integers(0,h)-index*2)%h
        )
        r = int(rng.integers(1,4))

        draw.ellipse(
            (x-r,y-r,x+r,y+r),
            fill=(190,150,255,150)
        )

    return Image.alpha_composite(
        canvas,particles
    )

# V14 - PLANIFICACION DE RECURSOS

def requirements():
    clips = library()
    jobs = []

    for character in [
        "Elytra","Kaeryn_Vhal","Rhaiven"
    ]:
        for action,target in TARGETS.items():
            key = character+"/"+action

            count = len(
                clips.get(key,{}).get(
                    "frames",[]
                )
            )

            if count < target:
                jobs.append({
                    "character":character,
                    "action":action,
                    "available":count,
                    "target":target,
                    "missing":target-count,
                    "requires_original_art":True,
                    "sheet_batch_size":8,
                    "batches":math.ceil(
                        (target-count)/8
                    )
                })

    save_json(
        ROOT/"queue/art_jobs.json",jobs
    )

    return jobs

def generate_prompts(jobs):
    prompts = []

    for job in jobs:
        remaining = job["missing"]

        for batch in range(job["batches"]):
            count = min(8,remaining)
            remaining -= count

            prompts.append({
                "character":job["character"],
                "action":job["action"],
                "batch":batch+1,
                "drawings":count,
                "prompt":(
                    "Original NEXARYS cinematic anime. "
                    "Character: "+job["character"]+
                    ". Action: "+job["action"]+
                    ". Create "+str(count)+
                    " consecutive distinct poses. "
                    "Use official character reference. "
                    "Preserve anatomy, costume, face, "
                    "hair and accessories. "
                    "Fixed camera and consistent scale. "
                    "Separate each pose with wide margins. "
                    "Transparent background. "
                    "No text, no overlapping figures. "
                    "Continue from the preceding batch."
                )
            })

    save_json(
        ROOT/"queue/generation_prompts.json",
        prompts
    )

    return prompts

# V15 - ORQUESTACION Y EXPORTACION

def render_scene(spec,output):
    clips = library()

    total = round(
        float(spec["duration"])*FPS
    )

    if total < 1:
        raise ValueError("Invalid duration")

    signature = hashlib.sha256(
        json.dumps(
            spec,sort_keys=True
        ).encode()
    )

    assets = [spec["background"]]

    for layer in spec.get("layers",[]):
        if "clip" in layer:
            assets.extend(
                clips[layer["clip"]]["frames"]
            )
        elif "image" in layer:
            assets.append(layer["image"])

        if layer.get("visemes"):
            assets.append(layer["visemes"])

        assets.extend(
            layer.get(
                "mouth_images",{}
            ).values()
        )

    for path in sorted(set(assets)):
        signature.update(
            (PROJECT/path).read_bytes()
        )

    output = output/signature.hexdigest()[:12]
    output.mkdir(parents=True,exist_ok=True)

    for i in range(total):
        path = output/(
            "frame.%06d.png"%(i+1)
        )

        if path.exists():
            try:
                with Image.open(path) as im:
                    im.verify()
                continue
            except Exception:
                pass

        frame = animation.compose(
            spec,i,total,clips
        )

        for layer in spec.get("layers",[]):
            frame = apply_mouth(
                frame,layer,i+1
            )

        frame = effects(
            frame,spec.get("effects",{}),i
        )

        tmp = path.with_suffix(".tmp.png")
        frame.save(tmp)
        tmp.replace(path)

        if i%24 == 0:
            print("RENDER:",i+1,"/",total)

    save_json(output/"manifest.json",{
        "frames":total,
        "fps":FPS,
        "duration":total/FPS
    })

    print("SCENE SAVED:",output)

def initialize():
    clips = library()
    jobs = requirements()
    prompts = generate_prompts(jobs)
    profiles = voice_profiles()
    voices = voice_inventory()

    for ep in range(1,16):
        for folder in [
            "shots","audio","frames",
            "scripts","reports","exports"
        ]:
            (
                ROOT/"episodes"/
                ("EP%02d"%ep)/folder
            ).mkdir(
                parents=True,exist_ok=True
            )

    report = {
        "versions":list(range(8,16)),
        "original_animation_frames":sum(
            len(c["frames"])
            for c in clips.values()
        ),
        "clips":len(clips),
        "sequence_frame_limit":None,
        "fps":24,
        "target_resolution":[1920,1080],
        "basic_library_target":sum(
            TARGETS.values()
        )*3,
        "missing_original_drawings":sum(
            j["missing"] for j in jobs
        ),
        "generation_batches":len(prompts),
        "voice_profiles":len(profiles),
        "voice_files_detected":len(voices),
        "rhubarb_available":
            audio.rhubarb_path() is not None,
        "original_art_generated":0,
        "video_generated":False,
        "production_ready":False
    }

    save_json(
        ROOT/"reports/status.json",report
    )

    print(json.dumps(report,indent=2))

parser = argparse.ArgumentParser()

parser.add_argument(
    "action",
    choices=[
        "init","interpolate",
        "timeline","render",
        "lipsync","mix","subtitles"
    ]
)

parser.add_argument("--clip")
parser.add_argument("--target",type=int)
parser.add_argument("--input")
parser.add_argument("--output")

args = parser.parse_args()

if args.action == "init":
    initialize()

elif args.action == "interpolate":
    expand_clip(args.clip,args.target)

else:
    if not args.input or not args.output:
        parser.error("Input and output required")

    source = Path(args.input)
    output = Path(args.output)

    if args.action == "timeline":
        save_json(
            output,
            build_timeline(read_json(source))
        )

    elif args.action == "render":
        render_scene(
            read_json(source),output
        )

    elif args.action == "lipsync":
        audio.lipsync(source,output)

    elif args.action == "mix":
        audio.mix_audio(
            read_json(source),output
        )

    elif args.action == "subtitles":
        audio.subtitles(
            read_json(source),output
        )
