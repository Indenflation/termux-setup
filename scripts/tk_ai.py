#!/usr/bin/env python3
"""
tk-ai — TUI that routes natural-language intents to termux-toolkit scripts
via a local llama.cpp model.

Flow per turn:
  1. User types what they want
  2. We ask the local model to emit JSON: {"script": "...", "args": [...], "reason": "..."}
     or {"ask": "question for user"} if it needs more info
  3. We show what we're going to run, wait for Enter (or 'e' to edit, 'n' to cancel)
  4. We execute, stream output back to the TUI
  5. Loop

The llama-server is launched on demand and reused for the session.
"""
import os, sys, json, re, time, signal, subprocess, atexit, shlex, threading
from pathlib import Path
import requests
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.syntax import Syntax
from rich.markdown import Markdown
from rich.table import Table

TK = Path(os.environ.get("TK_HOME", Path.home() / "termux-toolkit"))
BIN = TK / "bin"
MODEL = TK / "models" / "qwen2.5-1.5b-instruct-q4_k_m.gguf"
PORT = int(os.environ.get("TK_AI_PORT", "8710"))
BASE = f"http://127.0.0.1:{PORT}"
PIDFILE = Path.home() / ".tk-ai.pid"
LOGFILE = Path.home() / ".tk-ai.log"

console = Console()


def parse_script_desc(path: Path) -> str:
    """Pull the one-line purpose from a script's second line (`# name — purpose`)."""
    try:
        with open(path, "r", errors="replace") as f:
            for i, line in enumerate(f):
                if i > 6:
                    break
                m = re.match(r"\s*#\s*\S+\s+[-—–]\s+(.+)", line)
                if m:
                    return m.group(1).strip()
    except Exception:
        pass
    return ""


def list_scripts() -> list:
    out = []
    for p in sorted(BIN.iterdir()):
        if p.is_file() and os.access(p, os.X_OK):
            out.append({"name": p.name, "desc": parse_script_desc(p)})
    return out


def server_running() -> bool:
    try:
        r = requests.get(f"{BASE}/health", timeout=1)
        return r.status_code == 200 and r.json().get("status") == "ok"
    except Exception:
        return False


def start_server():
    if server_running():
        return
    if not MODEL.exists():
        console.print(f"[red]Model missing: {MODEL}[/]")
        sys.exit(2)
    console.print("[dim]booting local model (first query is slow)...[/]")
    logf = open(LOGFILE, "ab")
    # context 4096, 4 threads (Snapdragon 8 Gen 3 has 8 but 4 is optimal for 1.5B)
    # Fully detach so the server survives after this TUI exits — stop with `tk-ai stop`.
    proc = subprocess.Popen([
        "llama-server",
        "-m", str(MODEL),
        "--port", str(PORT),
        "--host", "127.0.0.1",
        "-c", "4096",
        "-t", "4",
        "--jinja",
        "--log-disable",
    ], stdout=logf, stderr=logf, stdin=subprocess.DEVNULL, start_new_session=True)
    PIDFILE.write_text(str(proc.pid))

    for _ in range(60):
        if server_running():
            return
        time.sleep(0.5)
    console.print("[red]server failed to start — see ~/.tk-ai.log[/]")
    sys.exit(2)


def stop_server(silent=False):
    if not PIDFILE.exists():
        if not silent:
            console.print("no server running")
        return
    try:
        pid = int(PIDFILE.read_text().strip())
        os.killpg(os.getpgid(pid), signal.SIGTERM)
    except Exception:
        pass
    PIDFILE.unlink(missing_ok=True)
    if not silent:
        console.print("[yellow]stopped[/]")


SYSTEM_PROMPT_TEMPLATE = """You are a tool-routing agent for the termux-toolkit, a CLI toolkit on an Android phone running Termux.

When the user asks you to do something, respond with ONE of:
  A) A JSON object `{{"script": "<name>", "args": [<args>], "reason": "<brief why>"}}` — to run a toolkit command.
  B) A JSON object `{{"shell": "<raw command>", "reason": "<brief why>"}}` — for a one-off non-toolkit command (nmap, curl, etc).
  C) A JSON object `{{"ask": "<question>"}}` — if you need clarification before deciding.
  D) A JSON object `{{"chat": "<reply>"}}` — for pure conversational replies (no action).

Rules:
- Output ONLY the JSON object. No prose around it, no code fences.
- `args` is a list of strings. Scripts that take a host/CIDR need it in args.
- Prefer toolkit scripts to raw shell when one exists.
- If unsure between two scripts, ask (option C).

Available toolkit scripts (name — purpose):
{scripts}
"""


