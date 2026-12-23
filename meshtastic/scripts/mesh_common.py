"""Shared helpers for the meshtastic sub-project."""
from __future__ import annotations
import glob
import sys
from pathlib import Path


def find_port(hint: str | None = None) -> str | None:
    """Return the first likely LoRa radio serial port, or None.

    Order:
      1. Explicit hint argument (passed through if it looks like a path)
      2. $MESH_PORT env var
      3. First /dev/ttyACM*, then /dev/ttyUSB*
    """
    import os
    if hint and Path(hint).exists():
        return hint
    env = os.environ.get("MESH_PORT")
    if env and Path(env).exists():
        return env
    for pat in ("/dev/ttyACM*", "/dev/ttyUSB*"):
        hits = sorted(glob.glob(pat))
        if hits:
            return hits[0]
    return None


def connect(port: str | None = None, timeout: int = 10):
    """Return a connected SerialInterface, or raise with a helpful message.

    Raises SystemExit if there's no radio to connect to — callers can catch
    this to render a friendly 'no radio attached' UI.
    """
    from meshtastic.serial_interface import SerialInterface
    p = find_port(port)
    if not p:
        raise SystemExit(
            "No LoRa radio found on USB serial.\n"
            "Plug via OTG, then: usb-request /dev/bus/usb/001/XXX\n"
            "Or set MESH_PORT=/dev/ttyACMx"
        )
    try:
        iface = SerialInterface(devPath=p, connectNow=True)
    except Exception as e:
        raise SystemExit(f"Could not open {p}: {e}")
    return iface
