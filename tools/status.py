#!/usr/bin/env python3
"""Project status overview: which artifacts exist, where, how fresh.

Run directly or via `make status`; also appended to `make all`.
Pure CPython, no dependencies.
"""

import os
import re
import sys
import time

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))


def human_size(n):
    for unit in ("B", "kB", "MB"):
        if n < 1024 or unit == "MB":
            return "{:.0f} {}".format(n, unit) if unit == "B" \
                else "{:.1f} {}".format(n, unit)
        n /= 1024.0


def human_age(mtime):
    d = time.time() - mtime
    if d < 90:
        return "just now"
    if d < 5400:
        return "{:.0f} min ago".format(d / 60)
    if d < 129600:
        return "{:.0f} h ago".format(d / 3600)
    return "{:.0f} d ago".format(d / 86400)


def row(label, relpath, note=""):
    path = os.path.join(ROOT, relpath)
    if os.path.exists(path):
        st = os.stat(path)
        print("  [x] {:<34} {:<52} {:>8}  {}".format(
            label, relpath, human_size(st.st_size), human_age(st.st_mtime))
            + ("  " + note if note else ""))
        return True
    print("  [ ] {:<34} {:<52} {}".format(label, relpath, "MISSING"
          + (" -- " + note if note else "")))
    return False


def count_tests():
    n = 0
    tdir = os.path.join(ROOT, "firmware", "tests")
    for fn in os.listdir(tdir):
        if fn.startswith("test_") and fn.endswith(".py"):
            n += len(re.findall(r"\n    def test_",
                                open(os.path.join(tdir, fn)).read()))
    return n


def main():
    missing = 0
    print("chessbit -- project status ({})".format(ROOT))

    print("\nHardware -- chessbit node v1 (primary, per-square module):")
    for args in (
        ("PCB", "hardware/kicad/sensor-node/sensor-node.kicad_pcb"),
        ("Schematic", "hardware/kicad/sensor-node/sensor-node.kicad_sch"),
        ("Render (top view)", "hardware/kicad/sensor-node/render-top.png"),
        ("Render (bottom view)",
         "hardware/kicad/sensor-node/render-bottom.png", "run: make renders"),
        ("Fabrication zip (JLCPCB)",
         "hardware/kicad/sensor-node/sensor-node-24mm-gerbers.zip",
         "run: make gerbers"),
    ):
        missing += not row(*args)

    print("\nHardware -- chessbit strip v1 (alternative, 8-square row):")
    for args in (
        ("PCB (pitch 50 mm)", "hardware/kicad/sensor-strip/sensor-strip.kicad_pcb"),
        ("Schematic", "hardware/kicad/sensor-strip/sensor-strip.kicad_sch"),
        ("Render (top view)", "hardware/kicad/sensor-strip/render-top.png"),
        ("Render (bottom view)",
         "hardware/kicad/sensor-strip/render-bottom.png", "run: make renders"),
        ("Fabrication zip (JLCPCB)",
         "hardware/kicad/sensor-strip/sensor-strip-pitch50-gerbers.zip",
         "run: make gerbers"),
    ):
        missing += not row(*args)

    print("\nGenerators / engineering record:")
    for args in (
        ("Node PCB generator", "hardware/generator/generate_node_pcb.py"),
        ("Node schematic generator", "hardware/generator/generate_node_sch.py"),
        ("Strip PCB generator", "hardware/generator/generate_strip_pcb.py"),
        ("Strip schematic generator", "hardware/generator/generate_strip_sch.py"),
        ("Decision record", "hardware/DECISIONS.md"),
        ("BOM", "hardware/bom.csv"),
    ):
        missing += not row(*args)

    print("\nFirmware (MicroPython / ESP32):")
    for args in (
        ("Entry point", "firmware/main.py"),
        ("Configuration", "firmware/config.py"),
        ("Move tracker", "firmware/lib/tracker.py"),
        ("Chain decode / debounce", "firmware/lib/board_state.py"),
        ("SPI driver", "firmware/lib/boardlink.py"),
    ):
        missing += not row(*args)
    print("      {} unit tests in firmware/tests/  (make test)".format(
        count_tests()))

    print("\nHost tools:")
    for args in (
        ("Serial monitor", "tools/monitor.py"),
        ("Pipeline simulator", "tools/simulate.py"),
        ("Netlist checker", "tools/check_netlist.py"),
    ):
        missing += not row(*args)

    print("\nDocumentation (Hungarian):")
    missing += not row("Front page", "README.md")
    docs = sorted(fn for fn in os.listdir(os.path.join(ROOT, "docs"))
                  if fn.endswith(".md"))
    for fn in docs:
        missing += not row(fn.split("-", 1)[1][:-3].replace("-", " "),
                           "docs/" + fn)

    build = os.path.join(ROOT, "build")
    if os.path.isdir(build):
        rpts = sorted(fn for fn in os.listdir(build) if fn.endswith(".rpt"))
        print("\nLatest check reports in build/: {} file(s)"
              " (make drc / erc / drc-all)".format(len(rpts)))

    print()
    if missing:
        print("status: {} artifact(s) missing -- see above.".format(missing))
        return 1
    print("status: all artifacts present.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