def build_system_prompt():
    lines = []
    for s in list_scripts():
        lines.append(f"- {s['name']} — {s['desc']}")
    return SYSTEM_PROMPT_TEMPLATE.format(scripts="\n".join(lines))


def _chat_local(history):
    payload = {"messages": history, "temperature": 0.2, "top_p": 0.9, "max_tokens": 400, "stream": False}
    r = requests.post(f"{BASE}/v1/chat/completions", json=payload, timeout=120)
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"].strip()


def _chat_cloud_api(history):
    """Direct Anthropic API — needs ANTHROPIC_API_KEY."""
    import anthropic
    client = anthropic.Anthropic()
    # The anthropic API splits system from messages
    system = ""
    msgs = []
    for m in history:
        if m["role"] == "system":
            system = m["content"]
        else:
            msgs.append(m)
    resp = client.messages.create(
        model=os.environ.get("TK_AI_CLAUDE_MODEL", "claude-sonnet-4-6"),
        system=system, messages=msgs, max_tokens=400, temperature=0.2)
    return resp.content[0].text.strip()


def _chat_cloud_cli(history):
    """Shell to `claude -p` using the user's existing Claude Code auth."""
    # Compose: everything after the last user message is new; feed full history as JSON
    system = next((m["content"] for m in history if m["role"] == "system"), "")
    user_last = next((m["content"] for m in reversed(history) if m["role"] == "user"), "")
    prompt = f"<system_rules>\n{system}\n</system_rules>\n\n<user_request>\n{user_last}\n</user_request>"
    cp = subprocess.run(
        ["claude", "-p", "--output-format", "text", prompt],
        capture_output=True, text=True, timeout=120,
    )
    if cp.returncode != 0:
        raise RuntimeError(cp.stderr.strip() or "claude cli failed")
    return cp.stdout.strip()


def chat(history, user_msg, mode="local"):
    history.append({"role": "user", "content": user_msg})
    try:
        if mode == "cloud":
            if os.environ.get("ANTHROPIC_API_KEY"):
                content = _chat_cloud_api(history)
            else:
                content = _chat_cloud_cli(history)
        else:
            content = _chat_local(history)
    except Exception as e:
        return {"error": str(e)}, None
    history.append({"role": "assistant", "content": content})
    # Strip optional code fences; grab the first {...} JSON object
    clean = re.sub(r"```(?:json)?\s*|\s*```", "", content).strip()
    m = re.search(r"\{.*\}", clean, re.DOTALL)
    if not m:
        return {"chat": content}, content
    try:
        return json.loads(m.group(0)), content
    except json.JSONDecodeError:
        return {"chat": content}, content


def confirm_and_run(cmd: list) -> int:
    """Show the command, ask for Enter/edit/cancel, execute, stream output."""
    console.print(Panel(Syntax(" ".join(shlex.quote(c) for c in cmd), "bash"),
                        title="[bold cyan]about to run[/]", border_style="cyan"))
    choice = Prompt.ask("[bold]ENTER[/] to run, [yellow]e[/] edit, [red]n[/] cancel",
                        default="", show_default=False).strip().lower()
    if choice == "n":
        console.print("[dim]cancelled[/]")
        return -1
    if choice == "e":
        new_line = Prompt.ask("edit command", default=" ".join(shlex.quote(c) for c in cmd))
        try:
            cmd = shlex.split(new_line)
        except ValueError as e:
            console.print(f"[red]bad quoting: {e}[/]")
            return -1

    console.rule(style="green")
    try:
        p = subprocess.run(cmd, check=False)
        rc = p.returncode
    except FileNotFoundError:
        console.print(f"[red]not found: {cmd[0]}[/]")
        return -1
    console.rule(style="green")
    if rc != 0:
        console.print(f"[yellow]exit {rc}[/]")
    return rc


