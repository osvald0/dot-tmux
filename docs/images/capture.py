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
SOCKETS = Path(tempfile.mkdtemp(prefix="dtc", dir="/tmp"))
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


def tmux(socket, *args):
    return subprocess.check_output(["tmux", "-S", socket, *args], env=ENV, text=True).strip()


def drain(descriptor, feed, duration):
    deadline = time.monotonic() + duration
    while time.monotonic() < deadline:
        ready, _, _ = select.select([descriptor], [], [], max(0, deadline - time.monotonic()))
        if ready:
            feed(os.read(descriptor, 65536))


def capture(columns, lines, shoot):
    socket = str(SOCKETS / shoot.__name__)
    theme = Path.home() / ".config/tmux/plugins/catppuccin/tmux/themes/catppuccin_mocha_tmux.conf"
    config_lines = (ROOT / "tmux.conf").read_text().splitlines()
    safe = [line for line in config_lines if not line.startswith(("run ", "set-hook ", "source-file "))]
    config = WORK / "tmux.conf"
    config.write_text(
        f"source-file {theme}\n" + "\n".join(safe)
        + "\nset -g status-style bg=#1e1e2e,fg=#cdd6f4\nset -g status-right \"\"\n"
        "set -g default-shell /bin/sh\nset -g default-terminal xterm-256color\n"
        "set -g automatic-rename off\n"
    )
    first, *rest = WINDOWS
    subprocess.run(
        ["tmux", "-S", socket, "-f", str(config), "new-session", "-d", "-s", "work",
         "-n", first[0], "-x", str(columns), "-y", str(lines), "/bin/cat"],
        env=ENV, check=True,
    )
    client = master = None
    try:
        for name, _ in rest:
            tmux(socket, "new-window", "-d", "-t", "work", "-n", name, "/bin/cat")
        for index, (_, status) in enumerate(WINDOWS):
            tmux(socket, "set-option", "-p", "-t", f"work:{index}", "@agent_status", status)
        tmux(socket, "new-session", "-d", "-s", "docs", "-n", "Setup docs", "/bin/cat")
        tmux(socket, "select-window", "-t", "work:0")
        master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", lines, columns, 0, 0))
        client = subprocess.Popen(
            ["tmux", "-S", socket, "attach-session", "-t", "work"],
            stdin=slave, stdout=slave, stderr=slave, env=ENV,
        )
        os.close(slave)
        screen = pyte.Screen(columns, lines)
        screen.report_device_status = lambda *args, **kwargs: None
        stream = pyte.Stream(screen)
        decoder = codecs.getincrementaldecoder("utf-8")("replace")

        def feed(data):
            stream.feed(decoder.decode(data))

        drain(master, feed, 2.5)
        shoot(master, screen, feed)
    finally:
        if master is not None:
            os.close(master)
        subprocess.run(["tmux", "-S", socket, "kill-server"], capture_output=True)
        if client:
            client.terminate()
            client.wait(timeout=5)


def status_bar(master, screen, feed):
    render(last_line(screen), "agent-status")


def session_tree(master, screen, feed):
    os.write(master, b"\x02s")
    drain(master, feed, 1.5)
    os.write(master, b"+")
    drain(master, feed, 1.5)
    shown = "\n".join(screen.display)
    if "4: APP-105 Settings" not in shown or "+ docs:" not in shown:
        raise SystemExit("The session tree did not open and expand:\n" + shown)
    render(screen, "session-tree")


try:
    capture(150, 24, status_bar)
    capture(132, 30, session_tree)
finally:
    shutil.rmtree(WORK, ignore_errors=True)
    shutil.rmtree(SOCKETS, ignore_errors=True)
