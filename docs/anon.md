# Anonymity on Termux — what works and what doesn't

## TL;DR of the Android non-root limits

| Capability                        | Non-root Termux | Root Termux | Android app path |
|-----------------------------------|-----------------|-------------|------------------|
| Tor SOCKS/HTTP proxy for Termux   | ✅ (`anon on`)  | ✅          | Orbot (full phone) |
| WireGuard kernel tunnel           | ❌              | ❌ (no kmod on stock) | WireGuard app |
| WireGuard userspace (wg-go)       | ⚠️ needs tun    | ✅          | — |
| OpenVPN tunnel                    | ❌              | ✅          | OpenVPN Connect app |
| Change MAC address                | ❌              | ✅          | — |
| Change hostname                   | ❌              | ✅          | — |
| Spoof browser fingerprint         | N/A             | N/A         | Brave, Mullvad Browser |

## Realistic stack for an "anonymous mobile ops" workflow

1. **Full-phone transport** — install the **Mullvad VPN** (or ProtonVPN free) *Android app*. It uses the native Android VPN API with no root. Everything on your phone goes through the tunnel, including Termux.
2. **Per-command Tor hop inside Termux** — `anon on`, then `eval "$(anon env)"`. Curl, nmap, python, etc. now go VPN → Tor → destination.
3. **DNS over the tunnel** — the VPN app should enable "Use VPN DNS" or "Block DNS outside tunnel." Verify with `dns-leak`.
4. **Headers / fingerprint** — `useragent` picks a believable UA. For deeper anti-fingerprinting on web, use the **Mullvad Browser** or **Brave** Android.
5. **Cleanup** — `scrub go` zeroes bash history, python history, pip cache, etc.

## Free "VPN" options on Android that actually work

| Provider        | Free tier                 | How to use |
|-----------------|---------------------------|------------|
| **ProtonVPN**   | Unlimited bandwidth, 5 locations, no logs | ProtonVPN Android app, or download WG config → `~/vpn/proton.conf` (userspace only, limited on non-root) |
| **Windscribe**  | 10 GB/month               | Download WG/OVPN config from dashboard |
| **Tor (Orbot)** | Free, slow, anonymous     | Install Orbot APK, flip switch — all phone traffic goes through Tor |
| **i2p**         | Free, mostly dark services | PurpleI2P Android app |

## Verify anonymity

```
anon on; eval "$(anon env)"
exit-ip tor                # should show tor exit
dns-leak tor               # resolvers should be tor nodes
curl -s https://check.torproject.org/api/ip  # should show IsTor: true
```

## Threat-model reminder

Anonymity means different things depending on who you're hiding from:
- **Local wifi operator** — VPN is enough
- **Your ISP** — VPN is enough (they see encrypted traffic to one endpoint)
- **The VPN provider / their datacentre's ISP** — Tor on top of VPN
- **A nation-state-level adversary correlating timing** — assume you are visible; adjust behaviour

Don't log into your real Google/Apple/Facebook account while "anonymous" — that trivially bridges the identities.
