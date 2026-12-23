#!/usr/bin/env python3
"""
qrfile — split a file into a sequence of QR codes for air-gapped exfil,
         or reassemble a file from camera-scanned QRs.

Output format (encoded in each QR):
    <seq>/<total>\x1e<base64-chunk>

Reassembly is order-tolerant (we sort by seq).
"""
import sys, os, base64, argparse, subprocess, json
from pathlib import Path

CHUNK = 1024  # bytes per QR; conservative for reliability


def split_cmd(args):
    data = Path(args.path).read_bytes()
    b64 = base64.b64encode(data).decode()
    total = (len(b64) + CHUNK - 1) // CHUNK
    outdir = Path(args.outdir or (args.path + ".qrs"))
    outdir.mkdir(exist_ok=True)
    for i in range(total):
        seq = i + 1
        chunk = b64[i * CHUNK:(i + 1) * CHUNK]
        payload = f"{seq}/{total}\x1e{chunk}"
        png = outdir / f"{seq:04d}.png"
        subprocess.run(["qrencode", "-s", "6", "-l", "M", "-o", str(png), payload], check=True)
    meta = {"name": Path(args.path).name, "total": total, "bytes": len(data)}
    (outdir / "meta.json").write_text(json.dumps(meta, indent=2))
    print(f"{total} QR(s) in {outdir}  (file: {meta['name']}  size: {meta['bytes']}B)")


def reassemble_cmd(args):
    """Accept paths to PNGs; decode each with zbarimg; reassemble."""
    chunks = {}
    total = None
    for p in args.images:
        out = subprocess.run(["zbarimg", "--quiet", "--raw", p],
                             capture_output=True, text=True)
        raw = out.stdout.strip()
        if "\x1e" not in raw:
            print(f"skip (no seq): {p}", file=sys.stderr); continue
        head, chunk = raw.split("\x1e", 1)
        seq, tot = head.split("/")
        total = int(tot)
        chunks[int(seq)] = chunk
    if total is None:
        raise SystemExit("no valid QRs decoded")
    missing = [i for i in range(1, total + 1) if i not in chunks]
    if missing:
        raise SystemExit(f"missing seq numbers: {missing}")
    b64 = "".join(chunks[i] for i in sorted(chunks))
    data = base64.b64decode(b64)
    out = args.output or "qrfile.out"
    Path(out).write_bytes(data)
    print(f"reassembled {len(data)}B into {out}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("split"); sp.add_argument("path"); sp.add_argument("-o", "--outdir")
    sr = sub.add_parser("reassemble"); sr.add_argument("images", nargs="+"); sr.add_argument("-o", "--output")
    args = ap.parse_args()
    (split_cmd if args.cmd == "split" else reassemble_cmd)(args)


if __name__ == "__main__":
    main()
