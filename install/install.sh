#!/data/data/com.termux/files/usr/bin/bash
# termux-toolkit installer — symlinks dotfiles into $HOME, writes extra config
set -euo pipefail

TK="$HOME/termux-toolkit"
backup() {
  if [ -e "$1" ] && [ ! -L "$1" ]; then
    mv "$1" "$1.pre-tk.$(date +%s)"
  fi
  return 0
}

mkdir -p "$HOME/.termux" "$HOME/.ssh" "$HOME/photos" "$HOME/scans" "$HOME/sdr"
chmod 700 "$HOME/.ssh"

# Dotfiles: backup existing, then symlink
for entry in \
  ".bashrc|dotfiles/bashrc" \
  ".bash_profile|dotfiles/bash_profile" \
  ".gitconfig|dotfiles/gitconfig" \
  ".tmux.conf|dotfiles/tmux.conf" \
  ".termux/termux.properties|dotfiles/termux.properties" \
  ".ssh/config|dotfiles/ssh_config"
do
  target="${entry%%|*}"; src="${entry##*|}"
  dst="$HOME/$target"
  backup "$dst"
  ln -sfn "$TK/$src" "$dst"
  echo "linked $target -> $TK/$src"
done

chmod 600 "$HOME/.ssh/config"
chmod +x "$TK/bin/"*

# Rooted phones: re-apply the root-only part (see root/README.md)
if [ -f "$HOME/.tk-root" ]; then bash "$TK/root/install.sh"; fi

# Reload termux settings if we're inside termux
command -v termux-reload-settings >/dev/null && termux-reload-settings || true

echo
echo "Done. Open a new shell (or 'exec bash -l') to pick up PATH + prompt."
echo "Install companion APK:  Termux:API  (needed for snap, sense, nfcread, wifi-*)"
