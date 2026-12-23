#!/usr/bin/env python3
"""
zeroday — pull recent actively-exploited vulns + high-severity CVEs.

Sources:
  * CISA KEV (Known Exploited Vulnerabilities) — authoritative "attackers are using this now" list
  * NVD 2.0 API — recent CVEs filtered by CVSS and keyword

Modes:
  zeroday               — show new items in the last 7 days
  zeroday --days 14     — custom window
  zeroday --cvss 9      — only critical (default 7.0)
  zeroday --topic linux — filter by keyword (vendor/product/tech)
  zeroday watch         — only show items we haven't shown before (persists state)
"""
import os, sys, json, argparse, datetime as dt
from pathlib import Path
import requests

from rich.console import Console
from rich.table import Table
from rich.panel import Panel

STATE = Path.home() / ".zeroday.state.json"
console = Console()

CISA_KEV_URL = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
NVD_API = "https://services.nvd.nist.gov/rest/json/cves/2.0"


def iso(d: dt.date) -> str:
    return d.strftime("%Y-%m-%dT00:00:00.000")


def fetch_kev(days: int, topic: str | None):
    r = requests.get(CISA_KEV_URL, timeout=20)
    r.raise_for_status()
    data = r.json()
    cutoff = dt.date.today() - dt.timedelta(days=days)
    out = []
    for v in data.get("vulnerabilities", []):
        try:
            added = dt.date.fromisoformat(v["dateAdded"])
        except Exception:
            continue
        if added < cutoff:
            continue
        if topic and topic.lower() not in (v.get("vendorProject", "") + " " +
                                           v.get("product", "") + " " +
                                           v.get("vulnerabilityName", "") +
                                           v.get("shortDescription", "")).lower():
            continue
        out.append({
            "id": v["cveID"],
            "vendor": v.get("vendorProject", ""),
            "product": v.get("product", ""),
            "name": v.get("vulnerabilityName", ""),
            "desc": v.get("shortDescription", "")[:300],
            "added": v["dateAdded"],
            "due": v.get("dueDate", ""),
            "ransomware": v.get("knownRansomwareCampaignUse", "Unknown"),
            "source": "CISA KEV",
        })
    out.sort(key=lambda r: r["added"], reverse=True)
    return out


def fetch_nvd(days: int, cvss: float, topic: str | None):
    end = dt.date.today() + dt.timedelta(days=1)
    start = dt.date.today() - dt.timedelta(days=days)
    params = {
        "lastModStartDate": iso(start),
        "lastModEndDate": iso(end),
        "cvssV3Severity": "CRITICAL" if cvss >= 9.0 else "HIGH",
        "resultsPerPage": 100,
    }
    if topic:
        params["keywordSearch"] = topic
    try:
        r = requests.get(NVD_API, params=params, timeout=30,
                         headers={"User-Agent": "termux-zeroday/1.0"})
        r.raise_for_status()
    except Exception as e:
        console.print(f"[yellow]NVD fetch failed: {e}[/]")
        return []
    data = r.json()
    out = []
    for item in data.get("vulnerabilities", []):
        c = item["cve"]
        mets = c.get("metrics", {})
        score = None
        sev = ""
        for k in ("cvssMetricV31", "cvssMetricV30", "cvssMetricV2"):
            if k in mets and mets[k]:
                score = mets[k][0]["cvssData"]["baseScore"]
                sev = mets[k][0]["cvssData"].get("baseSeverity", "")
                break
        if score is None or score < cvss:
            continue
        desc = ""
        for d in c.get("descriptions", []):
            if d.get("lang") == "en":
                desc = d["value"][:300]; break
        out.append({
            "id": c["id"],
            "vendor": "",
            "product": "",
            "name": "",
            "desc": desc,
            "added": c.get("lastModified", "")[:10],
            "score": score,
            "sev": sev,
            "source": "NVD",
        })
    out.sort(key=lambda r: (r.get("score") or 0), reverse=True)
    return out


def load_state() -> set:
    if STATE.exists():
        try:
            return set(json.loads(STATE.read_text()).get("seen", []))
        except Exception:
            return set()
    return set()


def save_state(seen: set):
    STATE.write_text(json.dumps({"seen": sorted(seen)}))


def render(kev: list, nvd: list, title: str):
    if kev:
        t = Table(title=f"[red]Actively exploited[/] (CISA KEV) — {len(kev)}", show_lines=False)
        t.add_column("CVE", style="red bold")
        t.add_column("Vendor / Product", style="yellow")
        t.add_column("Name", style="white")
        t.add_column("Added")
        t.add_column("Ransomware?")
        for v in kev:
            t.add_row(v["id"], f"{v['vendor']} / {v['product']}", v["name"][:60], v["added"], v["ransomware"])
        console.print(t)
        for v in kev[:8]:
            console.print(Panel.fit(f"[bold red]{v['id']}[/]  {v['vendor']} {v['product']}\n{v['desc']}", border_style="red"))
    else:
        console.print("[dim]CISA KEV: nothing new in window[/]")

    if nvd:
        t = Table(title=f"[yellow]Recent high-sev CVEs[/] (NVD) — {len(nvd)}", show_lines=False)
        t.add_column("CVE", style="yellow bold")
        t.add_column("CVSS", justify="right")
        t.add_column("Sev")
        t.add_column("Modified")
        t.add_column("Summary")
        for v in nvd[:25]:
            t.add_row(v["id"], f"{v.get('score', '')}", v.get("sev", ""), v["added"], (v["desc"] or "")[:80])
        console.print(t)


def main():
    ap = argparse.ArgumentParser(prog="zeroday")
    ap.add_argument("mode", nargs="?", default="scan",
                    help="scan (default) | watch (diff vs last run)")
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--cvss", type=float, default=7.0)
    ap.add_argument("--topic", type=str, default=None,
                    help="filter by vendor/product keyword (e.g. linux, vmware, chrome, cisco)")
    ap.add_argument("--no-nvd", action="store_true")
    ap.add_argument("--no-kev", action="store_true")
    args = ap.parse_args()

    console.print(Panel.fit(
        f"[bold]zeroday[/] window=[cyan]{args.days}d[/] min CVSS=[cyan]{args.cvss}[/] topic=[cyan]{args.topic or '*'}[/] mode=[cyan]{args.mode}[/]",
        border_style="cyan"))

    kev = [] if args.no_kev else fetch_kev(args.days, args.topic)
    nvd = [] if args.no_nvd else fetch_nvd(args.days, args.cvss, args.topic)

    if args.mode == "watch":
        seen = load_state()
        new_kev = [v for v in kev if v["id"] not in seen]
        new_nvd = [v for v in nvd if v["id"] not in seen]
        render(new_kev, new_nvd, "new since last watch")
        seen.update(v["id"] for v in kev + nvd)
        save_state(seen)
        if not new_kev and not new_nvd:
            console.print("[green]no new items[/]")
    else:
        render(kev, nvd, "scan")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except requests.RequestException as e:
        console.print(f"[red]network error: {e}[/]")
        sys.exit(1)
