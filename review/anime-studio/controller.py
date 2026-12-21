import argparse
import csv
import json
import os
import subprocess
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STUDIO = ROOT / "anime_studio"

def read_json(path):
    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )

def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)

    temporary = path.with_suffix(
        path.suffix + ".tmp"
    )

    temporary.write_text(
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    os.replace(str(temporary), str(path))

APPS = read_json(
    STUDIO / "config" / "applications.json"
)

def executable(name):
    path = APPS.get(name)

    if not path or not Path(path).is_file():
        raise RuntimeError(
            "Application unavailable: " + name
        )

    return path

def launch(name, file=None):
    command = [executable(name)]

    if file:
        path = Path(file).resolve()

        if not path.is_file():
            raise RuntimeError(
                "File unavailable: " + str(path)
            )

        command.append(str(path))

    subprocess.Popen(command, cwd=str(ROOT))

def qwen_health():
    try:
        with urllib.request.urlopen(
            "http://127.0.0.1:8080/health",
            timeout=5
        ) as response:
            data = json.load(response)
            return data.get("status") == "ok"
    except Exception:
        return False

def validate():
    result = {
        "applications": {},
        "qwen_active": qwen_health(),
        "video_generated": False,
        "production_ready": False
    }

    for name, path in APPS.items():
        result["applications"][name] = {
            "executable_found": bool(
                path and Path(path).is_file()
            ),
            "integration_tested": False
        }

    commands = {
        "blender": ["--version"],
        "ffmpeg": ["-version"],
        "rhubarb": ["--version"],
        "python": ["--version"]
    }

    for name, arguments in commands.items():

        if not result["applications"][name][
            "executable_found"
        ]:
            continue

        try:
            test = subprocess.run(
                [executable(name)] + arguments,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                timeout=30
            )

            result["applications"][name].update({
                "exit_code": test.returncode,
                "integration_tested":
                    test.returncode == 0,
                "output": test.stdout.decode(
                    "utf-8", errors="replace"
                )[:1000]
            })

        except Exception as error:
            result["applications"][name][
                "error"
            ] = str(error)

    write_json(
        STUDIO / "review" / "integration_v3.json",
        result
    )

    print(json.dumps(result, indent=2))

def project(episode):

    if not 1 <= episode <= 15:
        raise ValueError(
            "Episode must be between 1 and 15"
        )

    base = STUDIO / "projects" / (
        "S01E%02d" % episode
    )

    folders = [
        "script",
        "ekonte",
        "layout",
        "genga",
        "douga",
        "shiage",
        "backgrounds",
        "characters",
        "satsuei",
        "audio",
        "quality"
    ]

    for folder in folders:
        (base / folder).mkdir(
            parents=True, exist_ok=True
        )

    config = base / "project.json"

    if not config.exists():

        write_json(config, {
            "series": "NEXARYS",
            "season": 1,
            "episode": episode,
            "duration_minutes": {
                "minimum": 35,
                "maximum": 45
            },
            "fps": 24,
            "shots": [],
            "video_generation": False
        })

    print("Project:", base)

def xsheet(name, frames, exposure):

    if frames < 1:
        raise ValueError("Invalid frame count")

    if exposure not in (1, 2, 3):
        raise ValueError("Invalid exposure")

    if not name.replace("_", "").replace(
        "-", ""
    ).isalnum():
        raise ValueError("Invalid shot name")

    output = (
        STUDIO / "storyboard" / "xsheet" /
        (name + ".csv")
    )

    output.parent.mkdir(
        parents=True, exist_ok=True
    )

    with output.open(
        "w", newline="", encoding="utf-8"
    ) as f:

        writer = csv.writer(f)

        writer.writerow([
            "frame",
            "time_seconds",
            "drawing",
            "exposure"
        ])

        for frame in range(1, frames + 1):

            writer.writerow([
                frame,
                round((frame-1)/24.0, 6),
                1 + (frame-1)//exposure,
                exposure
            ])

    print("X-Sheet:", output)

def lipsync(audio):

    source = Path(audio).resolve()

    if not source.is_file():
        raise RuntimeError("Audio unavailable")

    destination = (
        STUDIO / "audio" / "lipsync" /
        (source.stem + ".json")
    )

    subprocess.run([
        executable("rhubarb"),
        "-r", "phonetic",
        "-f", "json",
        "-o", str(destination),
        str(source)
    ], check=True)

    data = read_json(destination)

    cues = data.get("mouthCues", [])

    if not cues:
        raise RuntimeError("No mouth cues")

    timeline = []

    for cue in cues:
        timeline.append({
            "start_frame":
                int(cue["start"] * 24) + 1,
            "end_frame":
                int(cue["end"] * 24) + 1,
            "viseme": cue["value"]
        })

    write_json(
        destination.with_name(
            source.stem + "_timeline.json"
        ),
        timeline
    )

    print("Visemes generated:", len(cues))

parser = argparse.ArgumentParser(
    description="NEXARYS STUDIO V3"
)

sub = parser.add_subparsers(dest="command")

sub.add_parser("validate")

p = sub.add_parser("open")
p.add_argument("application")
p.add_argument("file", nargs="?")

p = sub.add_parser("project")
p.add_argument("episode", type=int)

p = sub.add_parser("xsheet")
p.add_argument("name")
p.add_argument("frames", type=int)
p.add_argument("exposure", type=int)

p = sub.add_parser("lipsync")
p.add_argument("audio")

args = parser.parse_args()

if args.command == "validate":
    validate()

elif args.command == "open":
    launch(args.application, args.file)

elif args.command == "project":
    project(args.episode)

elif args.command == "xsheet":
    xsheet(
        args.name,
        args.frames,
        args.exposure
    )

elif args.command == "lipsync":
    lipsync(args.audio)

else:
    parser.print_help()
