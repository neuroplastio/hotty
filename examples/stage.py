#!/usr/bin/env python3
"""A reversible slide with a live terminal clock. Run in a 0.13 host.

Drag the header right, reverse and let go. Then tap to commit.
Pass --delay to hold the program's answer for 1.5 s. Press q to exit.
"""
from pathlib import Path
import shutil
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "clients/python"))
from hotty import Hotty, Placement, place_at  # noqa: E402

WIDTH, HEIGHT = 24, 4
STYLE = "<style>body{margin:0;padding:1ch;color:white;background:#235854}</style>"


def plan(rev, cell, native):
    w, h = cell.w, cell.h
    side = (rev - 1) % 2

    def pose(right, live=False):
        x = (2 + 28 * right) * w
        pane = {"id": "pane", "src": "preview"}
        if native and live:
            pane["cells"] = "clock"
        else:
            pane["r"] = [x, 5 * h, WIDTH * w, HEIGHT * h]
        header = {"id": "bar", "src": "header", "r": [x, h, WIDTH * w, 3 * h]}
        if live:
            header["hit"] = {"tap": "slide", "left" if right else "right": "slide"}
        return [header, pane]

    route = {"views": pose(1 - side), "distance": 28 * w, "threshold": 10 * w}
    return {"rev": rev, "views": pose(side, True), "routes": {"slide": route}}


def run(term, caps, delay):
    native = caps.has("cells")
    rev = 1

    def install():
        with term.sync():
            if native:
                x = 2 + 28 * ((rev - 1) % 2)
                term.write("\033[2J" + place_at("clock", x, 5, Placement(WIDTH, HEIGHT)))
            term.write("\033[H")
            p = plan(rev, caps.cell_css, native)
            if rev > 1:
                p["ack"] = "slide"
            term.motion("scene", 56, 10, p)
            tick()

    def tick():
        if native:
            col = 4 + 28 * ((rev - 1) % 2)
            term.write(f"\033[7;{col}HLive VT  {time.strftime('%H:%M:%S')}")

    term.write("\033[?1049h\033[?25l\033[H")
    try:
        term.doc("scene", "<p>Slide</p>")
        term.source("header", "scene", WIDTH, 3, STYLE + "Drag or tap   /   q")
        term.source("preview", "scene", WIDTH, HEIGHT, STYLE + "Document preview")
        if native:
            term.cells("clock")
        install()
        while True:
            term.read(0.25)
            messages, keys = term.take()
            if b"q" in keys or b"\003" in keys:
                return
            for message in messages:
                reply = message.reply()
                if reply and not reply.ok:
                    raise RuntimeError(f"{reply.re} failed with {reply.code}")
                ev = message.event()
                if (ev and ev.surface == "scene" and ev.kind == "motion"
                        and ev.rev() == rev and ev.target == "slide"):
                    if delay:
                        time.sleep(1.5)
                    rev += 1
                    install()
            tick()
    finally:
        for name in ("scene", "clock", "header", "preview"):
            term.delete(name)
        term.write("\033[?25h\033[?1049l")


def main():
    size = shutil.get_terminal_size()
    if sys.stdin.isatty() and sys.stdout.isatty() and size.columns >= 56 and size.lines >= 10:
        with Hotty.raw():
            term = Hotty()
            caps = term.query()
            if caps and caps.v == "0.13" and caps.has("motion") and caps.cell_css:
                return run(term, caps, "--delay" in sys.argv)
    print("Slide needs a Hotty 0.13 motion host and a 56 by 10 terminal.")
    print("Local time", time.strftime("%H:%M:%S"))


if __name__ == "__main__":
    main()
