# termux-toolkit

Portable Termux config + AI-friendly scripts for IT / pentest / hobbyist work on the go.

## Install on a new phone

```bash
pkg install -y git
git clone <this-repo-url> ~/termux-toolkit
bash ~/termux-toolkit/install/install.sh
# Then install the Termux:API APK from F-Droid/Play (needed for sensors/camera/NFC)
```

Then open a new shell or run `exec bash -l`.

## What's here

```
termux-toolkit/
├── bin/           # user-facing commands (added to PATH via bashrc)
├── scripts/       # Python helpers used by bin/
├── dotfiles/      # bashrc, tmux.conf, gitconfig, ssh_config, termux.properties
├── install/       # install.sh (symlinks dotfiles)
├── src/           # source builds (rtl-sdr, multimon-ng, dump1090, mfoc)
├── go/            # Go-installed binaries (gobuster, ffuf, subfinder)
└── docs/          # extended notes (NFC hardware, SDR, legal)
```

## Commands (in `bin/`)

### Everyday one-shots
| Command                                | What it does                                                |
|----------------------------------------|-------------------------------------------------------------|
| `whos-here`                            | Count + list every device on local subnet (IP/MAC/vendor)   |
| `watch-wifi once\|loop [sec]\|reset`   | Snapshot LAN; diff against last run; alert on new MACs      |
| `survey <host>`                        | Deep dive on one host: ports, services, MAC, mDNS/NetBIOS   |
| `pingsweep [cidr]`                     | Just the alive hosts on a subnet (no port scan)             |
| `sniff-dns [seconds]`                  | Watch DNS queries this phone makes                          |
| `aps`                                  | Nearby wifi APs sorted by signal strength                   |
| `channels`                             | Wifi channel congestion map                                 |
| `open-port <host> <port>`              | "Is this port open?" one-liner                              |
| `cert <domain> [port]`                 | TLS cert subject/issuer/SAN/dates/fingerprint               |
| `webhead <url>`                        | HTTP headers + quick tech fingerprint                       |
| `speed`                                | Cloudflare-backed down/up bandwidth + latency               |
| `battery`                              | Battery %/status/temp one-liner                             |
| `phonestat`                            | Battery+Wifi+Cell+Storage+Memory+Load summary               |
| `qr` / `qr make <text>`                | Scan or generate a QR via phone camera                      |
| `say "text"`                           | Text-to-speech out the phone speaker                        |
| `crackit <hash>`                       | john + rockyou.txt against a hash (auto-fetches wordlist)   |

### Camera / sensors / NFC
| Command        | What it does                                                        |
|----------------|---------------------------------------------------------------------|
| `snap [front\|back]` | Take a photo → `~/photos/latest.jpg` → print path             |
| `sense list\|<sensor>\|all\|gps` | Read phone sensors as JSON                        |
| `ocr [image]`  | Tesseract OCR of latest or given image                              |
| `nfcread`      | Read NFC tag via phone NFC (Termux:API)                             |
| `nfcusb list\|poll\|mfoc\|mfcuk` | libnfc tools for USB readers (PN532, ACR122U)     |
| `key-analyze [img]` | Photo-to-bitting pin-tumbler key analysis (Pillow pipeline)    |

### Scanning / recon
| Command                          | What it does                                            |
|----------------------------------|---------------------------------------------------------|
| `nmapscan <t> [profile]`         | nmap wrapper, saves to `~/scans/`, profiles: quick/full/vuln/udp/discover |
| `rangescan <cidr>`               | Discover live hosts + top-port sweep                    |
| `wifiinfo`                       | Current wifi + nearby SSIDs + interfaces                |
| `netdebug`                       | One-shot DNS/route/gateway/latency sanity dump          |
| `usbinfo`                        | lsusb + /sys USB + dmesg tail                           |
| `ai-recon <host>`                | One-shot JSON recon bundle for AI consumption           |

### SDR
| Command                              | What it does                                        |
|--------------------------------------|-----------------------------------------------------|
| `sdr-test`                           | Verify RTL-SDR dongle                               |
| `sdr-spectrum <low> <high> [bin] [dur]` | Power scan a frequency range → CSV               |
| `adsb view\|net`                     | Aircraft tracking via RTL-SDR on 1090MHz            |

