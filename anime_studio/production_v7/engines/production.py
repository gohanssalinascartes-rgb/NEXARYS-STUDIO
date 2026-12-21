import argparse
import json
import urllib.request
from pathlib import Path

from graphics import (
    ROOT,PROJECT,save_json,read_json,
    process_sheets
)

from animation import (
    library,export_xsheets,render_shot
)

from audio import (
    rhubarb_path,lipsync,mix_audio,subtitles
)

def qwen(prompt):

    base = "http://127.0.0.1:8080/v1"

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
                    "Eres el director de produccion de "
                    "NEXARYS. Responde JSON valido. "
                    "No inventes archivos disponibles."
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

    request = urllib.request.Request(
        base+"/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type":"application/json"}
    )

    with urllib.request.urlopen(
        request,timeout=600
    ) as response:

        result = json.load(response)

    content = result["choices"][0]["message"]["content"]

    if content.strip().startswith("```"):
        content = content.strip().split("\n",1)[1]
        content = content.rsplit("```",1)[0]

    return json.loads(content)

def plan_scene(scene_id,description):

    clips = library()

    prompt = (
        "Desarrolla una escena cinematografica de anime "
        "en espanol de Chile. Incluye scene_id, shots, "
        "dialogue y missing_assets. Cada plano debe "
        "tener duration, description, characters, "
        "required_actions y background_description. "
        "No inventes rutas de archivos. "
        "Escena: "+description+
        "\nID: "+scene_id+
        "\nClips disponibles: "+
        json.dumps(list(clips))
    )

    result = qwen(prompt)

    save_json(
        ROOT/"storyboards"/(scene_id+".json"),
        result
    )

    return result

def missing_assets():

    clips = library()

    requirements = []

    actions = {
        "idle":6,
        "walk":8,
        "run":8,
        "talk":8,
        "jump":8,
        "magic":12,
        "combat":12,
        "turnaround":8
    }

    for character in [
        "Elytra","Kaeryn_Vhal","Rhaiven"
    ]:

        for action,count in actions.items():

            key = character+"/"+action

            available = len(
                clips.get(key,{}).get("frames",[])
            )

            if available < count:

                requirements.append({
                    "character":character,
                    "action":action,
                    "required":count,
                    "available":available,
                    "missing":count-available,
                    "status":"original_art_required"
                })

    save_json(
        ROOT/"queue/missing_assets.json",
        requirements
    )

    return requirements

def create_episode_plan():

    # Draft narrative outline, not final approved script.

    scenes = [
        ("SC01",180,"Prologo de los siete Primordiales"),
        ("SC02",120,"La abuela cuenta la historia"),
        ("SC03",180,"Presentacion del reino en ruinas"),
        ("SC04",180,"Vida cotidiana de Kaeryn"),
        ("SC05",180,"Conflicto social y escasez"),
        ("SC06",180,"Presentacion de personajes"),
        ("SC07",180,"Reclutamiento de adolescentes"),
        ("SC08",180,"Conflicto con las autoridades"),
        ("SC09",180,"Descubrimiento de un peligro"),
        ("SC10",180,"Preparacion y decisiones"),
        ("SC11",240,"Conflicto principal del episodio"),
        ("SC12",180,"Consecuencias del enfrentamiento"),
        ("SC13",240,"Resolucion parcial y final abierto")
    ]

    plan = {
        "episode":1,
        "season":1,
        "status":"draft",
        "fps":24,
        "duration_seconds":sum(s[1] for s in scenes),
        "scenes":[
            {
                "id":s[0],
                "duration":s[1],
                "description":s[2],
                "status":"awaiting_screenplay"
            }
            for s in scenes
        ]
    }

    path = ROOT/"episodes/EP01/plan.json"

    if not path.exists():
        save_json(path,plan)

    return read_json(path)

def initialize():

    processed = process_sheets()
    clips = library()
    xsheets = export_xsheets()
    missing = missing_assets()
    episode = create_episode_plan()

    for ep in range(1,16):

        directory = ROOT/"episodes"/("EP%02d"%ep)

        for folder in [
            "shots","dialogue","frames",
            "audio","subtitles","reports"
        ]:
            (directory/folder).mkdir(
                parents=True,exist_ok=True
            )

    report = {
        "versions":[4,5,6,7],
        "clips":len(clips),
        "animation_frames":sum(
            len(c["frames"])
            for c in clips.values()
        ),
        "processed_sheets":len([
            p for p in processed
            if "error" not in p
        ]),
        "xsheets":xsheets,
        "missing_asset_groups":len(missing),
        "missing_drawings":sum(
            r["missing"] for r in missing
        ),
        "episode_1_minutes":
            episode["duration_seconds"]/60,
        "rhubarb_found":rhubarb_path() is not None,
        "new_original_art_generated":0,
        "video_generated":False,
        "production_ready":False
    }

    save_json(
        ROOT/"reports/status.json",report
    )

    print(json.dumps(report,indent=2))

parser = argparse.ArgumentParser()

parser.add_argument(
    "command",
    choices=[
        "init","sheets","library","plan",
        "missing","render","lipsync",
        "mix","subtitles"
    ]
)

parser.add_argument("--id",default="EP01_SC01")
parser.add_argument("--description",default="")
parser.add_argument("--input")
parser.add_argument("--output")

args = parser.parse_args()

if args.command=="init":
    initialize()

elif args.command=="sheets":
    print(json.dumps(process_sheets(),indent=2))

elif args.command=="library":
    print(json.dumps(library(),indent=2))

elif args.command=="missing":
    print(json.dumps(missing_assets(),indent=2))

elif args.command=="plan":
    print(json.dumps(
        plan_scene(args.id,args.description),
        indent=2,ensure_ascii=False
    ))

else:

    if not args.input or not args.output:
        parser.error("--input and --output required")

    source = Path(args.input)
    output = Path(args.output)

    if args.command=="render":
        print(render_shot(read_json(source),output))

    elif args.command=="lipsync":
        print(lipsync(source,output))

    elif args.command=="mix":
        mix_audio(read_json(source),output)

    elif args.command=="subtitles":
        subtitles(read_json(source),output)
