#!/bin/sh
# Build a folder you can copy to a USB stick and install in a school with NO internet.
# Run this ONCE on a PC with internet:   tools/make-offline-bundle.sh [outdir] [model]
# It collects: the app, Python wheels for requirements.txt (Windows + Linux), and the Ollama model files
# (if Ollama is installed here and the model was pulled). Python and Ollama installers must be added by hand
# (links are printed at the end) because their licences/versions are your choice.
OUT="${1:-sana-offline}"; MODEL="${2:-qwen3:14b}"
mkdir -p "$OUT/app" "$OUT/wheels" "$OUT/models"
git ls-files 2>/dev/null | grep -v '^textbooks/' | while read f; do mkdir -p "$OUT/app/$(dirname "$f")"; cp "$f" "$OUT/app/$f"; done
[ -d textbooks ] && cp -r textbooks "$OUT/app/"
for plat in win_amd64 manylinux2014_x86_64; do
  python3 -m pip download -q -r requirements.txt -d "$OUT/wheels" --only-binary=:all: --platform $plat --python-version 3.11 || echo "(some wheels unavailable for $plat)"
done
if command -v ollama >/dev/null 2>&1; then
  ollama pull "$MODEL" && ollama pull bge-m3
  SRC="${OLLAMA_MODELS:-$HOME/.ollama/models}"
  [ -d "$SRC" ] && cp -r "$SRC" "$OUT/models/ollama-models" && echo "Copied Ollama models: on the school server copy to its OLLAMA_MODELS folder."
else
  echo "Ollama not found here: pull the model on any PC and copy its models folder into $OUT/models/"
fi
cp tools/offline-install.ps1 "$OUT/INSTALL.ps1" 2>/dev/null
echo "Bundle ready: $OUT"; echo "Add by hand: Python 3.11+ installer (python.org) and OllamaSetup.exe (ollama.com) into $OUT/"
