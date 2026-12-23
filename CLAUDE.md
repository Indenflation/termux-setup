# Claude context for termux-setup

**Full project handoff:** read `AGENTS.md` at the repo root first.

## Quick facts
- Mobile toolkit on Termux (Android, aarch64, non-root)
- User: `delporth` (pentester/IT/hobbyist), on a Galaxy Z Flip 6
- All commands in `bin/`, categorized in `scripts/manifest.json`
- Two AI surfaces: `tk-ai` (local Qwen or Claude) + `tk-menu` (hierarchical)

## When editing
- Adding a script? → `bin/<name>` + entry in `scripts/manifest.json` + README row
- Respect Android non-root limits (no monitor mode, no WG/OVPN, no MAC change — see AGENTS.md §2)
- Scripts must preserve confirmation step; nothing auto-fires destructively

## State files (runtime, gitignored outside `~/termux-toolkit/`)
`~/photos` `~/scans` `~/sdr` `~/vpn` `~/.tor` `~/.tk-ai.{pid,log}` `~/.vpn.state`

## Reading first
1. `AGENTS.md` — scope, constraints, extension patterns
2. `scripts/manifest.json` — authoritative script catalog
3. `README.md` — user-facing tables