def banner(mode: str):
    label = "[bold cyan]tk-ai[/]"
    if mode == "cloud":
        label = "[bold magenta]tk-ai (cloud / Claude)[/]"
    console.print(Panel.fit(
        f"{label} — AI routes you to toolkit scripts\n"
        "[dim]type 'help' for commands, 'quit' to exit[/]",
        border_style="cyan" if mode == "local" else "magenta"))


def print_help():
    scripts = list_scripts()
    t = Table(title="Available toolkit scripts", show_lines=False)
    t.add_column("name", style="cyan")
    t.add_column("purpose")
    for s in scripts:
        t.add_row(s["name"], s["desc"])
    console.print(t)
    console.print()
    console.print("[bold]TUI commands:[/]")
    console.print("  [cyan]help[/]            show this")
    console.print("  [cyan]scripts[/]         list toolkit scripts")
    console.print("  [cyan]!raw <cmd>[/]      run a raw shell command (skip the model)")
    console.print("  [cyan]reset[/]           clear chat memory")
    console.print("  [cyan]stop[/]            stop the local model server")
    console.print("  [cyan]quit[/] / Ctrl-D   exit")


def main():
    argv = sys.argv[1:]
    mode = "local"
    while argv:
        a = argv[0]
        if a in ("stop", "kill"):
            stop_server(); return
        if a == "serve":
            start_server()
            console.print(f"server up at {BASE} (pid {PIDFILE.read_text().strip()})")
            return
        if a in ("--cloud", "cloud", "-c"):
            mode = "cloud"; argv.pop(0); continue
        if a in ("--local", "local", "-l"):
            mode = "local"; argv.pop(0); continue
        if a in ("-h", "--help"):
            print("usage: tk-ai [local|cloud] [serve|stop]"); return
        break

    banner(mode)
    if mode == "local":
        start_server()
    else:
        if not os.environ.get("ANTHROPIC_API_KEY"):
            # try the CLI path by checking availability
            cp = subprocess.run(["which", "claude"], capture_output=True)
            if cp.returncode != 0:
                console.print("[red]cloud mode needs ANTHROPIC_API_KEY or the claude CLI on PATH[/]")
                sys.exit(2)
    sys_prompt = build_system_prompt()
    history = [{"role": "system", "content": sys_prompt}]

    while True:
        try:
            user = console.input("[bold magenta]> [/]").strip()
        except (EOFError, KeyboardInterrupt):
            console.print()
            break
        if not user:
            continue
        low = user.lower()
        if low in ("quit", "exit", "q"):
            break
        if low == "help":
            print_help()
            continue
        if low == "scripts":
            print_help()
            continue
        if low == "reset":
            history = [{"role": "system", "content": sys_prompt}]
            console.print("[dim]memory cleared[/]")
            continue
        if low == "stop":
            stop_server()
            console.print("[dim]restart with any prompt[/]")
            continue
        if user.startswith("!raw "):
            raw = user[5:].strip()
            if not raw:
                continue
            confirm_and_run(["bash", "-lc", raw])
            continue

        with console.status("[dim]thinking...[/]", spinner="dots"):
            parsed, raw = chat(history, user, mode=mode)

        if "error" in parsed:
            console.print(f"[red]model error: {parsed['error']}[/]")
            continue
        if "ask" in parsed:
            console.print(Panel(parsed["ask"], title="[bold yellow]model asks[/]", border_style="yellow"))
            continue
        if "chat" in parsed:
            console.print(Panel(Markdown(parsed["chat"]), border_style="dim"))
            continue
        if "shell" in parsed:
            console.print(f"[dim]reason: {parsed.get('reason', '')}[/]")
            confirm_and_run(["bash", "-lc", parsed["shell"]])
            continue
        if "script" in parsed:
            name = parsed["script"]
            args = parsed.get("args", []) or []
            path = BIN / name
            if not path.exists():
                console.print(f"[red]model picked unknown script: {name}[/]")
                continue
            console.print(f"[dim]reason: {parsed.get('reason', '')}[/]")
            confirm_and_run([str(path), *[str(a) for a in args]])
            continue
        console.print(f"[yellow]unexpected model output:[/] {raw}")


if __name__ == "__main__":
    main()
