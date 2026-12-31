# /// script
# dependencies = ["pillow", "pyte"]
# ///
import codecs
import fcntl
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
SOCKET = str(Path(tempfile.mkdtemp(prefix="dtc", dir="/tmp")) / "s")
COLUMNS, LINES = 150, 24
WINDOWS = [
    ("APP-101 Login", "waiting"),
    ("APP-102 Search", "working"),
    ("APP-103 Profile", "done"),
    ("APP-104 Checkout", "error"),
    ("APP-105 Settings", "ready"),
]
ENV = dict(os.environ, TZ="UTC", TERM="xterm-256color", TMUX="")
ENV.pop("TMUX_PANE", None)
COLORS = dict(
    black="#45475a", red="#f38ba8", green="#a6e3a1", brown="#f9e2af", blue="#89b4fa",
    magenta="#f5c2e7", cyan="#94e2d5", white="#bac2de", brightblack="#585b70",
    brightred="#f38ba8", brightgreen="#a6e3a1", brightbrown="#f9e2af", brightblue="#89b4fa",
    brightmagenta="#f5c2e7", brightcyan="#94e2d5", brightwhite="#a6adc8",
)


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


def last_line(screen):
    result = pyte.Screen(screen.columns, 1)
    for column in range(screen.columns):
        result.buffer[0][column] = screen.buffer[screen.lines - 1][column]
    return result


def tmux(*args):
    return subprocess.check_output(["tmux", "-S", SOCKET, *args], env=ENV, text=True).strip()


def drain(descriptor, stream, duration):
    decoder = codecs.getincrementaldecoder("utf-8")("replace")
    deadline = time.monotonic() + duration
    while time.monotonic() < deadline:
        ready, _, _ = select.select([descriptor], [], [], max(0, deadline - time.monotonic()))
        if ready:
            stream.feed(decoder.decode(os.read(descriptor, 65536)))


def capture():
    theme = Path.home() / ".config/tmux/plugins/catppuccin/tmux/themes/catppuccin_mocha_tmux.conf"
    lines = (ROOT / "tmux.conf").read_text().splitlines()
    safe = [line for line in lines if not line.startswith(("run ", "set-hook "))]
    config = WORK / "tmux.conf"
    config.write_text(
        f"source-file {theme}\n" + "\n".join(safe)
        + "\nset -g status-style bg=#1e1e2e,fg=#cdd6f4\nset -g status-right \"\"\n"
        "set -g default-shell /bin/sh\nset -g default-terminal xterm-256color\n"
        "set -g automatic-rename off\n"
    )
    first, *rest = WINDOWS
    subprocess.run(
        ["tmux", "-S", SOCKET, "-f", str(config), "new-session", "-d", "-s", "work",
         "-n", first[0], "-x", str(COLUMNS), "-y", str(LINES), "/bin/cat"],
        env=ENV, check=True,
    )
    client = master = None
    try:
        for name, _ in rest:
            tmux("new-window", "-d", "-t", "work", "-n", name, "/bin/cat")
        for index, (_, status) in enumerate(WINDOWS):
            tmux("set-option", "-p", "-t", f"work:{index}", "@agent_status", status)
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
        drain(master, pyte.Stream(screen), 2.5)
        render(last_line(screen), "agent-status")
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
