#!/usr/bin/env python3
"""
tk-ui — touch-friendly Textual TUI for the toolkit.

Screens:
  CategoriesScreen → ScriptsScreen → RunScreen
      ↑__________________________________|   (back navigation)

Every list item and button is tappable. Works with keyboard (arrows + enter)
or a phone touch screen (Termux translates taps to xterm mouse events).
"""
import json, os, shlex, subprocess
from pathlib import Path

from textual.app import App, ComposeResult
from textual.screen import Screen
from textual.widgets import Header, Footer, Button, Static, Input, ListView, ListItem, Label, RichLog
from textual.containers import Vertical, Horizontal, ScrollableContainer, Grid
from textual.binding import Binding

TK = Path(os.environ.get("TK_HOME", Path.home() / "termux-toolkit"))
BIN = TK / "bin"
MANIFEST = TK / "scripts" / "manifest.json"
# Sub-projects auto-merge when present. root/ is gated on ~/.tk-root; others
# are always on if the subdir has a manifest.json.
ROOT = TK / "root"
ROOTED = (Path.home() / ".tk-root").exists()
SUBPROJECTS = [TK / "meshtastic"]  # add more here as they ship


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


def resolve_bin(name: str) -> Path:
    """Prefer root/bin override when rooted, then each sub-project's bin/, else main bin/."""
    if ROOTED and (ROOT / "bin" / name).exists():
        return ROOT / "bin" / name
    for sp in SUBPROJECTS:
        p = sp / "bin" / name
        if p.exists():
            return p
    return BIN / name


CSS = """
Screen { background: $surface; }
#banner { height: 3; padding: 1 2; background: $primary; color: $text; text-style: bold; }
.panel { padding: 1 2; }
.tile  { height: 5; margin: 1 1; }
#cat-grid { grid-size: 2; grid-gutter: 1 1; padding: 1 2; }
#script-list ListItem { padding: 1 2; height: 3; }
#script-list ListItem.--highlight { background: $accent; }
.chip  { height: 3; margin: 0 1; min-width: 12; }
#output { border: solid $primary; height: 1fr; margin: 0 2 1 2; }
#args   { margin: 1 2; }
#run-row Button { margin: 0 1; }
.complement-row { height: auto; padding: 0 2 1 2; }
.help { color: $text-muted; padding: 0 2; }
"""


class CategoriesScreen(Screen):
    BINDINGS = [Binding("q", "quit", "quit"), Binding("escape", "quit", "quit")]

    def compose(self) -> ComposeResult:
        yield Static("tk-ui — pick a category", id="banner")
        yield Static("tap a tile  (or arrows + enter)", classes="help")
        with Grid(id="cat-grid"):
            m = self.app.manifest
            for key, cat in m["categories"].items():
                yield Button(f"{cat['title']}\n[dim]{len(cat['scripts'])} scripts[/]",
                             id=f"cat-{key}", variant="primary", classes="tile")
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id and event.button.id.startswith("cat-"):
            key = event.button.id[4:]
            self.app.push_screen(ScriptsScreen(key))


class ScriptsScreen(Screen):
    BINDINGS = [Binding("escape", "app.pop_screen", "back"), Binding("b", "app.pop_screen", "back"),
                Binding("q", "quit", "quit")]

    def __init__(self, cat_key: str):
        super().__init__()
        self.cat_key = cat_key

    def compose(self) -> ComposeResult:
        cat = self.app.manifest["categories"][self.cat_key]
        yield Static(f"{cat['title']}", id="banner")
        yield Static(cat["blurb"], classes="help")
        items = []
        for s in cat["scripts"]:
            meta = self.app.manifest["scripts"].get(s, {})
            items.append(ListItem(Label(f"[b]{s}[/]  —  {meta.get('desc','')}"), id=f"s-{s}"))
        yield ListView(*items, id="script-list")
        with Horizontal(classes="panel"):
            yield Button("◀  back", id="back", variant="default")
        yield Footer()

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        item_id = event.item.id or ""
        if item_id.startswith("s-"):
            self.app.push_screen(RunScreen(item_id[2:]))

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "back":
            self.app.pop_screen()


