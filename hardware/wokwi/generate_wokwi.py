#!/usr/bin/env python3
"""Generate the Wokwi diagram for a chessbit node chain + ESP32.

Builds `diagram.json`: an ESP32-DevKitC, N custom 74HC165 node registers
chained Q7->DS, a pushbutton per node standing in for the hall sensor
(pressed = magnet = active-low), and the shared CLK/LOAD bus.  Also copies
the REAL firmware modules (config, board_state, boardlink) next to the demo
so the Wokwi build runs the actual driver rather than a re-implementation.

Default is one 8-node rank -- enough to show the node<->ESP32 read path
working end to end.  Bump N to model more of the board.

Run:  python3 hardware/wokwi/generate_wokwi.py [N]
"""

import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FW = os.path.join(HERE, "..", "..", "firmware")

CLK, LOAD, MISO = "GPIO18", "GPIO5", "GPIO19"   # match firmware/config.py


def build_diagram(n):
    parts = [{"type": "board-esp32-devkit-c-v4", "id": "esp",
              "top": 0, "left": 0, "attrs": {}}]
    connections = []

    for i in range(1, n + 1):
        u, b = "u{}".format(i), "b{}".format(i)
        row = (i - 1) * 90
        parts.append({"type": "chip-74hc165", "id": u,
                      "top": row, "left": 330, "attrs": {}})
        parts.append({"type": "wokwi-pushbutton", "id": b,
                      "top": row + 10, "left": 180,
                      "attrs": {"color": "green", "label": "sq{}".format(i)}})

        # Shared clock and load bus to every register.
        connections.append(["esp:" + CLK, u + ":CP", "green", []])
        connections.append(["esp:" + LOAD, u + ":PL", "gold", []])
        # Sensor button: node D7, pulled low when pressed (magnet present).
        connections.append([u + ":D7", b + ":1.l", "violet", []])
        connections.append([b + ":2.l", "esp:GND.1", "black", []])

    # Serial data path: register 1's Q7 -> ESP32 MISO; each DS from the next.
    connections.append(["u1:Q7", "esp:" + MISO, "blue", []])
    for i in range(1, n):
        connections.append(["u{}:DS".format(i), "u{}:Q7".format(i + 1),
                            "blue", []])
    # Last register's DS is left low (its internal pulldown = the 100k / GND).

    return {"version": 1, "author": "chessbit", "editor": "wokwi",
            "parts": parts, "connections": connections}


def snapshot_firmware():
    """Copy the real driver modules flat next to the demo so Wokwi's flat
    flash FS can import them unchanged."""
    for rel in ("config.py", "lib/board_state.py", "lib/boardlink.py"):
        src = os.path.join(FW, rel)
        dst = os.path.join(HERE, os.path.basename(rel))
        shutil.copyfile(src, dst)
    return ["config.py", "board_state.py", "boardlink.py"]


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    diagram = build_diagram(n)
    with open(os.path.join(HERE, "diagram.json"), "w") as f:
        json.dump(diagram, f, indent=2)
        f.write("\n")
    copied = snapshot_firmware()
    print("wrote diagram.json  ({} nodes, {} parts, {} wires)".format(
        n, len(diagram["parts"]), len(diagram["connections"])))
    print("snapshotted real firmware modules: " + ", ".join(copied))


if __name__ == "__main__":
    main()
