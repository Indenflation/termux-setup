# Meshtastic sub-project

LoRa mesh messaging, treated as its own tool inside the termux-toolkit.
Auto-loaded by `tk-ui` and `tk-menu` when this directory exists.

## Hardware

Meshtastic needs an external LoRa radio attached via USB-OTG. Known-good:

| Device | Chipset / notes |
|---|---|
| **LILYGO T-Beam** (SX1262) | GPS + battery + USB-C — phone can charge off it |
| **Heltec V3 / WiFi LoRa 32** | Cheap, USB-C, OLED |
| **LILYGO T-Deck** | Has keyboard + screen, acts standalone |
| **RAK WisBlock** | Modular |
| **Seeed WIO Tracker** | Compact, GPS |

Flash the official **Meshtastic firmware** first (via `meshtastic --port /dev/ttyACM0 --firmware-url …` or the web flasher on a laptop).

## Install on this phone

```bash
bash ~/termux-toolkit/meshtastic/install.sh
# Plug in your radio via USB-OTG, then:
usb-request /dev/bus/usb/001/00X    # grant Android permission
mesh status
```

## Commands

| | |
|---|---|
| `mesh status` | Firmware version, battery, channel, GPS, my node info |
| `mesh nodes` | Everyone the mesh has heard from (nodeId, name, rssi, last-seen) |
| `mesh send <node\|^all> <msg>` | Send a text message |
| `mesh chat` | Full-screen Textual chat TUI |
| `mesh trace <node>` | Traceroute hops in the mesh |
| `mesh info` | Config + keys of attached device |
| `mesh listen` | Tail incoming messages to stdout (plus ntfy push if configured) |

## Pattern

Same auto-merge as `root/` — `tk-ui` and `tk-menu` load
`meshtastic/manifest.json` when present and run scripts out of
`meshtastic/bin/` with the same lookup fallback. Nothing in the main
toolkit depends on meshtastic being installed.
