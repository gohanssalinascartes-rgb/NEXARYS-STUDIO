import json, subprocess
from pathlib import Path
root=Path(__file__).resolve().parent
for engine in json.loads((root/"engines.json").read_text()):
    dest=root/"engines"/engine["name"]
    dest.parent.mkdir(exist_ok=True)
    if not dest.exists():
        subprocess.run(["git","clone",engine["url"],str(dest)],check=True)
    subprocess.run(["git","-C",str(dest),"checkout","--detach",engine["commit"]],check=True)
    print("Installed",engine["name"])
