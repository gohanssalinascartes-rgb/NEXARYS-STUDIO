#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 install_engines.py
command -v ffmpeg
command -v ollama
ollama pull gemma4:e4b
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
python3 -m venv engines/kupkaprod/.venv
engines/kupkaprod/.venv/bin/pip install -r engines/kupkaprod/requirements.txt
if [ ! -d engines/ComfyUI ]; then git clone https://github.com/comfyanonymous/ComfyUI.git engines/ComfyUI; fi
python3 -m venv engines/ComfyUI/.venv
engines/ComfyUI/.venv/bin/pip install -r engines/ComfyUI/requirements.txt
for repo in Lightricks/ComfyUI-LTXVideo Kosinkadink/ComfyUI-VideoHelperSuite; do
  dest="engines/ComfyUI/custom_nodes/${repo##*/}"
  if [ ! -d "$dest" ]; then git clone "https://github.com/$repo.git" "$dest"; fi
  if [ -f "$dest/requirements.txt" ]; then engines/ComfyUI/.venv/bin/pip install -r "$dest/requirements.txt"; fi
done
cd engines/castcut
npm ci
printf 'COMFYUI_API_URL=http://127.0.0.1:8188\n' > .env.local
