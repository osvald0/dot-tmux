# /// script
# dependencies = ["pillow", "pyte"]
# ///
"""Redraw session-picker.png, run-details.png and agent-status.png.

Runs the installed `runs popup` in a temporary tmux server with sample panes, a
temporary registry and a stubbed `gh`: uv run docs/images/capture.py
"""

import codecs
import fcntl
import json
import os
import pty
import select
import shutil
import struct
import subprocess
import tempfile
import termios
import time
from pathlib import Path

import pyte
from PIL import Image, ImageDraw, ImageFont

OUTPUT = Path(__file__).resolve().parent
ROOT = OUTPUT.parents[1]
WORK = Path(tempfile.mkdtemp(prefix="dot-tmux-capture-"))
RUNS = Path.home() / ".local/bin/runs"
SOCKET = str(Path(tempfile.mkdtemp(prefix="dtc", dir="/tmp")) / "s")
COLUMNS, LINES = 150, 24
NOW = 1796472600

(WORK / "bin").mkdir(parents=True)
(WORK / "clock").mkdir()
(WORK / "clock/sitecustomize.py").write_text(
    "import os, time\n"
    "if 'CAPTURE_TIME' in os.environ:\n"
    "    time.time = lambda: float(os.environ['CAPTURE_TIME'])\n"
)
ENV = dict(
    os.environ,
    PYTHONPATH=str(WORK / "clock"),
    CAPTURE_TIME=str(NOW),
    TZ="UTC",
    TERM="xterm-256color",
    RUNS_DB=str(WORK / "sessions.sqlite3"),
    RUNS_DIR=str(WORK / "legacy"),
    TMUX=f"{SOCKET},0,0",
    PATH=f"{WORK / 'bin'}:" + os.environ["PATH"],
)
ENV.pop("TMUX_PANE", None)
COLORS = dict(
    black="#45475a", red="#f38ba8", green="#a6e3a1", brown="#f9e2af", blue="#89b4fa",
    magenta="#f5c2e7", cyan="#94e2d5", white="#bac2de", brightblack="#585b70",
    brightred="#f38ba8", brightgreen="#a6e3a1", brightbrown="#f9e2af", brightblue="#89b4fa",
    brightmagenta="#f5c2e7", brightcyan="#94e2d5", brightwhite="#a6adc8",
)
FAKE_GH = """#!/bin/sh
case "$1 $2 $3" in
  "pr view https://github.com/acme/app/pull/112")
    echo '{"state":"MERGED","isDraft":false,"additions":96,"deletions":12,"mergeable":"UNKNOWN","statusCheckRollup":[{"name":"lint","status":"COMPLETED","conclusion":"SUCCESS"}]}' ;;
  "pr view https://github.com/acme/app/pull/118")
    echo '{"state":"OPEN","isDraft":false,"additions":284,"deletions":31,"mergeable":"MERGEABLE","statusCheckRollup":[{"name":"lint","status":"COMPLETED","conclusion":"FAILURE"},{"name":"test","status":"COMPLETED","conclusion":"SUCCESS"},{"name":"build","status":"COMPLETED","conclusion":"SUCCESS"}]}' ;;
  "pr view https://github.com/acme/app/pull/121")
    echo '{"state":"OPEN","isDraft":true,"additions":96,"deletions":12,"mergeable":"MERGEABLE","statusCheckRollup":[{"name":"lint","status":"COMPLETED","conclusion":"SUCCESS"},{"name":"test","status":"IN_PROGRESS","conclusion":""}]}' ;;
  "api graphql -F")
    case "$4" in
      n=118) echo '{"data":{"repository":{"pullRequest":{"reviewThreads":{"nodes":[{"isResolved":false,"comments":{"nodes":[{"author":{"login":"claude[bot]"}}]}},{"isResolved":false,"comments":{"nodes":[{"author":{"login":"sam"}}]}}]}}}}}' ;;
      *) echo '{"data":{"repository":{"pullRequest":{"reviewThreads":{"nodes":[]}}}}}' ;;
    esac ;;
esac
"""


