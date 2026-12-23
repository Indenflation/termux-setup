#!/usr/bin/env python3
"""
explain — route command output to the AI for a plain-English explanation.

Reads stdin (or --file). Prepends a "what am I looking at?" system prompt.
Uses the same backends as tk-ai:
  * local llama-server if up
  * ANTHROPIC_API_KEY if set
  * `claude -p` CLI fallback

Called from a pipe:
    nmapscan 192.168.1.5 | explain
    cat ~/scans/foo.nmap | explain --cloud
    zeroday --topic apple | explain
"""
import os, sys, argparse, subprocess, json
import requests

BASE_LOCAL = f"http://127.0.0.1:{os.environ.get('TK_AI_PORT','8710')}"
SYSTEM = (
    "You are a terminal-output explainer. The user will paste the output of a "
    "command from their pentest/IT toolkit. Explain in 3-8 sentences: "
    "(1) what the command's output is showing, "
    "(2) the notable findings or anomalies, "
    "(3) what they might sensibly do next. "
    "Keep it human. No markdown headings."
)


def local_ready() -> bool:
    try:
        r = requests.get(f"{BASE_LOCAL}/health", timeout=1)
        return r.status_code == 200 and r.json().get("status") == "ok"
    except Exception:
        return False


def ask_local(text: str) -> str:
    r = requests.post(f"{BASE_LOCAL}/v1/chat/completions", timeout=120, json={
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user",   "content": f"Explain this output:\n\n{text}"},
        ],
        "temperature": 0.4, "max_tokens": 500,
    })
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"].strip()


def ask_cloud_api(text: str) -> str:
    import anthropic
    client = anthropic.Anthropic()
    resp = client.messages.create(
        model=os.environ.get("TK_AI_CLAUDE_MODEL", "claude-sonnet-4-6"),
        system=SYSTEM,
        messages=[{"role": "user", "content": f"Explain this output:\n\n{text}"}],
        max_tokens=600, temperature=0.4)
    return resp.content[0].text.strip()


def ask_cloud_cli(text: str) -> str:
    prompt = f"<system>\n{SYSTEM}\n</system>\n\n<output>\n{text}\n</output>\n\nExplain."
    cp = subprocess.run(["claude", "-p", "--output-format", "text", prompt],
                        capture_output=True, text=True, timeout=120)
    if cp.returncode != 0:
        raise RuntimeError(cp.stderr.strip() or "claude cli failed")
    return cp.stdout.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cloud", action="store_true", help="prefer Claude (API or CLI)")
    ap.add_argument("--file", help="read from file instead of stdin")
    ap.add_argument("--max-chars", type=int, default=12000,
                    help="truncate the input to this many chars (default 12k)")
    args = ap.parse_args()

    text = (open(args.file).read() if args.file else sys.stdin.read()).strip()
    if not text:
        print("no input", file=sys.stderr); sys.exit(2)
    if len(text) > args.max_chars:
        text = text[:args.max_chars] + f"\n...[truncated {len(text) - args.max_chars} chars]"

    try:
        if args.cloud or not local_ready():
            if os.environ.get("ANTHROPIC_API_KEY"):
                out = ask_cloud_api(text)
            else:
                out = ask_cloud_cli(text)
        else:
            out = ask_local(text)
    except Exception as e:
        print(f"explain failed: {e}", file=sys.stderr); sys.exit(1)
    print(out)


if __name__ == "__main__":
    main()
