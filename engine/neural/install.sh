#!/bin/bash
# Installs the optional AI-look stage (engine/neural): mflux (PyPI, MIT) in its own venv, FLUX.2 [klein] 4B (Apache-2.0,
# black-forest-labs on Hugging Face, safetensors) and two OpenCV-zoo ONNX nets (YuNet MIT, SFace Apache-2.0) under
# ~/VideoStudio/models/ai-look. Prints the sizes and asks before downloading anything. No account, no token, no paid service.
#
#     bash engine/neural/install.sh          (add --yes to skip the question)
set -euo pipefail
VS="${STUDIO_HOME:-$HOME/VideoStudio}"
M="$VS/models/ai-look"
T="$VS/tools/mflux"
cat <<EOF
AI-look stage: what this installs
  mflux 0.24 + MLX + OpenCV (PyPI, MIT / MIT / Apache-2.0)       ~1.1 GB  -> $T/.venv
  FLUX.2 [klein] 4B (black-forest-labs/FLUX.2-klein-4B, Apache-2.0)  ~15 GB  -> $M/flux2-klein-4b
  YuNet face detector (opencv/face_detection_yunet, MIT)          0.2 MB  -> $M/yunet
  SFace face embedder (opencv/face_recognition_sface, Apache-2.0)  37 MB  -> $M/sface
  total                                                           ~16 GB
Runs at 8-bit with --low-ram: about 10 GB peak while one image is made (always through $VS/bin/memguard).
EOF
if [[ "${1:-}" != "--yes" ]]; then
  read -r -p "Download and install? [y/N] " a
  [[ "$a" == "y" || "$a" == "Y" ]] || { echo "nothing installed"; exit 0; }
fi
command -v uv >/dev/null || { echo "needs uv (https://docs.astral.sh/uv/)"; exit 1; }
mkdir -p "$T" "$M/yunet" "$M/sface"
[[ -x "$T/.venv/bin/python" ]] || uv venv --python 3.12 "$T/.venv"
UV_HTTP_TIMEOUT=300 uv pip install --python "$T/.venv/bin/python" "mflux==0.24.0" "opencv-python>=4.9" huggingface_hub
"$T/.venv/bin/python" - "$M" <<'PY'
import sys
from huggingface_hub import hf_hub_download, snapshot_download
m = sys.argv[1]
snapshot_download("black-forest-labs/FLUX.2-klein-4B", local_dir=f"{m}/flux2-klein-4b",
                  allow_patterns=["*.json", "*.safetensors", "*.txt", "*.model", "tokenizer/*", "LICENSE*", "README.md"])
hf_hub_download("opencv/face_detection_yunet", "face_detection_yunet_2023mar.onnx", local_dir=f"{m}/yunet")
hf_hub_download("opencv/face_recognition_sface", "face_recognition_sface_2021dec.onnx", local_dir=f"{m}/sface")
print("models ok")
PY
[[ -x "$VS/bin/memguard" ]] || echo "note: $VS/bin/memguard is missing: the stage refuses to run without it"
echo "installed. Turn it on per short: studio auto \"crypto\" --mode short --style maxim --look maxim-ai"