def color(value, default):
    if value == "default":
        return default
    return COLORS.get(value, "#" + value)


def render(screen, name):
    font_dir = Path.home() / "Library/Fonts"
    regular = ImageFont.truetype(str(font_dir / "JetBrainsMono-Regular.ttf"), 20)
    bold = ImageFont.truetype(str(font_dir / "JetBrainsMono-Bold.ttf"), 20)
    cell_width, cell_height, padding = 12, 26, 8
    canvas = Image.new(
        "RGB",
        (screen.columns * cell_width + padding * 2, screen.lines * cell_height + padding * 2),
        "#282a36",
    )
    draw = ImageDraw.Draw(canvas)
    for row in range(screen.lines):
        for column in range(screen.columns):
            cell = screen.buffer[row][column]
            foreground = color(cell.fg, "#cdd6f4")
            background = color(cell.bg, "#282a36")
            if cell.reverse:
                foreground, background = background, foreground
            left = padding + column * cell_width
            top = padding + row * cell_height
            draw.rectangle(
                (left, top, left + cell_width - 1, top + cell_height - 1), fill=background
            )
            draw.text((left, top), cell.data, font=bold if cell.bold else regular, fill=foreground)
    canvas.save(OUTPUT / f"{name}.png", optimize=True)
    print(name, canvas.size)


def crop_cells(screen, left, top, width, height):
    result = pyte.Screen(width, height)
    for row in range(height):
        for column in range(width):
            result.buffer[row][column] = screen.buffer[top + row][left + column]
    return result


def tmux(*args):
    return subprocess.check_output(["tmux", "-S", SOCKET, *args], env=ENV, text=True).strip()


def drain(descriptor, stream, duration=0.6):
    decoder = codecs.getincrementaldecoder("utf-8")("replace")
    deadline = time.monotonic() + duration
    while time.monotonic() < deadline:
        ready, _, _ = select.select([descriptor], [], [], max(0, deadline - time.monotonic()))
        if ready:
            stream.feed(decoder.decode(os.read(descriptor, 65536)))


def transcript(question):
    file = WORK / "docs-session.jsonl"
    entries = [
        {"type": "user", "timestamp": "2026-12-05T12:00:00Z", "message": {"content": "Tidy the setup docs."}},
        {
            "type": "assistant",
            "timestamp": "2026-12-05T12:01:00Z",
            "message": {
                "content": [
                    {
                        "type": "tool_use",
                        "name": "AskUserQuestion",
                        "input": {"questions": [{"question": question}]},
                    }
                ]
            },
        },
    ]
    file.write_text("\n".join(json.dumps(entry) for entry in entries) + "\n")
    return str(file)


def at(ago):
    return dict(ENV, CAPTURE_TIME=str(NOW - ago))


def register(target, agent, status, session_id, title, usage, transcript_path="", ago=0):
    pane = tmux("display-message", "-p", "-t", target, "#{pane_id}")
    for key, value in [
        ("agent_status", status),
        ("agent_type", agent),
        ("agent_session_id", session_id),
        ("agent_status_since", str(NOW - ago)),
        ("agent_usage", usage),
    ]:
        tmux("set-option", "-p", "-t", pane, "@" + key, value)
    payload = {"session_id": session_id, "cwd": "/projects/app", "transcript_path": transcript_path}
    subprocess.run(
        [str(RUNS), "session", status, "--agent", agent, "--pane", pane, "--socket", SOCKET, "--title", title],
        input=json.dumps(payload), env=at(ago), text=True, check=True,
    )


def track(run_id, session_id, agent, state, phase, prs=(), note="", ago=0):
    command = [str(RUNS), "set", run_id, "--session", session_id, "--agent", agent, "--repo", "app",
               "--state", state, "--phase", phase]
    if note:
        command += ["--note", note]
    subprocess.run(command, env=at(ago), check=True, capture_output=True)
    for pr in prs:
        subprocess.run([str(RUNS), "set", run_id, "--pr", pr], env=at(ago), check=True, capture_output=True)


