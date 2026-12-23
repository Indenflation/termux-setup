#!/usr/bin/env python3
"""
intel-collect — periodically snapshot devices, ports, APs, and phone state into
                a local SQLite database (~/.tk-intel.db).

Tables:
  devices(mac PK, ip, hostname, first_seen, last_seen, note)
  ports(mac, port, proto, service, first_seen, last_seen, PRIMARY KEY (mac, port, proto))
  aps(bssid PK, ssid, freq_mhz, rssi_best, first_seen, last_seen)
  phone_state(ts, battery_pct, wifi_ssid, wifi_bssid, wifi_rssi, ip, cell_op)
  events(ts, kind, key, description)

Run once per invocation. Appends new events (new device, new port, new AP)
to the `events` table and prints them to stdout. Intended for cron.

Modes:
  intel-collect                 — run full sweep (slowest; ~30-60s)
  intel-collect quick           — skip the per-host port scan
  intel-collect report          — summary of DB state
  intel-collect events [N]      — last N events (default 20)
"""
import os, sys, json, sqlite3, subprocess, shlex, re, time, datetime as dt, argparse
from pathlib import Path

DB = Path.home() / ".tk-intel.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS devices(
  mac TEXT PRIMARY KEY, ip TEXT, hostname TEXT,
  first_seen TEXT, last_seen TEXT, note TEXT);
CREATE TABLE IF NOT EXISTS ports(
  mac TEXT, port INT, proto TEXT, service TEXT,
  first_seen TEXT, last_seen TEXT,
  PRIMARY KEY (mac, port, proto));
CREATE TABLE IF NOT EXISTS aps(
  bssid TEXT PRIMARY KEY, ssid TEXT, freq_mhz INT, rssi_best INT,
  first_seen TEXT, last_seen TEXT);
CREATE TABLE IF NOT EXISTS phone_state(
  ts TEXT, battery_pct INT, wifi_ssid TEXT, wifi_bssid TEXT, wifi_rssi INT,
  ip TEXT, cell_op TEXT);
CREATE TABLE IF NOT EXISTS events(
  ts TEXT, kind TEXT, key TEXT, description TEXT);
