from graphics import ROOT,PROJECT,save_json,read_json
from PIL import Image
from functools import lru_cache
import math
import re

FPS = 24
WIDTH = 1920
HEIGHT = 1080

def natural_key(path):
    return [
        int(x) if x.isdigit() else x.lower()
        for x in re.split(r"(\d+)",path.name)
    ]

def library():

    sources = [
        PROJECT/"anime_studio/frame_library_v2/characters",
        ROOT/"characters"
    ]

    clips = {}

    for source in sources:

        if not source.exists():
            continue

        for folder in sorted(source.glob("*/frames/*")):

            if not folder.is_dir():
                continue

            frames = sorted(
                folder.glob("*.png"),
                key=natural_key
            )

            if not frames:
                continue

            character = folder.parent.parent.name
            action = folder.name

            clip_id = character+"/"+action

            exposure = 2

            if action.lower() in [
                "run","combat","sword"
            ]:
                exposure = 1

            clips[clip_id] = {
                "id":clip_id,
                "character":character,
                "action":action,
                "frames":[
                    str(p.relative_to(PROJECT))
                    for p in frames
                ],
                "exposure":exposure,
                "loop":action.lower() in [
                    "walk","run","idle","talk"
                ]
            }

    save_json(
        ROOT/"config/animation_library.json",
        clips
    )

    return clips

def lerp(a,b,t):
    return a+(b-a)*t

def ease(t):
    return t*t*(3-2*t)

def animated(value,t):

    if isinstance(value,list) and len(value)==2:
        return lerp(value[0],value[1],ease(t))

    return value

@lru_cache(maxsize=12)
def load_image(path):

    with Image.open(PROJECT/path) as im:
        return im.convert("RGBA")

def select_frame(clip,index,exposure=None):

    exposure = max(
        1,int(exposure or clip["exposure"])
    )

    i = index//exposure

    if clip["loop"]:
        i %= len(clip["frames"])
    else:
        i = min(i,len(clip["frames"])-1)

    return clip["frames"][i]

def compose(shot,index,total,clips):

    t = index/max(1,total-1)

    if not shot.get("background"):
        raise ValueError("Missing background")

    canvas = load_image(
        shot["background"]
    ).resize(
        (WIDTH,HEIGHT),
        Image.Resampling.LANCZOS
    )

    for layer in sorted(
        shot.get("layers",[]),
        key=lambda x:x.get("depth",0)
    ):

        if "clip" in layer:

            clip = clips[layer["clip"]]

            path = select_frame(
                clip,index,
                layer.get("exposure")
            )

        else:
            path = layer["image"]

        im = load_image(path)

        if layer.get("flip",False):
            im = im.transpose(
                Image.Transpose.FLIP_LEFT_RIGHT
            )

        height = max(
            1,int(animated(
                layer.get("height",900),t
            ))
        )

        width = max(
            1,round(im.width*height/im.height)
        )

        im = im.resize(
            (width,height),
            Image.Resampling.LANCZOS
        )

        x = int(animated(
            layer.get("x",960),t
        ))

        ground = int(animated(
            layer.get("ground",1000),t
        ))

        canvas.alpha_composite(
            im,(x-width//2,ground-height)
        )

    camera = shot.get("camera",{})

    zoom = max(1,float(animated(
        camera.get("zoom",1),t
    )))

    cw = max(1,int(WIDTH/zoom))
    ch = max(1,int(HEIGHT/zoom))

    cx = int(animated(
        camera.get("x",WIDTH/2),t
    ))

    cy = int(animated(
        camera.get("y",HEIGHT/2),t
    ))

    left = max(0,min(WIDTH-cw,cx-cw//2))
    top = max(0,min(HEIGHT-ch,cy-ch//2))

    canvas = canvas.crop((
        left,top,left+cw,top+ch
    )).resize(
        (WIDTH,HEIGHT),
        Image.Resampling.LANCZOS
    )

    return canvas

def render_shot(shot,output):

    clips = library()

    total = max(
        1,round(float(shot["duration"])*FPS)
    )

    output.mkdir(parents=True,exist_ok=True)

    # Only PNG frames, no video.
    for i in range(total):

        path = output/("frame.%06d.png"%(i+1))

        if path.exists():

            try:
                with Image.open(path) as im:
                    im.verify()
                continue
            except Exception:
                pass

        frame = compose(
            shot,i,total,clips
        )

        tmp = path.with_suffix(".tmp.png")
        frame.save(tmp)
        tmp.replace(path)

    return total

def export_xsheets():

    clips = library()

    for name,clip in clips.items():

        path = ROOT/"exports/opentoonz"/(
            name.replace("/","_")+".csv"
        )

        lines = ["frame,image"]
        cursor = 1

        for image in clip["frames"]:

            for _ in range(clip["exposure"]):

                lines.append(
                    str(cursor)+',"'+image+'"'
                )

                cursor += 1

        path.write_text(
            "\n".join(lines),
            encoding="utf-8"
        )

    return len(clips)
