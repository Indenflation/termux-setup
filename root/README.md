# root/ — rooted phones only

Everything here needs root (Magisk) and stays inactive on other phones.
It is switched on per device by the marker file `~/.tk-root`, which `root/install.sh` creates.

```bash
bash ~/termux-toolkit/install/install.sh      # normal toolkit
bash ~/termux-toolkit/root/install.sh         # then this, on a rooted phone
```

| Path | Purpose |
|---|---|
| `root/bin/` | root-only commands, on PATH only when `~/.tk-root` exists |
| `root/manifest.json` | same format as `scripts/manifest.json`; `tk-menu` merges it in |
| `root/shell.bash` | sourced by `dotfiles/bashrc`: PATH, auto-sync, opens `tk-menu` in tmux |
| `root/kali-enter` | runs as root: mounts and enters the Kali chroot in `/data/local/kali` |

**Rule:** if a script calls `su`, it belongs here. Scripts in the main `bin/` must work without root.
