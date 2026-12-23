"""Headless smoke test for mesh chat in demo mode (no radio attached)."""
import asyncio, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from mesh_chat import MeshChat
from textual.widgets import Input, RichLog, ListView, Static


async def main():
    app = MeshChat()
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        # on_mount tries to connect — should fall through to demo mode
        assert app.demo is True, f"expected demo mode (no radio), got demo={app.demo}"

        # Demo nodes should be populated
        nodes = app.query_one("#nodes", ListView)
        node_ids = [item.id for item in nodes.children]
        assert "n-aabbccdd" in node_ids, f"demo node missing, have: {node_ids}"
        assert "n-11223344" in node_ids
        assert "n-deadbeef" in node_ids

        # History should contain the demo welcome messages
        hist = app.query_one("#history", RichLog)
        rendered = "\n".join(str(line) for line in hist.lines)
        assert "DEMO" in rendered or "welcome" in rendered.lower(), \
            f"demo banner missing from history:\n{rendered[:300]}"

        # Simulate selecting a node (tap)
        class _Sel:
            class item:
                id = "n-aabbccdd"
        app.on_list_view_selected(_Sel())
        await pilot.pause()
        banner = app.query_one("#banner", Static)
        assert "!aabbccdd" in str(banner.render()), f"recipient banner didn't update: {banner.renderable}"

        # Type a message and hit send
        inp = app.query_one(Input)
        inp.value = "hello from the test harness"
        app.send_from_input()
        await pilot.pause()

        rendered = "\n".join(str(line) for line in hist.lines)
        assert "hello from the test harness" in rendered, \
            f"sent message didn't appear in history:\n{rendered[-400:]}"
        assert "-> !aabbccdd" in rendered, f"DM tag missing:\n{rendered[-400:]}"
        assert inp.value == "", "input wasn't cleared after send"

        # Switch back to broadcast
        class _BC:
            class button:
                id = "broadcast"
        app.on_button_pressed(_BC())
        await pilot.pause()
        assert "^all" in str(banner.render()), f"broadcast banner not restored: {banner.renderable}"

        print("PASS — mesh chat mounts in demo mode, nodes load, DM targeting works, send/clear works")


if __name__ == "__main__":
    asyncio.run(main())
