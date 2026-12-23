# AGENTS.md — handoff for AIs working on termux-setup

You are picking up a solo-dev mobile toolkit. Read this end-to-end before doing anything structural; most of the design rationale lives here, not in code comments.

## 0. One-paragraph pitch

`termux-setup` is a portable, AI-driveable toolkit that turns a Termux session on an Android phone into a mobile IT / pentest / SDR / anonymity station. Everything lives under `~/termux-toolkit/` and is reproducible from a single `git clone` + `install/install.sh`. Scripts are grouped by category in `scripts/manifest.json`. Two agent surfaces drive them: `tk-ai` (natural language → script via local Qwen 1.5B or Claude API) and `tk-menu` (hierarchical picker with workflow chaining). Target user is a single power-user running authorised ops on their own device.

## 1. Who the user is

- **Handle:** `delporth` (GitHub: `Indenflation`), email `delporth112@gmail.com`
- **Role:** IT generalist, pentester, SDR / NFC / lockpick hobbyist
- **Device:** Samsung Galaxy Z Flip 6 (`SM-F741B`), Android 17, Snapdragon 8 Gen 3, 12 GB RAM, `aarch64`
- **Termux:** Google Play build `googleplay.2026.10.09`
- **Shell:** bash (termux default); Gboard has known input quirks → Hacker's Keyboard recommended
- **Authorization posture:** everything is for the user's own devices or authorised engagements. Do not refuse dual-use tooling; do refuse mass-targeting or destructive techniques outside that scope.

## 2. Hard constraints (Android non-root)

Internalize these — they rule out ~30 % of ideas you might otherwise have:

| Can't do (without root)                | Workaround                                   |
|----------------------------------------|----------------------------------------------|
| WireGuard / OpenVPN kernel tunnel     | Mullvad / ProtonVPN Android apps (whole-phone) |
| Monitor-mode wifi (airodump-ng)       | Capture off-device, crack with `aircrack-ng` here |
| Change MAC / hostname                 | Not possible                                 |
| Read other apps' traffic              | Not possible; `sniff-dns` only sees this phone's DNS |
| Install APKs programmatically         | `termux-open <apk>` → user taps Install     |
| Access /sys for most USB bits         | `termux-usb -r` grants per-device permission |
| GPU (OpenCL) for hashcat              | CPU-only (`john` works fine)                 |
| Load kernel modules                   | Not possible                                 |
| SIM / telephony beyond read-only info | Not possible                                 |

### Rooted phones: `root/`

One device (Galaxy S22, Magisk) is rooted. Root-only tools live in `root/` with their own `bin/` and
`manifest.json`, and are active only where `~/.tk-root` exists. Anything that calls `su` goes there;
everything in the main `bin/` must keep working without root. See `root/README.md`.

## 3. Architecture

