#!/usr/bin/env bash
set -euo pipefail
: "${NEXARYS_WAV2LIP_CHECKPOINT:?Proporcionar checkpoint autorizado local}"
test -f "$NEXARYS_WAV2LIP_CHECKPOINT"
dir="${NEXARYS_WAV2LIP_DIR:-/opt/Wav2Lip}"
if [ ! -d "$dir/.git" ]; then git clone https://github.com/Rudrabha/Wav2Lip.git "$dir"; fi
python3 -m venv "$dir/.venv"
"$dir/.venv/bin/pip" install torch torchvision 'numpy<2' 'librosa==0.9.2' scipy opencv-python-headless tqdm numba
echo "NEXARYS_WAV2LIP_DIR=$dir"
echo "NEXARYS_WAV2LIP_PYTHON=$dir/.venv/bin/python"
echo "Verificar checkpoint S3FD en face_detection/detection/sfd/s3fd.pth y licencia antes de inferencia."
