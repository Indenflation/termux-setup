#!/data/data/com.termux/files/usr/bin/bash
# root/install.sh — switch on the root-only part of the toolkit on this phone
set -euo pipefail
TK="$HOME/termux-toolkit"
touch "$HOME/.tk-root"
chmod +x "$TK/root/bin/"*
# Own copy of termux.properties: full screen on this phone only
rm -f "$HOME/.termux/termux.properties"
{ cat "$TK/dotfiles/termux.properties"; echo "fullscreen = true"; } > "$HOME/.termux/termux.properties"
printf 'background=#000000\nforeground=#ffffff\ncursor=#ffffff\n' > "$HOME/.termux/colors.properties"
command -v termux-reload-settings >/dev/null && termux-reload-settings || true
echo "Root tools on. Open a new Termux session."
