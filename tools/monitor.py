#!/usr/bin/env python3
"""Host-side serial monitor for the chessbit board.

Reads JSON-line events from the ESP32, pretty-prints the game, collects
moves and can dump them as a UCI move list (paste into any engine/GUI, or
convert with python-chess).

Usage:
    python3 monitor.py [PORT] [BAUD]
    python3 monitor.py /dev/tty.usbserial-0001 115200

Type commands (fen / board / raw / undo / sync / reset / promote q) and
press Enter to forward them to the board.
"""

import json
import sys
import threading

try:
    import serial  # pyserial
except ImportError:
    sys.exit("pyserial is required:  pip install pyserial")

DEFAULT_BAUD = 115200

PIECE_ART = {
    'K': '♔', 'Q': '♕', 'R': '♖', 'B': '♗', 'N': '♘', 'P': '♙',
    'k': '♚', 'q': '♛', 'r': '♜', 'b': '♝', 'n': '♞', 'p': '♟',
}


def render_fen(fen):
    rows = fen.split()[0].split('/')
    out = []
    for i, row in enumerate(rows):
        line = ["{} ".format(8 - i)]
        for ch in row:
            if ch.isdigit():
                line.append(". " * int(ch))
            else:
                line.append(PIECE_ART.get(ch, ch) + " ")
        out.append("".join(line))
    out.append("  a b c d e f g h")
    return "\n".join(out)


def reader(port, moves):
    for raw in port:
        raw = raw.decode(errors="replace").strip()
        if not raw:
            continue
        try:
            ev = json.loads(raw)
        except ValueError:
            print(raw)          # non-JSON debug output from the board
            continue
        kind = ev.get("ev")
        if kind == "move":
            moves.append(ev["uci"])
            n = (len(moves) + 1) // 2
            dots = "." if ev["color"] == "w" else "..."
            extra = " x{}".format(ev["capture"]) if ev.get("capture") else ""
            print("\n{}{} {}{}   [{}]".format(n, dots, ev["uci"], extra,
                                              " ".join(ev.get("flags", []))))
            print(render_fen(ev["fen"]))
        elif kind == "newgame":
            moves.clear()
            print("\n=== NEW GAME ===")
        elif kind == "undo":
            if moves:
                moves.pop()
            print("undo -> {}".format(ev["fen"]))
        elif kind in ("pending", "desync"):
            print("[{}] vacated={} filled={}".format(
                kind, ev.get("vacated"), ev.get("filled")))
        else:
            print(raw)


def main():
    dev = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyUSB0"
    baud = int(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_BAUD
    port = serial.Serial(dev, baud, timeout=1)
    moves = []
    t = threading.Thread(target=reader, args=(port, moves), daemon=True)
    t.start()
    print("Connected to {} @ {}. Commands: fen board raw undo sync reset "
          "promote <qrbn> | 'moves' prints the UCI list, Ctrl-C quits."
          .format(dev, baud))
    try:
        for line in sys.stdin:
            line = line.strip()
            if line == "moves":
                print(" ".join(moves) or "(no moves)")
            elif line:
                port.write((line + "\n").encode())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