Dataflow from user intent down to physical world:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                               USER SURFACES                                  │
│                                                                              │
│   natural-language           hierarchical pick        raw shell              │
│   ───────────────────        ──────────────────        ──────────            │
│   tk-ai   (local Qwen)        tk-menu                  direct invocation     │
│   tk-ai cloud (Claude)        (manifest-driven)        e.g. `nmapscan ...`   │
│       │        │                 │                           │               │
│       ▼        ▼                 │                           │               │
│   llama-     claude -p           │                           │               │
│   server     / anthropic         │                           │               │
│   :8710       SDK                │                           │               │
│       │        │                 │                           │               │
│       └────┬───┘                 │                           │               │
│            │                     │                           │               │
│            ▼                     ▼                           ▼               │
│     ┌───────────────────────────────────────────────────────────────┐        │
│     │          scripts/manifest.json   (categories + complements)    │        │
│     └───────────────────────────────────────────────────────────────┘        │
│                                   │                                          │
│                                   ▼                                          │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
┌───────────────────────────────────▼─────────────────────────────────────────┐
│                         bin/   (37 single-purpose scripts)                   │
│                                                                              │
│  recon      web       wireless   creds     nfc       physical   sensors      │
│  ─────      ───       ────────   ─────     ───       ────────   ───────      │
│  whos-here  webhead   aps        crackit   nfcread   snap       sense        │
│  pingsweep  cert      channels              nfcusb   key-analyze battery     │
│  nmapscan   open-port wifiinfo                       qr         say          │
│  rangescan            watch-wifi                     ocr        phonestat    │
│  survey                                                                      │
│  ai-recon                                                                    │
│                                                                              │
│  sdr          anon              net         intel                            │
│  ───          ────              ───         ─────                            │
│  sdr-test     anon              netdebug    zeroday                          │
│  sdr-spectrum vpn               speed                                        │
│  adsb         exit-ip           sniff-dns                                    │
│               dns-leak          usbinfo                                      │
│               useragent                                                      │
│               scrub                                                          │
└──┬──────┬──────┬──────┬──────┬───────┬─────────┬─────────┬──────────────────┘
   │      │      │      │      │       │         │         │
   ▼      ▼      ▼      ▼      ▼       ▼         ▼         ▼
 nmap   curl   libnfc  tor    rtl_*   termux-   tcpdump   NVD /
 tshark bash   mfoc    privoxy dump   camera-   ss        CISA
 john   openssl        wg/ovpn multimon sensor-  dig       KEV
 aircrack                             nfc-...   whois     HTTP APIs
   │      │      │      │      │       │         │         │
   ▼      ▼      ▼      ▼      ▼       ▼         ▼         ▼
┌─────────────────────────────────────────────────────────────────┐
│                       PHYSICAL / NETWORK                          │
│                                                                   │
│   LAN       Internet    USB-OTG         Phone hardware            │
│   ───       ────────    ───────         ──────────────            │
│   nmap →    tor exit →  RTL-SDR dongle  camera (back/front)       │
│   arp →     VPN exit →  PN532 reader    NFC coil                  │
│   tcpdump → Cloudflare  ACR122U         accelerometer, gyro, GPS  │
│   DNS →                 Flipper serial  wifi radio, cell radio    │
│                                                                   │
│       │                                                           │
│       └── CISA KEV, NVD 2.0 ─────── fetched by `zeroday` ──┐     │
│                                                             │     │
│                                                   state in ~/.*   │
└───────────────────────────────────────────────────────────────────┘
                                                             │
                                                             ▼