def capture():
    gh = WORK / "bin/gh"
    gh.write_text(FAKE_GH)
    gh.chmod(0o755)
    theme = Path.home() / ".config/tmux/plugins/catppuccin/tmux/themes/catppuccin_mocha_tmux.conf"
    lines = (ROOT / "tmux.conf").read_text().splitlines()
    safe = [line for line in lines if not line.startswith(("run ", "set-hook "))]
    config = WORK / "tmux.conf"
    config.write_text(
        f"source-file {theme}\n" + "\n".join(safe)
        + "\nset -g status-style bg=#1e1e2e,fg=#cdd6f4\nset -g status-right \"\"\n"
        "set -g default-shell /bin/sh\nset -g default-terminal xterm-256color\n"
        "set -g status-interval 1\nset -g automatic-rename off\n"
        "set -g popup-style bg=#1e1e2e,fg=#cdd6f4\nset -g popup-border-style fg=#45475a\n"
    )
    subprocess.run(
        ["tmux", "-S", SOCKET, "-f", str(config), "new-session", "-d", "-s", "work",
         "-n", "APP-101 Login", "-x", str(COLUMNS), "-y", str(LINES), "/bin/cat"],
        env=ENV, check=True,
    )
    client = master = None
    try:
        for name in ["APP-102 Search", "APP-103 Profile", "APP-104 Checkout"]:
            tmux("new-window", "-d", "-t", "work", "-n", name, "/bin/cat")
        tmux("new-session", "-d", "-s", "docs", "-n", "Setup docs", "/bin/cat")

        register("work:0", "claude", "waiting", "s101", "APP-101", "41.2M (39.8M cached) · $18.40", ago=540)
        track("APP-101", "s101", "claude", "waiting", "8 bot review",
              ("https://github.com/acme/app/pull/112", "https://github.com/acme/app/pull/118"),
              "1 check(s) failed, 2 open thread(s)", ago=540)
        register("work:1", "codex", "working", "s102", "APP-102", "12.9M (12.1M cached) · $6.05", ago=20)
        track("APP-102", "s102", "codex", "running", "5 implement", ago=20)
        register("work:2", "claude", "done", "s103", "APP-103", "22.4M (21.0M cached) · $9.70", ago=240)
        track("APP-103", "s103", "claude", "running", "7 local review",
              ("https://github.com/acme/app/pull/121",), ago=240)
        register("work:3", "claude", "error", "s104", "APP-104", "3.3M (3.0M cached) · $1.48", ago=180)
        track("APP-104", "s104", "claude", "running", "2 consistency check", ago=180)
        register("docs:0", "claude", "waiting", "s201", "Tidy the setup docs",
                 "2.1M (1.9M cached) · $0.92", transcript("Should the README keep the Linux steps?"), ago=480)

        tmux("set-option", "-g", "status-right", f"#({RUNS} bar)")
        tmux("select-window", "-t", "work:0")
        master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", LINES, COLUMNS, 0, 0))
        client = subprocess.Popen(
            ["tmux", "-S", SOCKET, "attach-session", "-t", "work"],
            stdin=slave, stdout=slave, stderr=slave, env=ENV,
        )
        os.close(slave)
        screen = pyte.Screen(COLUMNS, LINES)
        screen.report_device_status = lambda *args, **kwargs: None
        stream = pyte.Stream(screen)
        drain(master, stream, 2.5)
        render(crop_cells(screen, 0, LINES - 1, COLUMNS, 1), "agent-status")
        os.write(master, b"\x02a")
        drain(master, stream, 2.0)
        render(screen, "session-picker")
        os.write(master, b"d")
        drain(master, stream, 2.0)
        render(screen, "run-details")
        os.write(master, b"q")
        drain(master, stream)
    finally:
        if master is not None:
            os.close(master)
        subprocess.run(["tmux", "-S", SOCKET, "kill-server"], capture_output=True)
        if client:
            client.terminate()
            client.wait(timeout=5)


try:
    capture()
finally:
    shutil.rmtree(WORK, ignore_errors=True)
    shutil.rmtree(Path(SOCKET).parent, ignore_errors=True)