CREATE INDEX IF NOT EXISTS idx_events_ts ON events(ts DESC);
"""


def now() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def sh(cmd: str, timeout: int = 30) -> str:
    try:
        cp = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
        return cp.stdout
    except Exception:
        return ""


def discover_cidr() -> str | None:
    out = sh("ip -o -4 addr show")
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 4 and parts[1] != "lo":
            return parts[3]
    return None


def discover_hosts(cidr: str) -> list[dict]:
    """nmap -sn → list of {ip, mac, hostname}."""
    out = sh(f"nmap -sn -oG - {shlex.quote(cidr)}", timeout=60)
    hosts = []
    for line in out.splitlines():
        if "Status: Up" not in line:
            continue
        m = re.search(r"Host:\s+(\S+)\s+\(([^)]*)\)", line)
        if not m:
            continue
        ip, hostname = m.group(1), m.group(2)
        neigh = sh(f"ip neigh show {shlex.quote(ip)}").strip().split()
        mac = next((w for w in neigh if re.match(r"^[0-9a-f]{2}:", w)), "")
        if not mac:
            mac = f"ip:{ip}"  # fallback key for devices we can't get a MAC for
        hosts.append({"ip": ip, "mac": mac, "hostname": hostname})
    return hosts


def scan_ports(ip: str) -> list[dict]:
    """nmap top-20 TCP → list of {port, proto, service}."""
    out = sh(f"nmap -sT -T4 -Pn --top-ports 20 -oG - {shlex.quote(ip)}", timeout=90)
    ports = []
    for line in out.splitlines():
        m = re.search(r"Ports:\s+(.+?)\s+Ignored", line) or re.search(r"Ports:\s+(.+)$", line)
        if not m: continue
        for entry in m.group(1).split(","):
            entry = entry.strip()
            parts = entry.split("/")
            if len(parts) >= 5 and parts[1] == "open":
                ports.append({"port": int(parts[0]), "proto": parts[2], "service": parts[4]})
    return ports


def aps_scan() -> list[dict]:
    out = sh("termux-wifi-scaninfo", timeout=20)
    try:
        j = json.loads(out)
    except Exception:
        return []
    best = {}
    for ap in j:
        bssid = ap.get("bssid", "")
        if not bssid: continue
        rssi = ap.get("rssi", -127)
        if bssid not in best or rssi > best[bssid]["rssi"]:
            best[bssid] = {"bssid": bssid, "ssid": ap.get("ssid",""), "freq": ap.get("frequency_mhz", 0), "rssi": rssi}
    return list(best.values())


def phone_snapshot() -> dict:
    row = {"ts": now(), "battery_pct": None, "wifi_ssid": None, "wifi_bssid": None,
           "wifi_rssi": None, "ip": None, "cell_op": None}
    try:
        b = json.loads(sh("termux-battery-status"))
        row["battery_pct"] = b.get("percentage")
    except Exception: pass
    try:
        w = json.loads(sh("termux-wifi-connectioninfo"))
        row["wifi_ssid"] = w.get("ssid"); row["wifi_bssid"] = w.get("bssid")
        row["wifi_rssi"] = w.get("rssi"); row["ip"] = w.get("ip")
    except Exception: pass
    try:
        c = json.loads(sh("termux-telephony-deviceinfo"))
        row["cell_op"] = c.get("network_operator_name")
    except Exception: pass
    return row


def upsert_device(conn, mac, ip, hostname) -> bool:
    """Returns True if this is a new device."""
    cur = conn.execute("SELECT last_seen FROM devices WHERE mac=?", (mac,))
    existing = cur.fetchone()
    t = now()
    if existing:
        conn.execute("UPDATE devices SET ip=?, hostname=COALESCE(NULLIF(?, ''), hostname), last_seen=? WHERE mac=?",
                     (ip, hostname, t, mac))
        return False
    conn.execute("INSERT INTO devices(mac, ip, hostname, first_seen, last_seen) VALUES (?,?,?,?,?)",
                 (mac, ip, hostname, t, t))
    return True


def upsert_port(conn, mac, port, proto, service) -> bool:
    cur = conn.execute("SELECT last_seen FROM ports WHERE mac=? AND port=? AND proto=?", (mac, port, proto))
    t = now()
    if cur.fetchone():
        conn.execute("UPDATE ports SET service=?, last_seen=? WHERE mac=? AND port=? AND proto=?",
                     (service, t, mac, port, proto))
        return False
    conn.execute("INSERT INTO ports(mac, port, proto, service, first_seen, last_seen) VALUES (?,?,?,?,?,?)",
                 (mac, port, proto, service, t, t))
    return True


def upsert_ap(conn, ap) -> bool:
    cur = conn.execute("SELECT rssi_best FROM aps WHERE bssid=?", (ap["bssid"],))
    t = now()
    existing = cur.fetchone()
    if existing:
        best = max(existing[0] or -127, ap["rssi"])
        conn.execute("UPDATE aps SET ssid=?, freq_mhz=?, rssi_best=?, last_seen=? WHERE bssid=?",
                     (ap["ssid"], ap["freq"], best, t, ap["bssid"]))
        return False
    conn.execute("INSERT INTO aps(bssid, ssid, freq_mhz, rssi_best, first_seen, last_seen) VALUES (?,?,?,?,?,?)",
                 (ap["bssid"], ap["ssid"], ap["freq"], ap["rssi"], t, t))
    return True


def log_event(conn, kind, key, desc):
    conn.execute("INSERT INTO events(ts, kind, key, description) VALUES (?,?,?,?)",
                 (now(), kind, key, desc))


def cmd_collect(quick: bool, do_explain: bool = False, do_notify: bool = False, do_ntfy: bool = False):
    conn = sqlite3.connect(DB); conn.executescript(SCHEMA)
    events_new = []

    cidr = discover_cidr()
    if cidr:
        hosts = discover_hosts(cidr)
        for h in hosts:
            is_new = upsert_device(conn, h["mac"], h["ip"], h["hostname"])
            if is_new:
                msg = f"new device {h['ip']} ({h['mac']}) {h['hostname']}"
                log_event(conn, "device_new", h["mac"], msg); events_new.append(msg)
            if not quick and h["ip"]:
                for p in scan_ports(h["ip"]):
                    is_port_new = upsert_port(conn, h["mac"], p["port"], p["proto"], p["service"])
                    if is_port_new:
                        msg = f"new port {h['ip']}:{p['port']}/{p['proto']} {p['service']}"
                        log_event(conn, "port_new", f"{h['mac']}:{p['port']}", msg); events_new.append(msg)

    for ap in aps_scan():
        is_new = upsert_ap(conn, ap)
        if is_new:
            msg = f"new AP {ap['ssid'] or '<hidden>'} ({ap['bssid']}) {ap['freq']}MHz rssi={ap['rssi']}"
            log_event(conn, "ap_new", ap["bssid"], msg); events_new.append(msg)

    ps = phone_snapshot()
    conn.execute("INSERT INTO phone_state VALUES (?,?,?,?,?,?,?)",
                 (ps["ts"], ps["battery_pct"], ps["wifi_ssid"], ps["wifi_bssid"],
                  ps["wifi_rssi"], ps["ip"], ps["cell_op"]))

    conn.commit(); conn.close()

    if events_new:
        header = f"[{now()}] {len(events_new)} new event(s):"
        body_lines = [f"  + {e}" for e in events_new]
        raw_report = "\n".join([header, *body_lines])
        print(raw_report)
    else:
        raw_report = f"[{now()}] no new events"
        print(raw_report)

    narration = None
    if do_explain and events_new:
        # Add context from the DB for a more useful summary
        stats = []
        for t in ("devices", "ports", "aps"):
            n = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            stats.append(f"{t}={n}")
        feed = f"{raw_report}\n\nDB totals: {' '.join(stats)}"
        try:
            cp = subprocess.run(["explain"], input=feed, capture_output=True,
                                text=True, timeout=120)
            if cp.returncode == 0 and cp.stdout.strip():
                narration = cp.stdout.strip()
                print("\n--- AI briefing ---")
                print(narration)
        except Exception as e:
            print(f"(explain failed: {e})", file=sys.stderr)

    if events_new:
        title = f"Intel: {len(events_new)} new event(s)"
        body = narration if narration else "\n".join(events_new[:10])
        if do_notify:
            try:
                subprocess.run(["notify", title], input=body, text=True, timeout=10, check=False)
            except Exception as e:
                print(f"(notify failed: {e})", file=sys.stderr)
        if do_ntfy:
            try:
                subprocess.run(["ntfy", title, "--tags", "satellite_antenna,warning",
                                "--priority", "high"], input=body, text=True, timeout=20, check=False)
            except Exception as e:
                print(f"(ntfy failed: {e})", file=sys.stderr)


def cmd_report():
    if not DB.exists(): print("no DB yet — run `intel-collect` first"); return
    conn = sqlite3.connect(DB)
    print(f"DB: {DB}  size: {DB.stat().st_size//1024}KB")
    for t in ("devices", "ports", "aps", "phone_state", "events"):
        n = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        print(f"  {t:12} {n}")
    print("\nTop 10 devices by port count:")
    for row in conn.execute("""
        SELECT d.ip, d.hostname, d.last_seen, COUNT(p.port) AS n
          FROM devices d LEFT JOIN ports p ON d.mac=p.mac
         GROUP BY d.mac ORDER BY n DESC LIMIT 10""").fetchall():
        print(f"  {row[0]:16} {row[1] or '':20} ports={row[3]} last={row[2]}")
    print("\nTop 10 strongest APs:")
    for row in conn.execute("SELECT ssid, bssid, freq_mhz, rssi_best FROM aps ORDER BY rssi_best DESC LIMIT 10"):
        print(f"  {row[0] or '<hidden>':20} {row[1]} {row[2]}MHz rssi={row[3]}")


def cmd_events(n: int):
    if not DB.exists(): return
    conn = sqlite3.connect(DB)
    for row in conn.execute("SELECT ts, kind, description FROM events ORDER BY ts DESC LIMIT ?", (n,)):
        print(f"{row[0]}  [{row[1]}]  {row[2]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", nargs="?", default="collect",
                    choices=["collect", "quick", "report", "events"])
    ap.add_argument("n", nargs="?", type=int, default=20)
    ap.add_argument("--explain", action="store_true",
                    help="after collecting, pipe output through `explain` for an AI briefing")
    ap.add_argument("--notify", action="store_true",
                    help="push the briefing as an Android notification (implies --explain)")
    ap.add_argument("--ntfy", action="store_true",
                    help="push the briefing via ntfy.sh to all subscribed devices (implies --explain)")
    args = ap.parse_args()
    if args.mode == "report": cmd_report()
    elif args.mode == "events": cmd_events(args.n)
    else: cmd_collect(quick=(args.mode == "quick"),
                      do_explain=args.explain or args.notify or args.ntfy,
                      do_notify=args.notify,
                      do_ntfy=args.ntfy)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