class RunScreen(Screen):
    BINDINGS = [Binding("escape", "app.pop_screen", "back"), Binding("b", "app.pop_screen", "back"),
                Binding("q", "quit", "quit"), Binding("ctrl+r", "run", "run")]

    def __init__(self, script_name: str):
        super().__init__()
        self.script_name = script_name
        self.meta = self.app.manifest["scripts"].get(script_name, {})

    def compose(self) -> ComposeResult:
        yield Static(f"▶  {self.script_name}", id="banner")
        yield Static(f"{self.meta.get('desc','')}", classes="help")
        yield Static(f"[dim]usage:[/] {self.script_name} {self.meta.get('args','')}", classes="help")
        yield Input(placeholder="args (leave blank to run as-is)", id="args")
        with Horizontal(id="run-row", classes="panel"):
            yield Button("▶ Run", id="run", variant="success")
            yield Button("🔍 Explain last", id="explain", variant="default")
            yield Button("◀ Back", id="back", variant="default")
        yield RichLog(id="output", wrap=False, highlight=True, markup=True)
        yield Static("Complements:", classes="help")
        with Horizontal(classes="complement-row") as row:
            row.border_title = None
            for c in self.meta.get("complements", []) or []:
                if c in self.app.manifest["scripts"]:
                    yield Button(f"→ {c}", id=f"c-{c}", variant="warning", classes="chip")
        yield Footer()

    def action_run(self) -> None:
        self.run_script()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self.run_script()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id or ""
        if bid == "run":
            self.run_script()
        elif bid == "back":
            self.app.pop_screen()
        elif bid == "explain":
            self.explain_last()
        elif bid.startswith("c-"):
            self.app.pop_screen()
            self.app.push_screen(RunScreen(bid[2:]))

    def run_script(self) -> None:
        log = self.query_one("#output", RichLog)
        args_raw = self.query_one("#args", Input).value.strip()
        try:
            argv = shlex.split(args_raw) if args_raw else []
        except ValueError as e:
            log.write(f"[red]bad quoting: {e}[/]")
            return
        path = resolve_bin(self.script_name)
        if not path.exists():
            log.write(f"[red]not found: {path}[/]")
            return
        log.clear()
        log.write(f"[cyan]$ {self.script_name} {args_raw}[/]")
        try:
            p = subprocess.run([str(path), *argv], capture_output=True, text=True, timeout=600)
            if p.stdout:
                log.write(p.stdout.rstrip())
            if p.stderr:
                log.write(f"[yellow]{p.stderr.rstrip()}[/]")
            log.write(f"[dim]exit {p.returncode}[/]")
            self.app.last_output = (p.stdout or "") + (p.stderr or "")
        except subprocess.TimeoutExpired:
            log.write("[red]timed out after 600s[/]")
        except Exception as e:
            log.write(f"[red]error: {e}[/]")

    def explain_last(self) -> None:
        log = self.query_one("#output", RichLog)
        text = getattr(self.app, "last_output", "") or ""
        if not text.strip():
            log.write("[yellow]nothing to explain — run something first[/]")
            return
        log.write("[cyan]--- AI briefing ---[/]")
        try:
            p = subprocess.run(["explain"], input=text, capture_output=True, text=True, timeout=120)
            if p.stdout:
                log.write(p.stdout.rstrip())
            if p.returncode != 0 and p.stderr:
                log.write(f"[red]{p.stderr.rstrip()}[/]")
        except Exception as e:
            log.write(f"[red]explain failed: {e}[/]")


class TKApp(App):
    CSS = CSS
    TITLE = "tk-ui — termux toolkit"
    SUB_TITLE = "tap-driven"
    manifest: dict
    last_output: str = ""

    def on_mount(self) -> None:
        self.manifest = load_manifest()
        self.push_screen(CategoriesScreen())


def main():
    if not MANIFEST.exists():
        raise SystemExit(f"manifest missing: {MANIFEST}")
    TKApp().run()


if __name__ == "__main__":
    main()