### TUI / AI surfaces
| Command                 | What it does                                                 |
|-------------------------|--------------------------------------------------------------|
| **`tk-ui`**             | **Touch-first** Textual TUI — tap categories, scripts, buttons. Args input, live output, complement chips. Best on a phone screen. |
| `tk-menu`               | Numeric picker (type a number). No mouse needed, works everywhere. |
| `tk-ai`                 | Natural language → **local Qwen 1.5B** picks a script → confirm → run |
| `tk-ai cloud`           | Same but **Claude** does the routing (needs `ANTHROPIC_API_KEY` or working `claude` CLI) |
| `tk-ai serve`/`stop`    | Launch/stop the background llama-server (local mode only)    |
| `tk-start`              | tmux layout: Claude Code on left, free toolkit shell on right |

### Credentials & payload authoring
| Command                         | What it does                                              |
|---------------------------------|-----------------------------------------------------------|
| `hashid <hash>`                 | Identify hash type + suggest `crackit --format=` value   |
| `vault init\|set\|get\|list`    | age-encrypted secret store at `~/.vault.age`              |
| `revshell <ip> <port> [lang]`   | Generate reverse-shell one-liners (bash/py/php/pwsh/…)    |
| `qrfile split <file>`           | Split file to QR codes for air-gap exfil                 |
| `qrfile reassemble <png>...`    | Rebuild a file from scanned QR images                    |

### Automation & observability
| Command                                      | What it does                                        |
|----------------------------------------------|-----------------------------------------------------|
| `cron {start\|list\|add '<expr>' <cmd>\|rm N}` | Schedule toolkit commands via cronie             |
| `notify <title> [body]`                      | Android notification (pipe stdin for body)          |
| `tk-log [show\|search <re>\|N]`              | History of every toolkit command run                |
| `intel-collect [quick\|report\|events]`      | Snapshot devices/ports/APs/phone state to SQLite + diff |
| `explain [--cloud]`                          | Pipe output here; AI narrates what you're looking at |
| `apks [user\|system\|<frag>]`                | Installed Android apps + their permissions          |

Example — nightly intel sweep with AI briefing pushed to phone + laptop:
```bash
cron start
ntfy init delporth-tk-$(openssl rand -hex 6)
# subscribe to the topic shown; then:
cron add '0 3 * * *' 'intel-collect --notify --ntfy >> ~/.intel.log 2>&1'
```
Flags:
- `--notify` → local Android notification
- `--ntfy`   → cross-device push (your phone **and** laptop browser/app)
Both imply `--explain` — the briefing is AI-narrated before it's sent.

### Meshtastic (sub-project at `meshtastic/`)
| Command                       | What it does                                            |
|-------------------------------|---------------------------------------------------------|
| `mesh status`                 | Firmware, battery, GPS, my node info                    |
| `mesh nodes`                  | Every node the mesh has heard from                      |
| `mesh send <node\|^all> <msg>`| Send a text (broadcast or DM)                           |
| `mesh chat`                   | Textual chat TUI (demo mode when no radio attached)     |
| `mesh trace <node>`           | Traceroute hops in the mesh                             |
| `mesh listen`                 | Tail incoming messages (pipe into `ntfy` for cross-device) |

Needs an external LoRa radio (T-Beam / Heltec / LILYGO / RAK) on USB-OTG.
Install: `bash ~/termux-toolkit/meshtastic/install.sh`. Full details in
[`meshtastic/README.md`](meshtastic/README.md).

### USB & payloads
| Command                                      | What it does                                           |
|----------------------------------------------|--------------------------------------------------------|
| `usb-watch`                                  | Poll lsusb, alert on plug/unplug (loop/once/reset)    |
| `usb-serial list\|connect [baud]\|send "txt"`| List USB serial devices and open picocom              |
| `usb-request <endpoint>`                     | Pop Android USB permission dialog for a device        |
| `ducky new <name>`                           | Scaffold a DuckyScript payload in `payloads/duckyscript/` |
| `ducky convert <file> digispark\|arduino-leo\|flipper\|raw` | Convert DuckyScript to target firmware/sketch |
| `ducky send-flipper <file>`                  | Pipe a BadUSB payload to an attached Flipper (serial) |
| `ducky examples`                             | DuckyScript cheat-sheet                               |

