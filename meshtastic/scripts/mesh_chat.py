#!/usr/bin/env python3
"""
mesh chat — Textual TUI for Meshtastic.

Layout:
  ┌───────────────┬─────────────────────────────┐
  │ Nodes         │ History                     │
  │ (tap to DM)   │                             │
  ├───────────────┤                             │
  │ Channel chips │                             │
  └───────────────┴─────────────────────────────┘
  │ > type here                        [ Send ] │
  └─────────────────────────────────────────────┘

If no radio is attached we render the same layout in DEMO mode — useful for
developing the UI without hardware.
"""
from __future__ import annotations
import sys, threading, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from textual.app import App, ComposeResult
from textual.screen import Screen
from textual.widgets import Header, Footer, Input, Button, Static, Label, RichLog, ListView, ListItem
from textual.containers import Horizontal, Vertical
from textual.binding import Binding


CSS = """
Screen        { background: $surface; }
#banner       { height: 3; padding: 1 2; background: $primary; color: $text; text-style: bold; }
#main         { height: 1fr; }
#left-pane    { width: 30%; border: solid $primary; }
#history      { border: solid $primary; height: 1fr; margin: 0 1 0 0; }
#input-row    { height: 3; padding: 0 1; }
#input-row Input { width: 1fr; }
#input-row Button { margin-left: 1; }
.chip         { height: 3; margin: 0 1; min-width: 8; }
"""


class MeshChat(App):
    CSS = CSS
    TITLE = "mesh chat"
    SUB_TITLE = "Meshtastic"
    BINDINGS = [Binding("ctrl+c", "quit", "quit"), Binding("escape", "quit", "quit")]

    iface = None
    demo = False
    recipient: str | None = None  # None = broadcast

    def compose(self) -> ComposeResult:
        yield Static("mesh chat — ^all (broadcast)", id="banner")
        with Horizontal(id="main"):
            with Vertical(id="left-pane"):
                yield Label("Nodes")
                yield ListView(id="nodes")
                yield Label("Channels")
                yield ListView(id="channels")
            yield RichLog(id="history", wrap=True, highlight=True, markup=True)
        with Horizontal(id="input-row"):
            yield Input(placeholder="type a message, Enter to send")
            yield Button("Send", variant="success", id="send")
            yield Button("^all", variant="default", id="broadcast")
        yield Footer()

    def on_mount(self) -> None:
        self.log_history("[dim]connecting to radio...[/]")
        try:
            from mesh_common import connect
            self.iface = connect()
            self.log_history(f"[green]connected: {self.iface.devPath}[/]")
            self.populate_nodes()
            self.subscribe_incoming()
        except SystemExit as e:
            self.demo = True
            self.log_history(f"[yellow]DEMO mode — no radio connected[/]\n[dim]{e}[/]")
            self.populate_demo()

    def log_history(self, msg: str) -> None:
        try:
            self.query_one("#history", RichLog).write(msg)
        except Exception:
            pass

    def _slug(self, nid: str) -> str:
        """Textual widget ids can't contain '!' — produce a safe slug and map it back."""
        safe = nid.lstrip("!").replace(":", "_")
        self._nid_by_slug[safe] = nid
        return f"n-{safe}"

    def populate_nodes(self) -> None:
        lv = self.query_one("#nodes", ListView)
        lv.clear()
        self._nid_by_slug = {}
        nodes = (self.iface.nodes or {}) if self.iface else {}
        for nid, n in nodes.items():
            user = n.get("user", {})
            name = user.get("shortName") or nid
            lv.append(ListItem(Label(f"{name}  {nid}"), id=self._slug(nid)))

    def populate_demo(self) -> None:
        lv = self.query_one("#nodes", ListView)
        lv.clear()
        self._nid_by_slug = {}
        for nid, name in (("!aabbccdd", "Alice"), ("!11223344", "Bob"), ("!deadbeef", "Carol")):
            lv.append(ListItem(Label(f"{name}  {nid}"), id=self._slug(nid)))
        self.log_history("[dim][!aabbccdd Alice] welcome to the demo![/]")
        self.log_history("[dim][!11223344 Bob] (type here and Send — it won't go out)[/]")

    def subscribe_incoming(self) -> None:
        try:
            from pubsub import pub
            def on_recv(packet, interface):
                d = packet.get("decoded", {})
                if d.get("portnum") != "TEXT_MESSAGE_APP": return
                frm = packet.get("fromId", "?")
                txt = d.get("text", "")
                self.call_from_thread(self.log_history, f"[bold cyan]{frm}[/] {txt}")
            pub.subscribe(on_recv, "meshtastic.receive")
        except Exception as e:
            self.log_history(f"[yellow]pubsub unavailable: {e}[/]")

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        item_id = event.item.id or ""
        if item_id.startswith("n-"):
            slug = item_id[2:]
            self.recipient = getattr(self, "_nid_by_slug", {}).get(slug, slug)
            self.query_one("#banner", Static).update(f"mesh chat — DM {self.recipient}")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "send":
            self.send_from_input()
        elif event.button.id == "broadcast":
            self.recipient = None
            self.query_one("#banner", Static).update("mesh chat — ^all (broadcast)")

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self.send_from_input()

    def send_from_input(self) -> None:
        inp = self.query_one(Input)
        text = inp.value.strip()
        if not text: return
        inp.value = ""
        tag = f"-> {self.recipient}" if self.recipient else "-> ^all"
        self.log_history(f"[dim]{tag}[/] {text}")
        if self.demo: return
        try:
            if self.recipient:
                self.iface.sendText(text, destinationId=self.recipient)
            else:
                self.iface.sendText(text)
        except Exception as e:
            self.log_history(f"[red]send failed: {e}[/]")


def main():
    MeshChat().run()


if __name__ == "__main__":
    main()