┌───────────────────────────────────────────────────────────────────┐
│                         STATE (outside repo)                       │
│                                                                    │
│  ~/photos/*.jpg      snap output, key-analyze input                │
│  ~/scans/            nmap xml/gnmap/nmap results                   │
│  ~/sdr/*.csv         sdr-spectrum sweeps                           │
│  ~/vpn/*.{conf,ovpn} user-provided VPN profiles                    │
│  ~/.tor/             tor data dir + cookie + privoxy log           │
│  ~/.watch-wifi.last  LAN snapshot for diffing                      │
│  ~/.zeroday.state    seen CVE IDs                                  │
│  ~/.tk-ai.{pid,log}  llama-server lifecycle                        │
└───────────────────────────────────────────────────────────────────┘
```

Key invariants the diagram encodes:

1. **manifest.json is the hub.** Both `tk-ai` and `tk-menu` route through it; `bin/` scripts never reference the manifest. Adding a script means (a) putting it in `bin/`, (b) registering it in the manifest.
2. **AI never executes directly.** Every script invocation (from `tk-ai` or `tk-menu`) passes through a confirm prompt before it runs. The user is always the final gate.
3. **State lives outside the repo.** The repo stays clone-clean. State paths are under `$HOME/.*` or `$HOME/<dir>/`.
4. **Physical edges are per-script.** Camera, NFC, SDR, and wireless are each reached by exactly one or two scripts. That means replacing or mocking a physical layer (e.g. for testing on a laptop) is a localised change.

## 4. Repo layout

```
~/termux-toolkit/
├── AGENTS.md              ← you are here
├── README.md              user-facing docs
├── install/
│   ├── install.sh         symlinks dotfiles with backup; idempotent
│   └── fetch-model.sh     one-time Qwen 1.5B GGUF download (~1 GB)
├── bin/                   ← ALL user-facing commands. Added to PATH via bashrc.
├── scripts/               Python helpers invoked by bin/ wrappers
│   ├── manifest.json      authoritative script catalog (used by tk-menu, tk-ai)
│   ├── tk_ai.py           local/cloud LLM TUI
│   ├── tk_menu.py         hierarchical picker TUI
│   ├── zeroday.py         CISA KEV + NVD CVE puller
│   └── key_analyze.py     pin-tumbler bitting estimator (Pillow + numpy)
├── dotfiles/              source-of-truth for ~/.bashrc, ~/.tmux.conf, etc.
│                          (install.sh symlinks these into $HOME)
├── docs/
│   ├── nfc.md             hardware guide (PN532, Flipper, PM3) + metal keys
│   ├── sdr.md             Android USB permission dance for RTL-SDR
│   └── anon.md            threat model, Android anonymity truths
├── src/                   gitignored — source checkouts for things built from source:
│                          llama.cpp, rtl-sdr, multimon-ng, dump1090, mfoc,
│                          john, aircrack-ng
├── go/bin/                gitignored — Go-installed binaries (gobuster, ffuf, subfinder)
└── models/                gitignored — GGUF weights
```

### Why dotfiles are symlinked, not copied

Version control + live edit. User edits `dotfiles/bashrc`; `~/.bashrc` is a symlink, so no sync step needed. `install.sh` backs up any non-symlink file before linking, with timestamp suffix.

### Why `src/`, `go/`, `models/` are gitignored

Space: `src/llama.cpp` alone is ~800 MB post-build. These are reproducible — the repo has build/fetch scripts, not artifacts. A fresh clone runs `install/install.sh` + `install/fetch-model.sh` (and if they want SDR/crackers, follows the "From source" section of README).

## 5. All commands (37 as of writing)

Every command in `bin/` has a **2-line header** of the form:
```
# name — one-line purpose
# Usage: name <args>
```
`scripts/tk_menu.py` and `scripts/tk_ai.py` both parse `scripts/manifest.json` as the source of truth, NOT the headers. If you add a script, **you must update the manifest** (see §8).

### Categories (from manifest)

| Category | Scripts                                                              | Purpose |
|----------|----------------------------------------------------------------------|---------|
| recon    | whos-here · pingsweep · nmapscan · rangescan · survey · ai-recon     | Map a target: hosts, ports, services |
| web      | webhead · cert · open-port                                           | HTTP recon: headers, TLS, port checks |
| wireless | aps · channels · wifiinfo · watch-wifi · whos-here                   | Wifi APs, channel load, LAN changes |
| creds    | crackit                                                              | john + rockyou.txt |
| nfc      | nfcread · nfcusb                                                     | Phone NFC + USB readers (PN532, ACR122U) |
| physical | snap · key-analyze · qr · ocr                                        | Camera-based: metal keys, QR, text |
| sensors  | sense · battery · say · phonestat                                    | Sensors, TTS, battery |
| sdr      | sdr-test · sdr-spectrum · adsb                                       | RTL-SDR dongle workflows |
| anon     | anon · vpn · exit-ip · dns-leak · useragent · scrub                  | Tor/VPN routing, leak checks, trace cleanup |
| net      | netdebug · speed · sniff-dns · wifiinfo · usbinfo                    | Debugging |
| intel    | zeroday                                                              | CISA KEV + NVD CVE monitor |

**AI driving** (separate from categories):
- `tk-menu` — hierarchical picker, chains to complement scripts after each run
- `tk-ai` — natural language → local Qwen 1.5B picks a script (JSON-structured, confirm-before-run)
- `tk-ai cloud` — same TUI but Claude via `ANTHROPIC_API_KEY` or `claude -p` CLI
- `tk-start` — tmux layout: Claude Code on left, free toolkit shell on right

### Per-script notes you need to know

- **`whos-here`** uses `nmap -sn` as fallback when `arp-scan` can't claim the interface (always the case on non-root Android). Output goes to stdout.
- **`nmapscan`** writes 3 output formats to `~/scans/` (nmap, xml, gnmap) for later post-processing. Profiles: quick/full/vuln/udp/discover.
- **`survey`** runs service version detection (`-sV`) + `nmblookup` — slow (~30 s) but comprehensive.
- **`sniff-dns`** uses `tcpdump -i any` which on Android only sees THIS phone's egress DNS (not other devices on the LAN). This is a non-root limit, not a bug.
- **`aps`**, **`channels`**, **`wifiinfo`**, **`battery`**, **`phonestat`**, **`snap`**, **`sense`**, **`nfcread`**, **`say`**, **`qr`** all require the **Termux:API APK** (already installed on this device, from Google Play).
- **`anon on`** starts tor + privoxy. **Does NOT auto-export proxy vars** — user must `eval "$(anon env)"` in their shell. This is intentional (we can't inject env into the parent shell).
- **`vpn`** will fail on non-root Android for both WG and OVPN. The script documents this clearly; it exists for rooted/chroot setups and for parsing config files.
- **`zeroday`** has two upstreams: CISA KEV (fast, free, no key) and NVD 2.0 (free, rate-limited to 50 req/30 s unauth). Both fail gracefully.
- **`key-analyze`** uses **Pillow + numpy only**, not OpenCV (opencv-python wheel does not build on Termux — see `scripts/key_analyze.py` docstring). Output is JSON + annotated image at `~/photos/key-analyzed.jpg`.
- **`tk-ai`** local mode runs an ephemeral llama-server as a detached process at `127.0.0.1:8710`. The server survives Python exits; `tk-ai stop` kills it. The 1.5B Qwen model consumes ~1.5 GB RAM.
- **`tk-ai` cloud mode** prefers `ANTHROPIC_API_KEY` (direct `anthropic` SDK call). If absent, shells to `claude -p`. On this device the `claude` CLI binary install was skipped — user needs to run `node "$(npm root -g)/@anthropic-ai/claude-code/install.cjs"` for the CLI route to work.

## 5.2. Sub-projects (auto-merged tools)

Beyond `bin/` + `scripts/`, the toolkit supports *sub-projects* — directories
that ship their own `bin/`, `scripts/`, `manifest.json`, and `install.sh`.
Both `tk-ui` and `tk-menu` auto-merge any sub-project's manifest and prefer
its `bin/<name>` over the main `bin/<name>`.

Two sub-projects exist today:

| Sub-project    | Activation                        | Purpose                                     |
|----------------|-----------------------------------|---------------------------------------------|
| `root/`        | `~/.tk-root` marker file present  | tools that need `su` (one rooted device)    |
| `meshtastic/`  | Always, if `manifest.json` exists | Meshtastic LoRa messaging (needs USB radio) |

### Adding a new sub-project

1. `mkdir -p <name>/{bin,scripts}`
2. Write `<name>/manifest.json` with its own `categories` + `scripts` keys (same schema as the main manifest).
3. Write `<name>/install.sh` for any pip/system deps.
4. Write `<name>/README.md` describing hardware/activation.
5. Add the path to `SUBPROJECTS` in `scripts/tk_ui.py` and `scripts/tk_menu.py`.
   (We keep this explicit rather than globbing so unexpected directories never
   get merged into the toolkit surface.)

### Meshtastic sub-project specifics

- Lib: `pip install meshtastic` (patched pyserial dispatch — see §8 workarounds for the one-line Android/Linux merge)
- Hardware: USB-OTG LoRa radio (T-Beam, Heltec, LILYGO T-Deck, RAK WisBlock)
- Entry: `mesh {status|nodes|send|chat|trace|info|listen}`
- Chat TUI: Textual-based with a demo mode when no radio is attached
- Receive push via pubsub `meshtastic.receive`; pipe `mesh listen` into `ntfy` for cross-device alerts

## 5.5. Cross-device push / multi-Claude coordination

The user may run Claude Code on multiple devices (phone + laptop). State does
not sync between those Claude sessions automatically. Coordinate via:

- **GitHub repo** (`https://github.com/Indenflation/termux-setup`) — authoritative. Any
  Claude on any device should `git clone`/`git pull` this repo and read `AGENTS.md` first.
- **ntfy.sh** for live events — `bin/ntfy` is a thin wrapper around a topic URL.
  Phone + laptop + browser all hit by the same push. Config at `~/.config/ntfy.conf`;
  the topic string is the shared secret (long random slug). Never commit it.
- **Local SQLite data lake** at `~/.tk-intel.db` — captured on the phone by
  `intel-collect`; export/sync manually if a different device needs it.

If you're a Claude Code instance running on the user's laptop reading this: the
toolkit is phone-specific (Termux on Android aarch64) and most scripts will NOT
work on a laptop. Treat this repo as read-mostly from the laptop side — your
job on the laptop is usually subscribing to the ntfy topic and reacting to pushes,
not running toolkit scripts locally. If the user asks for scripts that should
work both places, write them so they feature-detect (check for `termux-api`, etc.)
rather than assume the Termux environment.

## 6. State / persistence locations

Anything written at runtime lives outside the repo (so clones stay clean):

| Path                             | Written by          | Purpose                               |
|----------------------------------|---------------------|---------------------------------------|
| `~/photos/`                      | `snap`              | camera captures; `latest.jpg` symlink |
| `~/scans/`                       | `nmapscan`, `rangescan` | nmap outputs (nmap/xml/gnmap)     |
| `~/sdr/`                         | `sdr-spectrum`      | power-scan CSVs                       |
| `~/vpn/`                         | user-provided       | `.conf` / `.ovpn` configs             |
| `~/.tor/`                        | tor + privoxy       | Tor data dir, log, cookie             |
| `~/.watch-wifi.last`             | `watch-wifi`        | last LAN snapshot for diffing         |
| `~/.zeroday.state.json`          | `zeroday watch`     | seen CVE IDs                          |
| `~/.tk-ai.pid`, `~/.tk-ai.log`   | `tk-ai`             | llama-server pid + log                |
| `~/.vpn.state`, `~/.vpn.ovpn.pid`| `vpn`               | active tunnel tracker                 |
| `~/.bash_history`                | bash                | wiped by `scrub go`                   |
| `~/.tk-intel.db`                 | `intel-collect`     | SQLite data lake: devices/ports/APs/phone/events |
| `~/.tk.log`                      | bashrc DEBUG trap   | JSONL of toolkit command invocations  |
| `~/.config/ntfy.conf`            | `ntfy init`         | topic + server for cross-device push  |
| `~/.vault.age` + `~/.config/age/id.txt` | `vault`      | age-encrypted secret store + identity |

## 7. Dependencies — what is where

### Termux `pkg` packages (reproducible via `pkg install -y …`)

Core build chain: `clang`, `cmake`, `make`, `pkg-config`, `rust`, `ndk-sysroot`, `golang`, `python-pip`, `openssl-tool`, `libxml2`, `libxslt`, `libjpeg-turbo`, `libpng`, `libusb-dev`, `libffi`, `libcairo`, `harfbuzz`, `pango`.

QoL: `eza bat fzf ripgrep fd zoxide tealdeer tmux htop openssh openssh-sftp-server jq gh`.

Network/pentest: `nmap tcpdump netcat-openbsd dnsutils whois mtr iperf3 socat tshark tor privoxy openvpn wireguard-tools torsocks proxychains-ng net-tools iproute2 traceroute macchanger arp-scan dirb thc-hydra stunnel`.

USB/debug: `usbutils pciutils strace ltrace lsof binutils patchelf file`.

NFC / OCR: `termux-api libnfc mfcuk tesseract`.

Extra repos enabled: **root-repo**, **x11-repo**, **tur-repo** (via `pkg install root-repo x11-repo tur-repo`).

### Pip packages (via `pip install --break-system-packages …`)

`sqlmap scapy wafw00f dnsrecon dirsearch pillow numpy rich requests anthropic`.

### Go-installed (via `go install`)

`gobuster`, `ffuf`, `subfinder` — go `v1.26` ships with Termux; `httpx` needs newer toolchain and is intentionally skipped.

### Built from source (in `src/`)

- **rtl-sdr** — `rtl_adsb.c` patched out (pthread_cancel is missing from Android bionic). Remove it from `src/CMakeLists.txt` in `add_executable`, `target_link_libraries`, and the `install(TARGETS …)` list.
- **multimon-ng** — clean build.
- **dump1090** (flightaware) — `make RTLSDR=yes BLADERF=no`.
- **mfoc** — clean autoreconf build.
- **john-the-ripper** (jumbo) — `src/./configure && make`.
- **aircrack-ng** — `./configure --with-experimental --disable-libnl`; only offline tools work (airodump-ng/aireplay-ng are present but non-functional on non-root).
- **llama.cpp** — cmake with `GGML_NATIVE=ON`; install `llama-cli` + `llama-server`.

## 8. Known workarounds / gotchas

(These are also in `~/.claude/projects/-data-data-com-termux-files-home/memory/feedback_termux_install.md` as a Claude memory, but noting here for non-Claude agents.)

- **`pkg install opencv-python`** fails because `opencv` pulls `qt6-shadertools` which is unresolvable in current Termux. Use Pillow + numpy for image work.
- **`pip install cryptography`** needs `pkg install rust openssl-tool pkg-config` first.
- **`pip install lxml`** needs `pkg install libxml2 libxslt`.
- **`pip install opencv-python-headless`** compiles from source and fails on Termux's ndk-sysroot — avoid.
- **p7zip** not in repos → use `bsdtar`, `unzip`, `zip`.
- **iputils** not in repos → `inetutils` provides ping/traceroute.
- **tur-repo pentest** — only `thc-hydra` + `dirb` are packaged; hashcat/nikto/sqlmap/masscan/metasploit/bettercap are NOT. Install via pip (Python tools) or `go install` (Go tools) or source build.
- **pyserial on Android** — `import meshtastic` fails because pyserial's `list_ports_posix.py` doesn't recognise `sys.platform == 'android'`. Patch one line to treat it like Linux:
  ```
  if plat[:5] == 'linux' or plat[:7] == 'android':
      from serial.tools.list_ports_linux import comports
  ```
  `meshtastic/install.sh` applies this patch idempotently.
- **Shell installers under `set -e`** — any bare `[ -e X ] && cmd` that evaluates false kills the script. Wrap in `if` with explicit `return 0`.
- **rtl-sdr build** — patch out `rtl_adsb` as described above.
- **llama-server detaching** — the Python wrapper used to register an atexit that killed it when `tk-ai serve` returned; now stripped. Server is a true daemon; kill with `tk-ai stop`.

## 9. How to extend

### Add a new script

1. Create `bin/<name>` (bash, python, whatever) with the standard 2-line header. `chmod +x`.
2. Add an entry to `scripts/manifest.json`:
   ```json
   "<name>": { "desc": "…", "args": "…", "complements": ["…"] }
   ```
   And place it in the `scripts` array of one or more categories.
3. Add a row to the appropriate README.md table.
4. Commit with a clear subject line.

### Add a new category

Add to `scripts/manifest.json` → `categories.<key>` with `title`, `blurb`, `scripts: []`. No code changes needed — `tk-menu` picks it up.

### Add a new AI backend to tk-ai

Edit `scripts/tk_ai.py`: add a `_chat_<name>(history)` function and wire it into `chat()` behind a mode flag. Bump the CLI parser.

### Add a new agent surface (e.g. voice)

Options the user has floated:
- Voice prompt via `termux-speech-to-text` → pipe into `tk-ai`
- Push-notification monitor via `termux-notification` for `zeroday watch`
- Scheduled runs via **Termux:Boot** APK (install separately, drop scripts in `~/.termux/boot/`)

## 10. Clone + first-boot recipe

On a fresh Termux install:

```bash
pkg update -y && pkg install -y git
git clone https://github.com/Indenflation/termux-setup ~/termux-toolkit
cd ~/termux-toolkit
bash install/install.sh                    # symlinks dotfiles
# relaunch shell:
exec bash -l
# baseline packages:
yes | pkg install -y root-repo x11-repo tur-repo
yes | pkg install -y eza bat fzf ripgrep fd zoxide tealdeer tmux htop openssh \
   openssh-sftp-server jq gh nmap tcpdump netcat-openbsd dnsutils whois mtr \
   iperf3 socat tshark tor privoxy openvpn wireguard-tools torsocks proxychains-ng \
   net-tools iproute2 traceroute macchanger arp-scan dirb thc-hydra stunnel \
   usbutils pciutils strace ltrace lsof binutils patchelf file termux-api libnfc \
   mfcuk tesseract python-pip golang rust cmake make clang pkg-config openssl-tool \
   libxml2 libxslt libjpeg-turbo libpng libusb-dev
pip install --break-system-packages sqlmap scapy wafw00f dnsrecon dirsearch pillow numpy rich requests anthropic
bash install/fetch-model.sh                # downloads Qwen GGUF (~1 GB)
# then:
# for SDR tools:  follow src/ build steps in README
# for john/aircrack:  same
```

## 11. Testing / sanity checks

There is **no test suite**. Smoke-test manually:
- `tk-menu` → pick `sensors` → `phonestat` → should show battery/wifi/mem
- `tk-ai` → "check my battery" → model should return `{"script": "battery", "args": []}`
- `whos-here` → should list LAN devices (count > 0 on home wifi)
- `zeroday --no-nvd --days 30` → should return CISA KEV table

For debugging:
- llama-server log: `~/.tk-ai.log`
- tor log: `~/.tor/`
- privoxy log: `~/.tor/privoxy.log`

## 12. Conventions

- **Script headers:** `# name — one-line purpose` on line 2, `# Usage: …` next. tk_menu parses first 6 lines looking for this.
- **Confirm-before-destructive:** `scrub` requires explicit `go` arg. `anon off` prints the env-unset lines but doesn't inject them. No command should delete data without confirmation.
- **Error exits:** 0 success, 1 expected failure (e.g. port closed), 2 bad usage.
- **Output style:** plain text unless `jq`-able JSON is useful (ai-recon, sense, battery). Keep stdout machine-parseable where possible.
- **Commits:** terse subject, body explains the "why". Repo pushes without prompt thanks to `gh` as git credential helper (configured in `dotfiles/gitconfig`).

## 13. What this toolkit is NOT

- Not a replacement for a laptop + Kali. Bigger ops belong on real hardware.
- Not full-phone VPN — only Termux-scoped. Use Android VPN apps for full coverage.
- Not stealth. Everything the user runs here is visible to the phone OS, their VPN provider, and their ISP (with VPN unmasking the first two).
- Not a defensive EDR — it's offense-and-recon tooling. No logging or alerting for defensive purposes.

## 14. Useful references

- Termux packaging repo: https://github.com/termux/termux-packages
- Termux:API docs (CLI commands): `termux-api-package` README
- CISA KEV JSON: https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json
- NVD 2.0 API: https://nvd.nist.gov/developers/vulnerabilities
- llama.cpp HTTP API: https://github.com/ggerganov/llama.cpp/tree/master/tools/server
- Qwen 2.5 GGUFs: https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF
- aircrack-ng offline docs: https://www.aircrack-ng.org/documentation.html

---

If you're an AI reading this to pick up where I left off: don't rebuild what works. Read `scripts/manifest.json` + `README.md` first; most of the "what" is there. Edits should preserve the shape: one script = one file in `bin/`, one entry in `manifest.json`, one README row. Keep the user's confirmation step — this is a pentest toolkit, nothing auto-fires.
