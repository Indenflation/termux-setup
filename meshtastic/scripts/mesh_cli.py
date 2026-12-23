#!/usr/bin/env python3
"""mesh CLI subcommands: status | nodes | send | trace | info | listen"""
from __future__ import annotations
import sys, time, argparse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from mesh_common import connect


def cmd_status(args):
    iface = connect(args.port)
    my = iface.getMyNodeInfo()
    print(f"port:      {iface.devPath}")
    print(f"my id:     {my.get('num','?')}  ({my.get('user', {}).get('shortName','?')})")
    print(f"longName:  {my.get('user', {}).get('longName','?')}")
    print(f"hw model:  {my.get('user', {}).get('hwModel','?')}")
    print(f"firmware:  {iface.metadata.firmwareVersion if iface.metadata else '?'}")
    pos = my.get("position", {})
    if pos:
        print(f"gps:       lat={pos.get('latitude')} lon={pos.get('longitude')} alt={pos.get('altitude')}")
    dm = my.get("deviceMetrics", {})
    if dm:
        print(f"battery:   {dm.get('batteryLevel','?')}%  v={dm.get('voltage','?')}  airUtil={dm.get('airUtilTx','?')}")
    iface.close()


def cmd_nodes(args):
    iface = connect(args.port)
    nodes = iface.nodes or {}
    print(f"{'nodeId':12} {'short':8} {'long':24} {'rssi':>5} {'snr':>5} {'lastSeen':>8}")
    for nid, n in nodes.items():
        user = n.get("user", {})
        print(f"{nid:12} {user.get('shortName','?'):8} {user.get('longName','?'):24} "
              f"{n.get('rssi','?'):>5} {n.get('snr','?'):>5} {n.get('lastHeard','?'):>8}")
    iface.close()


def cmd_send(args):
    iface = connect(args.port)
    dest = args.dest
    msg = " ".join(args.msg)
    if dest in ("^all", "all", "broadcast"):
        iface.sendText(msg)
    else:
        iface.sendText(msg, destinationId=dest)
    print(f"sent: {msg!r} -> {dest}")
    time.sleep(1)  # let outbound packet flush
    iface.close()


def cmd_trace(args):
    iface = connect(args.port)
    r = iface.sendTraceRoute(dest=args.dest, hopLimit=7)
    print(r)
    iface.close()


def cmd_info(args):
    iface = connect(args.port)
    print(iface.metadata)
    print(iface.getMyUser())
    print(iface.localNode.channels)
    iface.close()


def cmd_listen(args):
    """Print every incoming TEXT_MESSAGE to stdout — pipe to ntfy for pushes."""
    from pubsub import pub
    iface = connect(args.port)
    def on_recv(packet, interface):
        try:
            d = packet.get("decoded", {})
            if d.get("portnum") != "TEXT_MESSAGE_APP":
                return
            frm = packet.get("fromId", "?")
            txt = d.get("text", "")
            print(f"[{frm}] {txt}", flush=True)
        except Exception as e:
            print(f"(listen err: {e})", file=sys.stderr)
    pub.subscribe(on_recv, "meshtastic.receive")
    print("listening (Ctrl-C to stop)...", file=sys.stderr)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    iface.close()


def main():
    ap = argparse.ArgumentParser(prog="mesh")
    ap.add_argument("--port", help="serial port (default: auto-detect)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("status", "nodes", "info", "listen"):
        sub.add_parser(name)
    ps = sub.add_parser("send"); ps.add_argument("dest"); ps.add_argument("msg", nargs="+")
    pt = sub.add_parser("trace"); pt.add_argument("dest")
    args = ap.parse_args()
    {
        "status": cmd_status, "nodes": cmd_nodes, "send": cmd_send,
        "trace": cmd_trace, "info": cmd_info, "listen": cmd_listen,
    }[args.cmd](args)


if __name__ == "__main__":
    try:
        main()
    except SystemExit as e:
        if isinstance(e.code, str): print(e, file=sys.stderr)
        sys.exit(2 if e.code else 0)