> **Rubber-ducky reality check:** non-rooted Android **cannot** act as a USB HID
> keyboard itself (kernel USB gadget mode is locked). This toolkit makes the
> phone the *author + flasher + remote controller* for a cheap HID device
> (Digispark, Arduino Leonardo, Flipper Zero).

### Threat intel
| Command                       | What it does                                                |
|-------------------------------|-------------------------------------------------------------|
| `zeroday`                     | CISA KEV (actively exploited) + recent high-sev NVD CVEs    |
| `zeroday --topic linux`       | Filter by vendor/product/keyword                            |
| `zeroday --cvss 9 --days 30`  | Window + severity tuning                                    |
| `zeroday watch`               | Only show items new since last run (persisted state)        |

### Anonymity (Termux-scoped — see `docs/anon.md` for full-phone options)
| Command                 | What it does                                                 |
|-------------------------|--------------------------------------------------------------|
| `anon on\|off\|status\|newip` | Route Termux via Tor; rotate exit node                 |
| `eval "$(anon env)"`    | Export http/https/all_proxy for this shell                   |
| `vpn list\|up\|down\|status`  | WireGuard/OpenVPN profiles from `~/vpn/`               |
| `exit-ip [tor]`         | IP + geo + ISP as seen by the world                          |
| `dns-leak [tor]`        | Which DNS resolvers your traffic actually hits               |
| `useragent`             | Random realistic browser UA                                  |
| `scrub [go]`            | Dry-run / wipe local traces (bash history, pip cache, …)     |

**Engine:** llama.cpp (CPU, NEON) built in `src/llama.cpp/`.
**Model:** Qwen 2.5 1.5B Instruct Q4_K_M at `models/qwen2.5-1.5b-instruct-q4_k_m.gguf` (~1GB, gitignored — re-download on new phone).
First boot takes ~15s (model load into RAM). Subsequent queries respond in <1s.
In the TUI: type what you want (e.g. *"how many devices are on my wifi"*), model
returns which script to run, press Enter to confirm or `e` to edit.
Special inputs: `help`, `scripts`, `!raw <cmd>`, `reset`, `stop`, `quit`.

## Quality-of-life

- `tk` → cd to toolkit dir
- `tk-help` → show this README
- `j <partial-path>` → cd by frecency (zoxide)
- `Ctrl-R` → fuzzy history search (fzf)
- `ls` → eza with icons + git info
- `cat` → bat with syntax highlighting
- Prompt shows git branch + exit code colouring
- Tmux prefix is `Ctrl-a` with `|` and `-` for splits
- SSH: `ssh phone` reaches `hendrik@100.107.246.55`

## Hardware notes

- **RTL-SDR dongle** — plug into USB-OTG adapter. Needs the *RTL-SDR Driver* APK
  (from F-Droid) to handle Android USB permissions, then run `rtl_tcp` from that
  app; `rtl_test`/`rtl_fm`/`rtl_power` in Termux will attach to it.
- **PN532 / ACR122U NFC reader** — USB-OTG, see `docs/nfc.md`.
- **Flipper Zero** — connect via USB, expose as serial in Termux; see `docs/nfc.md`.
- **Camera** — needs *Termux:API* APK. On first run Android will prompt for camera
  permission (grant it to the API app, not Termux itself).

## Legal

Licensed **MIT** with an explicit **authorised-use notice** (see [`LICENSE`](LICENSE)).
These tools are for your own networks, consented engagements, CTFs, hobby/learning.
Physical key analysis is for keys you own or are authorised to decode.

## For AI agents

A comprehensive handoff doc lives at [`AGENTS.md`](AGENTS.md) (also mirrored as
`CLAUDE.md` for Claude Code sessions). It covers the architecture, every script's
non-obvious behaviour, Android non-root constraints, state locations, dependency
origins, workarounds, and how to extend the toolkit.
