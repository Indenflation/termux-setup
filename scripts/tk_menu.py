#!/usr/bin/env python3
"""
tk-menu — hierarchical TUI browser for the toolkit.

Flow:
  Categories → Scripts in that category → Pick one → Prompt for args → Run
  After run: show "complement" scripts (natural next steps) and loop back.

No AI needed — pure manifest-driven. Works offline, blazing fast.
"""
import json, os, sys, shlex, subprocess
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Prompt

TK = Path(os.environ.get("TK_HOME", Path.home() / "termux-toolkit"))
BIN = TK / "bin"
MANIFEST = TK / "scripts" / "manifest.json"
# Root-only tools live apart in root/ and show up only on phones marked with ~/.tk-root
ROOT = TK / "root"
ROOTED = (Path.home() / ".tk-root").exists()
# Always-on sub-projects (auto-merge if their manifest.json exists)
SUBPROJECTS = [TK / "meshtastic"]

console = Console()


def load_manifest():
    with open(MANIFEST) as f:
        m = json.load(f)
    if ROOTED and (ROOT / "manifest.json").exists():
        with open(ROOT / "manifest.json") as f:
            extra = json.load(f)
        m["categories"].update(extra.get("categories", {}))
        m["scripts"].update(extra.get("scripts", {}))
    for sp in SUBPROJECTS:
        if (sp / "manifest.json").exists():
            with open(sp / "manifest.json") as f:
                extra = json.load(f)
            m["categories"].update(extra.get("categories", {}))
            m["scripts"].update(extra.get("scripts", {}))
    return m


def pick(options: list[tuple[str, str]], title: str, allow_back=True, allow_quit=True) -> str | None:
    """Show a numbered picker. Returns the key of the choice, or None for back/quit."""
    t = Table(title=title, show_header=False, title_style="bold cyan", padding=(0, 1))
    t.add_column(style="bold yellow", justify="right")
    t.add_column(style="cyan")
    t.add_column(style="white")
    for i, (k, desc) in enumerate(options, 1):
        t.add_row(str(i), k, desc)
    if allow_back:
        t.add_row("b", "", "[dim]back[/]")
    if allow_quit:
        t.add_row("q", "", "[dim]quit[/]")
    console.print(t)
    while True:
        ans = Prompt.ask("[bold]pick[/]").strip().lower()
        if ans == "q" and allow_quit:
            return "__quit__"
        if ans == "b" and allow_back:
            return "__back__"
        if ans.isdigit():
            idx = int(ans) - 1
            if 0 <= idx < len(options):
                return options[idx][0]
        console.print("[red]invalid[/]")


def resolve_bin(name: str) -> Path:
    if ROOTED and (ROOT / "bin" / name).exists():
        return ROOT / "bin" / name
    for sp in SUBPROJECTS:
        p = sp / "bin" / name
        if p.exists():
            return p
    return BIN / name


def run_script(name: str, manifest: dict) -> int:
    script_path = resolve_bin(name)
    meta = manifest["scripts"].get(name, {})
    args_hint = meta.get("args", "")
    desc = meta.get("desc", "")

    console.print(Panel.fit(
        f"[bold cyan]{name}[/] — {desc}\n[dim]usage:[/] {name} {args_hint}",
        border_style="cyan"))
    raw = Prompt.ask("[bold]args[/] (blank to run as-is, [red]c[/] cancel)",
                     default="", show_default=False).strip()
    if raw.lower() == "c":
        return -1
    try:
        argv = [str(script_path), *shlex.split(raw)] if raw else [str(script_path)]
    except ValueError as e:
        console.print(f"[red]bad quoting: {e}[/]")
        return -1
    console.rule(style="green")
    try:
        rc = subprocess.run(argv, check=False).returncode
    except FileNotFoundError:
        console.print(f"[red]not found: {argv[0]}[/]")
        return -1
    console.rule(style="green")
    if rc != 0:
        console.print(f"[yellow]exit {rc}[/]")
    return rc


def complement_loop(name: str, manifest: dict):
    """After running a script, offer its complements until the user bows out."""
    while True:
        meta = manifest["scripts"].get(name, {})
        complements = [c for c in meta.get("complements", []) if c in manifest["scripts"]]
        if not complements:
            return
        opts = [(c, manifest["scripts"][c].get("desc", "")) for c in complements]
        console.print()
        console.print(Panel.fit(
            "[bold]Natural next steps[/] — pick one to chain, [dim]b[/] back, [dim]q[/] quit",
            border_style="magenta"))
        choice = pick(opts, title=f"complements for {name}")
        if choice in ("__back__", "__quit__", None):
            return
        run_script(choice, manifest)
        name = choice


def main():
    if not MANIFEST.exists():
        console.print(f"[red]manifest missing: {MANIFEST}[/]")
        sys.exit(2)

    # banner
    console.print(Panel.fit(
        "[bold cyan]tk-menu[/] — browse toolkit by category\n"
        "[dim]pick a category → script → run → chain through complements[/]",
        border_style="cyan"))

    while True:
        m = load_manifest()  # reload, so synced changes appear without a restart
        cats = m["categories"]
        opts = [(k, v["title"]) for k, v in cats.items()]
        cat_key = pick(opts, title="Categories", allow_back=False)
        if cat_key == "__quit__":
            return
        cat = cats[cat_key]
        console.print(Panel.fit(cat["blurb"], border_style="yellow"))

        # show scripts in this category
        script_opts = []
        for s in cat["scripts"]:
            d = m["scripts"].get(s, {}).get("desc", "")
            script_opts.append((s, d))
        script_key = pick(script_opts, title=f"{cat['title']} — scripts")
        if script_key == "__quit__":
            return
        if script_key == "__back__":
            continue

        rc = run_script(script_key, m)
        if rc != -1:
            complement_loop(script_key, m)


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        console.print()
