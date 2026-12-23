"""Headless smoke test for tk-ui: mount, navigate, run.

Uses Textual's Pilot (app.run_test) — no real TTY needed.
"""
import asyncio, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from tk_ui import TKApp, CategoriesScreen, ScriptsScreen, RunScreen


async def main():
    app = TKApp()
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        assert isinstance(app.screen, CategoriesScreen), f"got {type(app.screen)}"
        assert app.manifest, "manifest not loaded"
        assert "mesh" in app.manifest["categories"], "mesh category missing from merged manifest"
        assert "mesh" in app.manifest["scripts"], "mesh script missing"
        assert "recon" in app.manifest["categories"]

        # Enumerate buttons by querying the active screen directly.
        screen_buttons = [b.id for b in app.screen.query("Button")]
        assert "cat-recon" in screen_buttons, f"cat-recon tile missing; have: {screen_buttons}"
        assert "cat-mesh"  in screen_buttons, f"cat-mesh tile missing;  have: {screen_buttons}"

        # Direct nav by invoking the Screen's handler — simulate a user tap.
        class _FakeEvent:
            class button:
                id = "cat-recon"
        app.screen.on_button_pressed(_FakeEvent())
        await pilot.pause()
        assert isinstance(app.screen, ScriptsScreen), f"nav to recon failed: {type(app.screen)}"

        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, CategoriesScreen), f"back failed: {type(app.screen)}"

        print("PASS — tk-ui mounts, merged manifest contains mesh sub-project, nav works")


if __name__ == "__main__":
    asyncio.run(main())
