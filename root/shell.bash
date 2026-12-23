# Sourced by dotfiles/bashrc on rooted phones only (marker: ~/.tk-root)
export PATH="$HOME/termux-toolkit/root/bin:$PATH"
# First Termux window: keep the repo synced and show tk-menu full screen in tmux.
# Quitting the menu leaves a normal shell. Set TK_NO_MENU=1 to skip.
if [ -z "${TMUX:-}" ] && [ -z "${TK_NO_MENU:-}" ] && [ -z "${SSH_CONNECTION:-}" ] && command -v tmux >/dev/null; then
  (tk-sync watch >/dev/null 2>&1 &)
  if ! tmux list-clients -t menu 2>/dev/null | grep -q .; then
    tmux new-session -A -s menu 'tk-menu; exec bash -l'
  fi
fi
