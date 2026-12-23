#!/data/data/com.termux/files/usr/bin/bash
# Download the Qwen 2.5 1.5B Instruct Q4 GGUF model for tk-ai.
# Run on first clone (model is ~1GB, gitignored).
set -euo pipefail
TK="$HOME/termux-toolkit"
mkdir -p "$TK/models"
cd "$TK/models"
F="qwen2.5-1.5b-instruct-q4_k_m.gguf"
URL="https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/$F"
if [ -f "$F" ]; then
  echo "already have $F — delete to re-fetch"
  exit 0
fi
echo "fetching $F (~1GB) ..."
curl -L --fail --progress-bar -o "$F" "$URL"
echo "done: $(du -h "$F" | awk '{print $1}')"
