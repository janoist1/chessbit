#!/usr/bin/env python3
"""chessbit bench -- menu-driven test CLI for the assembled hardware.

    python3 tools/chessbit.py            # menu
    python3 tools/chessbit.py node       # run one command directly

The connection to the ESP32 is set up once and the menu holds it open, so
there is no reconnecting between commands.

To add a command: write a fn(board) function and add it to the COMMANDS
list -- the menu, the help and the command-line launch pick it up on their own.
"""

import argparse
import collections
import itertools
import os
import re
import shutil
import sys
import time

from bench import (BOLD, DIM, GREEN, HW_REV, MAGNET, NO_MAGNET, OFF, RED, REPO,
                   UNSTABLE, YELLOW, Board, Cbreak, chain_extent, chain_len,
                   classify, explain_idle, find_port, is_reply, stuck_pins)

POLL_S = 0.05
MAGNET_TIMEOUT_S = 30.0
PROBE_LEN = 72          # 64 board positions plus a tail to inspect.


# --------------------------------------------------------------------------
# 1 -- single node on the jig
# --------------------------------------------------------------------------

def _test_one(board, keys):
    """Run one board on the jig.  Returns (ok, reason)."""
    board.open(1)

    off = board.call("_rd()")
    if off != NO_MAGNET:
        return False, explain_idle(off)
    print("  no magnet:     0x%02X OK — bring the magnet" % NO_MAGNET)

    keys.drain()
    deadline = time.monotonic() + MAGNET_TIMEOUT_S
    while True:
        raw = board.call("_watch(%d)" % MAGNET)
        if raw == MAGNET:
            print("  magnet:        0x%02X DETECTED" % MAGNET)
            return True, "ok"
        if HW_REV == 2 and raw != UNSTABLE and classify(raw) in ("dead", "frozen"):
            return False, explain_idle(raw)
        if keys.pressed():
            return False, ("the sensor did not react to the magnet -- U1 reversed, "
                           "bad part, or the magnet is too far away")
        if time.monotonic() > deadline:
            return False, "timed out waiting for the magnet"
        time.sleep(POLL_S)


def cmd_node(board):
    """Finished nodes one at a time, assembly-line style."""
    passed, failed, n = 0, [], 0
    print("Enter = measure, q = back to the menu\n")
    while True:
        cmd = input("[%s%d pass%s / %s%d fail%s] node on the jig, Enter> "
                    % (GREEN, passed, OFF, RED, len(failed), OFF)).strip()
        if cmd.lower() == "q":
            break

        n += 1
        try:
            with Cbreak() as k:
                ok, why = _test_one(board, k)
        finally:
            board.close_chain()

        if ok:
            passed += 1
            print("  %s#%d: PASS%s\n" % (GREEN, n, OFF))
        else:
            failed.append(n)
            print("  %s#%d: FAIL — %s%s\n" % (RED, n, why, OFF))
        sys.stdout.write("\a" if ok else "\a\a")
        sys.stdout.flush()

    print("=== %d measured: %s%d pass%s, %s%d fail%s ==="
          % (n, GREEN, passed, OFF, RED, len(failed), OFF))
    if failed:
        print("failed units: %s" % ", ".join(str(i) for i in failed))


# --------------------------------------------------------------------------
# 2 -- a chain of nodes wired together
# --------------------------------------------------------------------------

LENGTH_SAMPLES = 8      # frames averaged when measuring the chain length


def measure_length(board, samples=LENGTH_SAMPLES):
    """Return (length, best frame, lengths seen across samples).

    V2 length counts D0 markers even when the sensor sees a magnet. V1
    R1 tail zeros also represent magnets, so use NODES_WIRED when set.
    """
    board.open(PROBE_LEN)
    best, best_data, seen = (-1, -1), None, set()
    for _ in range(max(1, samples)):
        data = board.read_bytes()
        n = chain_len(data)
        seen.add(n)
        span = chain_extent(data) if HW_REV == 2 else n
        if (n, span) > best:
            best, best_data = (n, span), data

    replies, span = best
    wired = wired_count()
    if wired is None:
        return replies, best_data, seen
    if replies != wired:
        print("  %sthe chain answers with %d nodes, the config says %d -- "
              "either a piece sits at the end of the chain, or a solder joint is missing%s"
              % (DIM, replies, wired, OFF))
    # The configured count is the authority, but a chain that answers past
    # it is a real surprise worth keeping rather than truncating away.
    return max(span, wired), best_data, {wired}


def probe_span(board):
    """Include blank positions before the last reply when indexing squares."""
    n, data, seen = measure_length(board)
    return max(n, chain_extent(data)), data, seen


def wired_count():
    """Physical count override for the legacy chain."""
    import config

    n = getattr(config, "NODES_WIRED", None) if HW_REV == 1 else None
    return n if n else None


def warn_unstable(seen):
    """Say so when the length wobbled -- that is a fault in itself.

    Only meaningful while the length is actually being measured; with
    config.NODES_WIRED set, measure_length() reports one fixed length and
    there is nothing to wobble.
    """
    if len(seen) > 1:
        print("  %sWOBBLING length: %s -- intermittent solder joint in the chain%s"
              % (YELLOW, "/".join(str(x) for x in sorted(seen)), OFF))


def report_pin_faults(data, n):
    """Report a failed idle test or a high reading on a grounded input."""
    broken, untidy = [], []
    for i in range(n):
        byte = data[i]
        if byte == NO_MAGNET:
            continue
        state = classify(byte)
        if state == "idle":
            untidy.append((i, byte))
        else:
            broken.append((i, byte))

    for i, byte in broken:
        if classify(byte) in ("dead", "frozen"):
            print("  %sFAULT  node #%d%s: %s" % (RED, i + 1, OFF, explain_idle(byte)))
            continue
        print("  %sFAULT  node #%d: 0x%02X%s — the sensor bit is low even without a "
              "magnet, this square will never trigger." % (RED, i + 1, byte, OFF))
        print("         Suspect pin 6 (D7) of the 74HC165 or the U1 sensor: "
              "U1 was fitted reversed, its OUT pin shorts to GND, or it is dead.")
    for i, byte in untidy:
        print("  %spass   node #%d: 0x%02X%s — %s floating, but this is an %sunused "
              "pin%s: the square works."
              % (YELLOW, i + 1, byte, OFF,
                 ", ".join("pin " + p for p in stuck_pins(byte)),
                 BOLD, OFF))
    if untidy:
        print("  %sCheck the ground solder joints of the floating pins while the board is at hand.%s"
              % (DIM, OFF))
    return [i for i, _ in broken]


def render(data, n, seen, live):
    """One line per state change.

    · idle, ● magnet, ? stray bit, x missing or stuck reply.
    """
    cells = []
    for i in range(n):
        b = data[i]
        state = classify(b)
        if not live[i] or state in ("dead", "frozen"):
            cells.append("%sx%s" % (RED, OFF))
        elif state == "piece":
            cells.append("%s●%s" % (GREEN, OFF))
        elif b == NO_MAGNET:
            cells.append("%s·%s" % (DIM, OFF))
        else:
            cells.append("%s?%s" % (YELLOW, OFF))   # live, but a pin is open
    hits = [str(i + 1) for i in range(n)
            if live[i] and classify(data[i]) == "piece"]
    tail = ("  → %s" % ", ".join(hits)) if hits else ""
    left = len([i for i in range(n) if live[i] and not seen[i]])
    return "  %s%s   %s(%d still untouched)%s" % (
        " ".join(cells), tail, DIM, left, OFF)


def cmd_chain(board):
    """Nodes wired together: length, order, missing link."""
    input("Move the magnets away from the chain, then press Enter> ")

    n, data, seen = probe_span(board)
    warn_unstable(seen)
    if n == 0:
        board.close_chain()
        print("  %sNo live node found.%s First byte: 0x%02X — check the "
              "ESP32↔node #1 wiring (3V3, GND, CLK, LOAD, DATA)."
              % (RED, OFF, data[0] if data else 0))
        return

    if HW_REV == 2:
        print("  %s%d responding nodes%s, the last one at position %d."
              % (BOLD, chain_len(data), OFF, n))
    else:
        print("  %s%d nodes%s in the chain." % (BOLD, n, OFF))
    report_pin_faults(data, n)
    junk = [i for i in range(n, len(data)) if data[i] != 0x00]
    if junk:
        print("  %sGarbage after the end of the chain (0x%02X at byte %d) — "
              "or there are more nodes than are responding.%s"
              % (YELLOW, data[junk[0]], junk[0] + 1, OFF))

    answer = input("  Is this right? Enter = yes, or type the correct number> ").strip()
    if answer:
        try:
            n = int(answer)
        except ValueError:
            print("  not a number, keeping %d" % n)
    board.close_chain()
    board.open(n)

    # With all magnets removed, check that each sensor can read high.
    base = board.read_bytes()
    live = [classify(base[i]) == "idle" for i in range(n)]
    dead = [i + 1 for i in range(n) if not live[i]]
    if dead:
        print("  %sDark even without a magnet: %s%s — these are not live nodes."
              % (RED, ", ".join(map(str, dead)), OFF))
        print("  %sEither the chain is shorter than you thought, or these boards do not "
              "get power / data.%s" % (DIM, OFF))

    print("\n  Drag the magnet along the chain, from one node to the next.")
    print("  %sAny key = done.%s\n" % (DIM, OFF))

    seen = [False] * n
    prev = None          # last state printed
    pending = None       # candidate state, waiting to repeat
    smear = 0
    try:
        with Cbreak() as k:
            k.drain()
            while True:
                data = board.read_bytes()
                # Only the live bytes decide whether anything happened: a
                # byte that is not a working node floats, and its flicker
                # would otherwise print a new (identical-looking) line on
                # every single poll.
                state = bytes(data[i] for i in range(n) if live[i])
                if state == pending and state != prev:
                    # Same reading twice in a row -- real, not a glitch.
                    hits = [i for i in range(n)
                            if live[i] and classify(data[i]) == "piece"]
                    for i in hits:
                        seen[i] = True
                    if len(hits) > 2:
                        smear += 1
                    print(render(data, n, seen, live))
                    prev = state
                pending = state
                if k.pressed():
                    break
                time.sleep(POLL_S)
    finally:
        board.close_chain()

    tested = [i for i in range(n) if live[i]]
    missing = [i + 1 for i in tested if not seen[i]]
    print("\n=== %d bytes, %d live, %s%d responded to the magnet%s ==="
          % (n, len(tested), GREEN, len(tested) - len(missing), OFF))
    if dead:
        print("%snot live: %s%s — first check their power (J1 3V3/GND) and the "
              "DATA link coming from the node before them."
              % (RED, ", ".join(map(str, dead)), OFF))
    if missing:
        print("%sdid not respond: %s%s" % (RED, ", ".join(map(str, missing)), OFF))
        print("  If a contiguous tail is missing, the DATA wire before the first "
              "entry of the list is open; if it is a single number, that node is bad.")
    if smear:
        print("%sOne magnet triggered 3+ nodes, %d times.%s"
              % (YELLOW, smear, OFF))
        print("  This is typically an %sopen LOAD (/PL) or CLK bus%s: "
              "without the latch the 74HC165 does not shift out its own sensor but "
              "the byte its neighbor shifted in during the previous round, so one "
              "magnet shows up at several indices." % (BOLD, OFF))
        print("  Measure the J1 LOAD and CLK pads against those of node #1, "
              "starting from the first index of the smear.")


# --------------------------------------------------------------------------
# 3 -- work out which node sits under which square
# --------------------------------------------------------------------------

FILES = "abcdefgh"

# The three orientation flags in config.py, in the order build_node_map takes
# them.  Every physical mounting of the array is one of these eight.
FLAGS = ("NODE_SERPENTINE", "NODES_FROM_RANK8", "NODE_FIRST_IS_FILE_H")


def sq_index(name):
    """'e4' -> 27, with a1 = 0 and rank-major order (the firmware's order)."""
    name = name.strip().lower()
    if len(name) != 2 or name[0] not in FILES or name[1] not in "12345678":
        return None
    return (int(name[1]) - 1) * 8 + FILES.index(name[0])


def sq_name(index):
    return "%s%d" % (FILES[index % 8], index // 8 + 1)


def candidates(rows, cols):
    """Every flag combination, each with its node-index -> square-index map."""
    from lib.board_state import build_node_map

    out = []
    for flags in itertools.product((True, False), repeat=3):
        m = build_node_map(rows=rows, cols=cols, serpentine=flags[0],
                           rows_from_rank8=flags[1], first_col_is_file_h=flags[2])
        # build_node_map indexes by chain BIT position; node k lands on k*8.
        out.append((flags, [m[k * 8] for k in range(rows * cols)]))
    return out


def lit_node(board, n):
    """Which node currently sees a magnet?  None / -1 for none / several."""
    data = board.read_bytes()
    hits = [i for i in range(n) if data[i] == MAGNET]
    if not hits:
        return None
    if len(hits) > 1:
        return -1
    return hits[0]


def cmd_mapping(board):
    """Which node sits under which square -- work out the config flags."""
    n, _, seen = probe_span(board)
    warn_unstable(seen)
    board.close_chain()
    if n == 0:
        print("  %sNo live node found.%s" % (RED, OFF))
        return
    rows = cols = 8
    if n != rows * cols:
        print("  %sThe chain is %d nodes long, not 64.%s The mapping assumes 8x8, "
              "so this is informational only." % (YELLOW, n, OFF))
    print("  %d nodes. Put a piece (magnet) on the requested square, then press Enter.\n" % n)

    board.open(n)
    left = candidates(rows, cols)
    asked = []
    for want in ("a1", "h1", "a8", "h8"):
        if len(left) <= 1:
            break
        raw = input("  Magnet on square %s%s%s, Enter (s = skip)> "
                    % (BOLD, want, OFF)).strip().lower()
        if raw == "s":
            continue
        node = lit_node(board, n)
        if node is None:
            print("    %sno magnet detected%s — move it closer and retry"
                  % (RED, OFF))
            continue
        if node == -1:
            print("    %smultiple nodes trigger at once%s — use only one magnet"
                  % (RED, OFF))
            continue
        target = sq_index(want)
        print("    node #%d" % (node + 1))
        asked.append((want, node))
        left = [(f, m) for f, m in left if m[node] == target]
        if not left:
            print("    %sThis fits none of the possible layouts.%s"
                  % (RED, OFF))
            print("    Either the chain order differs from what the firmware knows, "
                  "or you mistyped the square.")
            return

    if not asked:
        board.close_chain()
        return

    print("\n=== result ===")
    if len(left) > 1:
        print("%s%d layouts still fit%s — measure one more corner."
              % (YELLOW, len(left), OFF))
    flags, m = left[0]
    for name, value in zip(FLAGS, flags):
        print("%s = %s" % (name, value))
    print("%sNODE_ROWS = %d / NODE_COLS = %d%s" % (DIM, rows, cols, OFF))
    print("\nCopy this into firmware/config.py.")

    # Live check: read the array back through the map that was just derived.
    print("\n  Check: move the piece and I print the square. "
          "%sAny key = done.%s" % (DIM, OFF))
    prev = None
    try:
        with Cbreak() as k:
            k.drain()
            while True:
                data = board.read_bytes()
                hits = sorted(sq_name(m[i]) for i in range(n)
                              if data[i] == MAGNET)
                if hits != prev:
                    print("    %s" % (", ".join(hits) if hits else "—"))
                    prev = hits
                if k.pressed():
                    break
                time.sleep(POLL_S)
    finally:
        board.close_chain()


# --------------------------------------------------------------------------
# 4 -- hunt an intermittent joint by watching the chain length
# --------------------------------------------------------------------------

def cmd_wiggle(board):
    """Hunt an intermittent contact: the chain length live while you poke around."""
    input("Move the magnets away from the chain, then press Enter> ")
    board.open(PROBE_LEN)
    print("\n  Poke the solder joints and wires one by one. The number is the chain")
    print("  length — where it jumps, there is the fault.")
    print("  %sAny key = done.%s\n" % (DIM, OFF))

    tally = {}
    prev = None
    try:
        with Cbreak() as k:
            k.drain()
            while True:
                data = board.read_bytes()
                n = chain_len(data)
                tally[n] = tally.get(n, 0) + 1
                if n != prev:
                    bar = "█" * n
                    print("  %s%2d%s  %s" % (BOLD, n, OFF, bar))
                    prev = n
                if k.pressed():
                    break
                time.sleep(POLL_S)
    finally:
        board.close_chain()

    if not tally:
        return
    best = max(tally, key=tally.get)
    total = sum(tally.values())
    print("\n=== %d measurements ===" % total)
    for n in sorted(tally):
        share = 100.0 * tally[n] / total
        mark = "  %s<-- most frequent%s" % (DIM, OFF) if n == best else ""
        print("  %2d node: %5.1f%%%s" % (n, share, mark))

    if len(tally) == 1:
        print("\n%sThe length stayed at %d throughout — this is not a contact fault but a "
              "permanent open circuit.%s" % (YELLOW, best, OFF))
    else:
        low = min(tally)
        print("\n%sThe length fluctuates (%d..%d) — contact fault.%s"
              % (YELLOW, low, max(tally), OFF))
        if HW_REV == 2:
            print("  Find the position of the dropping node with the scan command.")
        else:
            print("  The suspect joint is between %snode %d J2%s and %snode %d J1%s "
                  "(that is where the chain stops in the worst case)."
                  % (BOLD, low, OFF, BOLD, low + 1, OFF))
            print("  Check all 5 pads on both sides: the length depends only on "
                  "DATA, but a 3V3/GND contact fault looks the same.")


# --------------------------------------------------------------------------
# 5 -- live 8x8 view of the board
# --------------------------------------------------------------------------

def square_to_node(rows, cols):
    """square index (a1 = 0) -> node index, using the config.py flags."""
    from lib.board_state import build_node_map
    import config

    m = build_node_map(rows=rows, cols=cols,
                       serpentine=config.NODE_SERPENTINE,
                       rows_from_rank8=config.NODES_FROM_RANK8,
                       first_col_is_file_h=config.NODE_FIRST_IS_FILE_H)
    out = {}
    for node in range(rows * cols):
        out[m[node * 8]] = node          # D7 is the first bit of each byte
    return out



ANSI = re.compile(r"\033\[[0-9;?]*[A-Za-z]")


def clip(line, width):
    """Cut a line to `width` visible columns, keeping its colour codes.

    A line longer than the terminal wraps onto a second row, but the
    redraw moves the cursor up by the number of *logical* lines -- so one
    wrapped line pushes the whole frame down by one row every poll, which
    is what filled the screen with repeated rank-8 headers.  Clipping
    makes one logical line occupy exactly one row again.
    """
    out, shown, i = [], 0, 0
    while i < len(line):
        m = ANSI.match(line, i)
        if m:
            out.append(m.group())
            i = m.end()
            continue
        if shown >= width:
            break
        out.append(line[i])
        shown += 1
        i += 1
    return "".join(out) + OFF


def redraw(lines, height):
    """Paint `lines` over the previous frame.  Returns the new height."""
    width = max(20, shutil.get_terminal_size((80, 24)).columns - 1)
    if height:
        sys.stdout.write("\033[%dA" % height)
    for line in lines:
        sys.stdout.write("\033[2K" + clip(line, width) + "\n")
    sys.stdout.write("\033[J")          # wipe anything the shorter frame left
    sys.stdout.flush()
    return len(lines)


# --------------------------------------------------------------------------
# live fault watcher, shared by the board view
# --------------------------------------------------------------------------

LOG_DIR = os.path.join(REPO, "logs")
DEBOUNCE_FRAMES = 3         # frames a new state must hold before it counts
CHATTER_WINDOW_S = 30.0     # how far back a bouncing square is remembered
CHATTER_HITS = 20           # transitions in that window before it is a fault


def untidy(byte):
    """True if a grounded input is reading high -- cosmetic, D7 still good."""
    return classify(byte) in ("idle", "piece") and byte not in (NO_MAGNET, MAGNET)


class Watcher:
    """Follows a live chain, records what goes wrong, writes a log file.

    The board view polls twenty times a second, so anything that logs per
    frame produces megabytes of nothing.  This logs transitions only, and
    collapses the one failure that would otherwise flood the file: when a
    node stops shifting, every node behind it reads 0xFF at once, so a
    single event names the run instead of forty naming themselves.
    """

    def __init__(self, n, sq2node, path=None):
        self.n = n
        self.node_square = {node: sq for sq, node in sq2node.items()}
        self.state = ["idle"] * n
        # A state only becomes real once it has held for a few frames.
        # Without this, a magnet moved across the hysteresis band of a
        # DRV5032 produces a burst of genuine edges that look exactly like
        # a joint making and breaking contact -- and the square under the
        # user's hand was being reported as broken.
        self.pending = ["idle"] * n
        self.pending_for = [0] * n
        self.frames = 0
        self.started = time.time()
        self.events = []                       # (ts, text) real faults
        self.warnings = []                     # cosmetic, the square works
        self.counts = collections.Counter()    # (node, kind) -> times seen
        self.flips = collections.defaultdict(collections.deque)
        self.chattering = set()
        self.frozen_from = None

        if path is None:
            os.makedirs(LOG_DIR, exist_ok=True)
            path = os.path.join(LOG_DIR, time.strftime("board-%Y%m%d-%H%M%S.log"))
        self.path = path
        self.fh = open(path, "a", buffering=1)
        self._write("start: %d nodes in the chain" % n)

    # -- plumbing ---------------------------------------------------------

    def square(self, node):
        sq = self.node_square.get(node)
        if sq is None:
            return "node %d" % (node + 1)
        return "%s%d (node %d)" % ("abcdefgh"[sq % 8], sq // 8 + 1, node + 1)

    def _write(self, text):
        self.fh.write("%s  %s\n" % (time.strftime("%H:%M:%S"), text))

    def _event(self, text, fault=True):
        """Record one fault.  A cosmetic one is a warning, not an error.

        A high reading on a grounded spare pin leaves the sensor bit usable.
        """
        bucket = self.events if fault else self.warnings
        bucket.append((time.time() - self.started, text))
        self._write(("FAULT " if fault else "WARN  ") + text)

    def _once(self, node, kind, text, fault=True):
        """Log a fault the first time only; after that just keep counting.

        A node whose pin keeps floating re-enters that state several times
        a second, and logging each one buried eight minutes of real events
        under 131 identical lines.  The count carries how persistent it is;
        the line only has to say it happened.
        """
        self.counts[(node, kind)] += 1
        if self.counts[(node, kind)] == 1:
            self._event(text, fault)

    # -- the per-frame work -----------------------------------------------

    def feed(self, data):
        """Compare one frame against the last and record what changed."""
        self.frames += 1
        now = time.time()

        # A frozen node hides everything behind it, so find the run that
        # reaches the end of the chain and treat it as one fault.
        tail = self.n
        while tail > 0 and data[tail - 1] == 0xFF:
            tail -= 1
        frozen_from = tail if tail < self.n else None
        if frozen_from != self.frozen_from:
            self.frozen_from = frozen_from
            if frozen_from is not None:
                self._once(frozen_from, "frozen",
                           "the chain froze from here: %s (0xFF) — no CLK, "
                           "the %d nodes behind it are not visible"
                           % (self.square(frozen_from), self.n - frozen_from))
            else:
                self._write("the chain reads through again")

        for i in range(self.n if frozen_from is None else frozen_from):
            new = classify(data[i])
            if untidy(data[i]):
                self._once(i, "floating",
                           "%s: floating pin, byte 0x%02X (%s) — the square works "
                           "but it is worth soldering"
                           % (self.square(i), data[i],
                              ", ".join(stuck_pins(data[i]))),
                           fault=False)
            if new != self.pending[i]:
                self.pending[i] = new
                self.pending_for[i] = 1
                continue
            self.pending_for[i] += 1
            old = self.state[i]
            if new == old or self.pending_for[i] < DEBOUNCE_FRAMES:
                continue
            self.state[i] = new

            if new in ("dead", "frozen"):
                self._once(i, new, "%s: %s"
                           % (self.square(i), explain_idle(data[i])))
            if {old, new} == {"idle", "piece"}:
                self._write("%s: %s" % (self.square(i),
                                        "piece placed" if new == "piece"
                                        else "piece removed"))
                q = self.flips[i]
                q.append(now)
                while q and now - q[0] > CHATTER_WINDOW_S:
                    q.popleft()
                # A piece is put down once; a joint that is making and
                # breaking contact announces itself by doing it over and
                # over, which is the only way to tell the two apart.
                if len(q) >= CHATTER_HITS and i not in self.chattering:
                    self.chattering.add(i)
                    self._once(i, "chatter","%s: switched %dx within %.0f seconds — "
                               "unreliable signal: either the magnet sits at the "
                               "switching threshold, or the contact is intermittent"
                               % (self.square(i), len(q), CHATTER_WINDOW_S))
                elif len(q) < CHATTER_HITS:
                    self.chattering.discard(i)

    # -- what the user sees ------------------------------------------------

    FAULT_LABEL = {"dead": "dead (D0 marker bit missing)",
                   "frozen": "frozen (no CLK)",
                   "floating": "floating pin (cosmetic)",
                   "chatter": "unreliable signal (threshold or contact)"}

    def status(self, expanded):
        """One line: enough to notice a fault, never enough to hide the board."""
        tail = "%s · log: %s%s" % (DIM, self.rel_path(), OFF)
        if not self.counts:
            return "%s✓ no faults%s" % (GREEN, tail)
        bits = []
        if self.events:
            bits.append("%s⚠ %d faults%s" % (RED, len(self.events), OFF))
        if self.warnings:
            bits.append("%s%d warnings%s"
                        % (YELLOW, len(self.warnings), OFF))
        return ("%s · %sd = %s%s"
                % (" · ".join(bits), DIM,
                   "collapse" if expanded else "details", tail))

    def detail(self):
        """The fault list, shown only when asked for -- it costs rows."""
        if not self.counts:
            return []
        out = ["  %sAffected nodes%s  %s(fix the lowest-numbered one "
               "first — it masks the ones behind it)%s" % (BOLD, OFF, DIM, OFF)]
        for (node, kind), times in sorted(self.counts.items()):
            colour = YELLOW if kind == "floating" else RED
            out.append("    %s%-20s%s %-34s %s%dx%s"
                       % (colour, self.square(node), OFF,
                          self.FAULT_LABEL[kind], DIM, times, OFF))
        last = (self.events or self.warnings)[-1][1]
        out.append("    %slast: %s%s" % (DIM, last, OFF))
        return out

    def rel_path(self):
        try:
            return os.path.relpath(self.path, REPO)
        except ValueError:                     # noqa: PERF203 - different drive
            return self.path

    def close(self):
        secs = time.time() - self.started
        self._write("end: %d frames, %.0f s, %d faults, %d warnings"
                    % (self.frames, secs, len(self.events),
                       len(self.warnings)))
        self.fh.close()

        print("\n  %s%d frames in %.0f seconds%s"
              % (DIM, self.frames, secs, OFF))
        if not self.counts:
            print("  %s%sNot a single fault.%s" % (BOLD, GREEN, OFF))
        else:
            print("  %sAffected nodes:%s" % (BOLD, OFF))
            for (node, kind), times in sorted(self.counts.items()):
                print("    %s%-22s%s %-34s %dx"
                      % (YELLOW if kind == "floating" else RED,
                         self.square(node), OFF,
                         self.FAULT_LABEL[kind], times))
            print("  %sFix the lowest-numbered one first.%s" % (DIM, OFF))
        print("  %slog: %s%s" % (DIM, self.rel_path(), OFF))


def square_name(index):
    """Square index (a1 == 0) as a human writes it."""
    return "%s%d" % ("abcdefgh"[index % 8], index // 8 + 1)


def reached(data, n, reach=0):
    """How far down the chain data has been proven to travel, ever.

    V1 needs a sensor-high reading to distinguish a reply from tail zeros.
    V2 can also prove reach when the furthest node is under a magnet.
    """
    for i in range(min(n, len(data)) - 1, reach - 1, -1):
        if classify(data[i]) == "idle" or (HW_REV == 2 and is_reply(data[i])):
            return i + 1
    return reach


def draw_board(data, n, sq2node, reach=None, target=None):
    """Rank 8 at the top, files a-h left to right.

    `reach` is how far data has been proven to travel (see reached); nodes
    past it are drawn as a red cross, because the honest statement is "this
    square has never answered", not "a piece is standing here".  `target`
    is a square index to highlight, so a guided test can point at the
    square to put the piece on.
    """
    lines = ["    %sa  b  c  d  e  f  g  h%s" % (DIM, OFF)]
    found = 0
    missing = []
    for rank in range(7, -1, -1):
        cells = []
        for f in range(8):
            square = rank * 8 + f
            node = sq2node.get(square)
            if node is None or node >= n:
                cells.append("%s-%s" % (DIM, OFF))      # no node wired yet
                continue
            byte = data[node]
            state = classify(byte)
            if state in ("dead", "frozen") or (reach is not None and node >= reach):
                missing.append(square)
                mark = "%s%s✕%s" % (BOLD, RED, OFF)
                cells.append(_aim(mark, square == target))
                continue
            warning = untidy(byte)
            if state == "piece":
                found += 1
                mark = "%s%s●%s" % (BOLD, YELLOW if warning else GREEN, OFF)
            else:
                mark = "%s·%s" % (YELLOW if warning else DIM, OFF)
            cells.append(_aim(mark, square == target))
        lines.append("  %d %s" % (rank + 1, "  ".join(cells)))
    lines.append("")
    replies = chain_len(data) if HW_REV == 2 else n
    lines.append("  %s%d pieces%s · %s%d nodes%s · %syellow = floating pin, the square "
                 "works%s" % (GREEN, found, OFF, BOLD, replies, OFF, DIM, OFF))
    if missing:
        # Naming all of them filled a line and a half once the chain broke
        # early; the chain order is what matters, so lead with the first.
        first = min(missing, key=lambda sq: sq2node[sq])
        lines.append("  %s%s✕ first dropped square: %s — %d squares not responding%s"
                     % (BOLD, RED, square_name(first), len(missing), OFF))
    return lines


def _aim(mark, hit):
    """Put the cross-hairs on a square without changing its width."""
    return "\033[7m%s\033[27m" % mark if hit else mark


def cmd_board(board):
    """Live 8x8 board: which square has a piece."""
    import config

    rows, cols = config.NODE_ROWS, config.NODE_COLS
    n, _, seen = probe_span(board)
    warn_unstable(seen)
    board.close_chain()
    if n == 0:
        print("  %sNo live node found.%s" % (RED, OFF))
        return
    if n < rows * cols:
        print("  %s%d of %d nodes wired — missing ones shown as '-'.%s"
              % (DIM, n, rows * cols, OFF))
    sq2node = square_to_node(rows, cols)
    board.open(n)

    watcher = Watcher(n, sq2node)
    height, expanded, reach = 0, False, 0
    print("  %sd = fault details · any other key = done%s" % (DIM, OFF))
    sys.stdout.write("\033[?25l")           # hide the cursor while redrawing
    try:
        with Cbreak() as k:
            k.drain()
            while True:
                data = board.read_bytes()
                watcher.feed(data)
                reach = reached(data, n, reach)
                lines = draw_board(data, n, sq2node, reach)
                lines.append("  " + watcher.status(expanded))
                if expanded:
                    lines.extend(watcher.detail())
                height = redraw(lines, height)

                key = k.key()
                if key is not None:
                    if key.lower() == "d":
                        expanded = not expanded
                    else:
                        break
                time.sleep(POLL_S)
    finally:
        sys.stdout.write("\033[?25h")
        sys.stdout.flush()
        board.close_chain()
        watcher.close()


# --------------------------------------------------------------------------
# 6 -- is it the wiring, or the clock?
# --------------------------------------------------------------------------

SPEEDS = (2_000_000, 1_000_000, 500_000, 200_000, 100_000, 50_000)


def cmd_speed(board):
    """Clock sweep: is the fault in the wiring or in signal integrity?"""
    input("Move the magnets away from the chain, then press Enter> ")
    print("\n  The same chain at decreasing SPI clock rates. If it is longer when slower,")
    print("  the problem is the signal shape, not the wiring.\n")

    rows = []
    for baud in SPEEDS:
        board.close_chain()
        board.open(PROBE_LEN, baud)
        lens, sample = [], None
        for _ in range(8):
            data = board.read_bytes()
            lens.append(chain_len(data))
            if sample is None:
                sample = data
        lo, hi = min(lens), max(lens)
        span = "%d" % lo if lo == hi else "%d..%d" % (lo, hi)
        if HW_REV == 2:
            first_bad = next((byte for byte in sample if not is_reply(byte)), 0)
        else:
            first_bad = sample[hi] if hi < len(sample) else 0
        rows.append((baud, lo, hi))
        colour = GREEN if lo == hi else YELLOW
        print("  %7d Hz   %slength %-7s%s  first bad byte 0x%02X"
              % (baud, colour, span, OFF, first_bad))
    board.close_chain()

    # The chain is specified for config.SPI_BAUD; anything faster failing is
    # expected and proves nothing, so judge against the configured rate.
    import config
    base_rows = [r for r in rows if r[0] == config.SPI_BAUD] or rows[-1:]
    baseline = base_rows[0][1]
    slower = [r for r in rows if r[0] <= config.SPI_BAUD]
    unstable_fast = [r for r in rows if r[0] > config.SPI_BAUD and r[1] != r[2]]

    # Longest chain wins; among equals, the FASTEST clock that achieves it.
    best = max(slower, key=lambda r: (r[1], r[0]))
    print("\n=== summary ===")
    if unstable_fast:
        print("%sUnstable above %d Hz — this is expected, the chain is designed for "
              "%d Hz and it is not a fault.%s"
              % (DIM, config.SPI_BAUD, config.SPI_BAUD, OFF))
    if best[1] > baseline:
        print("%sThe chain is longer at a slower clock (%d -> %d nodes).%s"
              % (YELLOW, baseline, best[1], OFF))
        print("  This is %ssignal integrity%s, not an open circuit — that is why the "
              "multimeter measurements look good." % (BOLD, OFF))
        print("  In order: 1) 100 Ohm series resistor in the CLK and LOAD "
              "lines, at the ESP32 pin;")
        print("              2) if that is not enough, SPI_BAUD = %d in config.py."
              % best[0])
    elif all(r[1] == r[2] == baseline for r in slower):
        print("The length is %d from %d Hz downward everywhere, and stable."
              % (config.SPI_BAUD, baseline))
        print("  This is %snot a clock problem.%s" % (BOLD, OFF))
        extent = chain_extent(sample) if HW_REV == 2 else baseline
        if not report_pin_faults(sample, extent):
            print("  %sIf you have more nodes than this, check the wiring of node %d "
                  "(3V3, GND, DATA).%s" % (DIM, extent + 1, OFF))
    else:
        print("The length fluctuates but does not improve when slowed — a contact fault is "
              "the likely cause. Run the %swiggle%s command." % (BOLD, OFF))


# --------------------------------------------------------------------------
# 6 -- raw bytes, for when something is just weird
# --------------------------------------------------------------------------

def cmd_raw(board):
    """Raw byte stream live — for debugging."""
    raw = input("How many bytes to read? Enter = %d> " % PROBE_LEN).strip()
    n = int(raw) if raw.isdigit() else PROBE_LEN
    board.open(n)
    print("  %sAny key = done.%s\n" % (DIM, OFF))
    try:
        with Cbreak() as k:
            k.drain()
            while True:
                data = board.read_bytes()
                print("\r  " + " ".join("%02X" % b for b in data), end="")
                sys.stdout.flush()
                if k.pressed():
                    break
                time.sleep(0.1)
    finally:
        print("")
        board.close_chain()


# --------------------------------------------------------------------------
# 8 -- per-node verdict over many frames
# --------------------------------------------------------------------------

SCAN_FRAMES = 40


def sample_hist(board, frames=SCAN_FRAMES):
    """Every byte position's value histogram over `frames` reads.

    Returns (hist, lengths).  Keeping the whole histogram per position is
    what lets a caller tell an intermittent joint (several values) from a
    hard fault (one wrong value every time); a mean or a single sample
    throws exactly that away.
    """
    hist = [{} for _ in range(PROBE_LEN)]
    lengths = {}
    for _ in range(max(1, frames)):
        data = board.read_bytes()
        n = chain_len(data)
        lengths[n] = lengths.get(n, 0) + 1
        for i, byte in enumerate(data):
            hist[i][byte] = hist[i].get(byte, 0) + 1
    return hist, lengths


def is_end_marker(counter):
    """True if this position is just the chain ending, not a node.

    R1 makes every position past the last node read 0x00. Call this only
    after the last known reply, where zeros can also mean a dead node.
    """
    return set(counter) == {0x00}


def scan_extent(hist, lengths):
    """Keep byte indices even when reply counts drop because of holes."""
    if HW_REV == 1:
        return max(lengths)
    return max((i + 1 for i, counter in enumerate(hist) if any(map(is_reply, counter))),
               default=0)


def first_fault(hist, extent):
    """The lowest-numbered bad position, which is the only one worth fixing.

    A node that does not pass data on hides every node behind it, so the
    ones further down the chain carry no information until it is repaired.
    Returns (index, state, why) or (None, None, None).
    """
    for i in range(min(extent + 1, PROBE_LEN)):
        if i >= extent and is_end_marker(hist[i]):
            break
        state, why = _verdict(hist[i])
        if state != "PASS":
            return i, state, why
    return None, None, None


def where(node):
    """Human bearings for a node number: its row, and the square above it."""
    row, col = divmod(node - 1, 8)
    place = "row %d, node %d" % (row + 1, col + 1)
    try:
        sq2node = square_to_node(8, 8)
        for square, n in sq2node.items():
            if n == node - 1:
                place += ", under square %s" % (
                    "abcdefgh"[square % 8] + str(square // 8 + 1))
                break
    except Exception:                  # noqa: BLE001 - bearings are a bonus
        pass
    return place


def _verdict(counter):
    """What this node's byte histogram says about it.

    Keeping every value a node produced, rather than one sample of it, is
    what separates the two failures that look alike on a single read: a
    node that flips between good and bad bytes has a joint that is making
    intermittent contact, while one that is wrong on every single frame is
    simply not connected.  The first needs reflowing, the second needs
    finding -- so the tool must not collapse them into "bad".
    """
    if set(counter) == {NO_MAGNET}:
        return "PASS", ""
    if HW_REV == 2 and all(classify(byte) in ("idle", "piece") for byte in counter):
        stray = next((byte for byte in counter if untidy(byte)), None)
        if stray is not None:
            return "PASS", "floating unused pin (0x%02X) — the square works" % stray
        return "PASS", ""
    if len(counter) > 1:
        return "FLAKY", "intermittent solder joint — reflow this one"
    byte, = counter
    state = classify(byte)
    if state == "frozen":
        return "FROZEN", "not shifting: no CLK on this node"
    if state == "dead":
        return "DEAD", explain_idle(byte)
    if byte == MAGNET:
        return "DEAD", "no power/DATA, or a magnet is on it"
    if state == "idle":
        return "PASS", "floating unused pin (0x%02X) — the square works" % byte
    return "FAIL", "unexpected byte"


def cmd_scan(board):
    """Which node is faulty — byte distribution over several dozen reads."""
    input("Move the magnets away from the chain, then press Enter> ")
    board.open(PROBE_LEN)
    print("  %d reads..." % SCAN_FRAMES)
    hist, lengths = sample_hist(board)
    longest = max(lengths)
    extent = scan_extent(hist, lengths)
    print("\n  length: %s" % ", ".join(
        "%d nodes (%dx)" % (n, c) for n, c in sorted(lengths.items())))
    warn_unstable(set(lengths))

    # One node past the end too: a frozen node is invisible in the length,
    # because it is the very thing that hides everything behind it.
    bad = []
    print("\n  %-5s %-24s %s" % ("node", "bytes", "state"))
    for i in range(min(extent + 1, PROBE_LEN)):
        counter = hist[i]
        if i >= extent and is_end_marker(counter):
            break
        state, why = _verdict(counter)
        bytes_seen = " ".join("%02X×%d" % kv for kv in
                              sorted(counter.items(), key=lambda kv: -kv[1]))
        colour = GREEN if state == "PASS" else (
            YELLOW if state == "FLAKY" else RED)
        print("  %-5d %-24s %s%s%s %s%s%s"
              % (i + 1, bytes_seen, colour, state, OFF, DIM, why, OFF))
        if state != "PASS":
            bad.append(i + 1)

    print("")
    if not bad and longest == 0:
        print("  %sNo live node found; the chain starts with 0x00.%s" % (RED, OFF))
    elif not bad:
        print("  %s%sAll %d nodes are fine.%s" % (BOLD, GREEN, longest, OFF))
    else:
        print("  %sNodes to fix: %s%s"
              % (BOLD, ", ".join(str(x) for x in bad), OFF))
        print("  %sFix the lowest-numbered one first — it masks the "
              "ones behind it.%s" % (DIM, OFF))
    board.close_chain()


# --------------------------------------------------------------------------
# 9 -- locate the fault: which junction, which wire
# --------------------------------------------------------------------------

def _probe(a, b, what):
    print("     continuity: %s%s%s  <->  %s%s%s   (%s)"
          % (BOLD, a, OFF, BOLD, b, OFF, what))


def _diag_frozen(board, k):
    """A node whose Q7 never moves: 0xFF on every frame.

    Only three things reach a node besides data: 3V3, CLK and LOAD.  If the
    register is never clocked it keeps presenting whatever LOAD last latched
    into it, which is its own sensor bit -- so a magnet on *that* node still
    changes the byte.  That single observation separates a missing clock
    from a missing supply or load pulse, with no meter at all.
    """
    print("  The byte of node %d is frozen (0xFF): the shift register is not shifting." % k)
    print("  %sPut the magnet on this one node%s (%s), then press Enter> "
          % (BOLD, OFF, where(k)), end="")
    input()
    hist, _ = sample_hist(board, 12)
    seen = set(hist[k - 1])
    print("     read: %s" % " ".join("%02X" % x for x in sorted(seen)))

    if seen and max(seen) < 0x80:
        print("\n  %sThe byte reacted to the magnet.%s" % (GREEN, OFF))
        print("  So the node %sgets 3V3 and LOAD%s, and its DATA "
              "makes it back down the chain." % (BOLD, OFF))
        print("  %sOnly one faulty line remains: CLK.%s" % (BOLD + RED, OFF))
        print("  To fix: the segment between node %d and node %d (%sCLK%s), "
              "starting with the pad of node %d (the more recent solder joint)."
              % (k - 1, k, BOLD, OFF, k))
        _probe("node %d CLK pad" % (k - 1), "node %d CLK pad" % k,
               "if it does not beep, found it")
        _probe("ESP32 GPIO22", "node %d CLK pad" % k,
               "if this does not beep either, the open is further up")
        return

    print("\n  %sThe byte did not react to the magnet.%s" % (YELLOW, OFF))
    print("  Then CLK is not the only thing missing: LOAD or power does not arrive either.")
    print("  Measure in this order:")
    _probe("node %d 3V3 pad" % k, "GND", "~3 V expected; 0 V = open supply")
    _probe("ESP32 GPIO21", "node %d LOAD pad" % k, "LOAD line")
    _probe("ESP32 GPIO22", "node %d CLK pad" % k, "CLK line")


def _diag_dead(k, byte):
    """Follow up on a steady invalid byte."""
    print("  The byte of node %d is always 0x%02X." % (k, byte))
    if HW_REV == 2:
        print("  %s" % explain_idle(byte))
    print("  DS has a 100k pull-down, so an %sopen DATA also reads 0x00%s, "
          "not 0xFF." % (BOLD, OFF))
    print("  Two possibilities, in this order:")
    _probe("node %d 3V3 pad" % k, "GND", "~3 V expected; 0 V = no power")
    _probe("node %d DATA out (Q7)" % k, "node %d DATA in (DS)" % (k - 1),
           "the DATA segment running back down the chain")
    if HW_REV == 2:
        print("  %sIf power and DATA are good, measure the CLK/LOAD signal and the 3V3 "
              "on pin 11 of U2.%s" % (DIM, OFF))
    else:
        print("  %sIf power and DATA are also good, then the U2 (74HC165) of the node is dead, "
              "or a magnet is on it.%s" % (DIM, OFF))


def _diag_flaky(k, counter):
    """Several different values from one position: contact, not wiring."""
    print("  The byte of node %d is %sflaky%s: %s"
          % (k, YELLOW, OFF,
             " ".join("%02X×%d" % kv for kv in sorted(counter.items(),
                                                      key=lambda kv: -kv[1]))))
    print("  Flaky = %sintermittent contact%s, not an open circuit. It will look "
          "good with a multimeter, because it happens to make contact during the measurement."
          % (BOLD, OFF))
    print("  To fix: between node %d and node %d, %sall five%s solder joints, "
          "at both ends." % (k - 1, k, BOLD, OFF))
    print("  %sThen secure the node mechanically, otherwise it will come back.%s"
          % (DIM, OFF))


def cmd_diag(board):
    """Where is the fault — from the faulty node down to the specific line."""
    input("Move the magnets away from the chain, then press Enter> ")
    board.open(PROBE_LEN)
    print("  %d reads..." % SCAN_FRAMES)
    hist, lengths = sample_hist(board)
    longest = max(lengths)
    warn_unstable(set(lengths))

    i, state, _why = first_fault(hist, scan_extent(hist, lengths))
    if i is None:
        if longest == 0:
            print("  %sNo live node found; the chain starts with 0x00.%s" % (RED, OFF))
            board.close_chain()
            return
        print("\n  %s%sAll %d nodes are fine — nothing to look for.%s"
              % (BOLD, GREEN, longest, OFF))
        # A soft reset restarts the ESP32 but never the nodes: they stay on
        # 3V3 across it.  A node that came up on a marginal supply (parasitic
        # power through the CLK/LOAD protection diodes, say) still clocks out
        # the expected idle byte, because the 74HC165 works before the sensor
        # does -- so the chain looks perfect and no square ever triggers.
        print("  %sIf the chain is fine but no square detects a magnet: "
              "unplug and replug the USB.%s" % (DIM, OFF))
        print("  %sA soft reset restarts only the ESP32, not the nodes — "
              "they need a real power cycle.%s" % (DIM, OFF))
        board.close_chain()
        return

    k = i + 1
    print("\n  %sFirst faulty position: node %d%s — %s"
          % (BOLD, k, OFF, where(k)))
    if k > 1:
        print("  %sThe %d nodes before it are fine, so the fault is in the "
              "%d->%d transition.%s" % (DIM, k - 1, k - 1, k, OFF))
    print("")

    if state == "FLAKY":
        _diag_flaky(k, hist[i])
    elif state == "FROZEN":
        _diag_frozen(board, k)
    else:
        _diag_dead(k, next(iter(hist[i])))

    print("\n  %sAfter fixing: run make diag again. We know nothing about the nodes "
          "behind it until then.%s" % (DIM, OFF))
    board.close_chain()


# --------------------------------------------------------------------------

# --------------------------------------------------------------------------
# 10 -- a guided walk: the tool says where to put the piece
# --------------------------------------------------------------------------

SWEEP_HOLD_FRAMES = 3   # frames a reading must hold before it counts


def cmd_sweep(board):
    """Guided test: the board tells you where to put the piece."""
    import config

    rows, cols = config.NODE_ROWS, config.NODE_COLS
    n, _, _ = probe_span(board)
    board.close_chain()
    if n == 0:
        print("  %sNo live node found.%s" % (RED, OFF))
        return
    sq2node = square_to_node(rows, cols)
    node2sq = {node: sq for sq, node in sq2node.items()}
    board.open(n)

    # The operator works the board with both hands and cannot narrate, so
    # every verdict also goes to a file that can be read from elsewhere
    # while the sweep is still running.
    os.makedirs(LOG_DIR, exist_ok=True)
    path = os.path.join(LOG_DIR, time.strftime("sweep-%Y%m%d-%H%M%S.log"))
    log = open(path, "w", buffering=1)
    log.write("# chessbit sweep, %d node\n" % n)

    print("  You slide one piece along the chain. Put it on the highlighted square.")
    print("  %sEnter/s = skip · q = done%s" % (DIM, OFF))
    print("  log: %s" % os.path.relpath(path, REPO))

    results = {}
    reach, height = 0, 0
    sys.stdout.write("\033[?25l")
    try:
        with Cbreak() as k:
            k.drain()
            for node in range(n):
                square = node2sq.get(node)
                name = square_name(square) if square is not None else "?"
                hold, state, started = 0, None, time.time()
                while True:
                    data = board.read_bytes()
                    reach = reached(data, n, reach)
                    byte = data[node]
                    status = classify(byte)
                    live = node < reach and status in ("idle", "piece")
                    want = live and status == "piece"
                    hold = hold + 1 if state == want else 1
                    state = want
                    lines = draw_board(data, n, sq2node, reach, square)
                    if live:
                        lines.append("  %s%s%s — put the piece on it   %s(%d/%d done)%s"
                                     % (BOLD, name, OFF, DIM, node, n, OFF))
                    else:
                        lines.append("  %s%s%s — %sthis node does not respond, "
                                     "cannot be tested%s   %s(s = next)%s"
                                     % (BOLD, name, OFF, RED, OFF, DIM, OFF))
                    lines.append("  %snode %d · byte 0x%02X%s"
                                 % (DIM, node + 1, byte, OFF))
                    height = redraw(lines, height)

                    if want and hold >= SWEEP_HOLD_FRAMES:
                        results[name] = "ok"
                        log.write("%-3s node %2d  OK    0x%02X\n"
                                  % (name, node + 1, byte))
                        break
                    key = k.key()
                    if key is not None:
                        if key.lower() == "q":
                            raise KeyboardInterrupt
                        results[name] = "silent" if not live else "skipped"
                        log.write("%-3s node %2d  %s  0x%02X  %.0fs\n"
                                  % (name, node + 1,
                                     "SILENT" if not live else "SKIP", byte,
                                     time.time() - started))
                        break
                    time.sleep(POLL_S)
                # Wait for the piece to leave before pointing at the next
                # square, otherwise its magnet can trip the neighbour.
                while results[name] == "ok" and classify(data[node]) == "piece":
                    data = board.read_bytes()
                    lines = draw_board(data, n, sq2node, reach, square)
                    lines.append("  %s%s OK%s — remove the piece"
                                 % (GREEN, name, OFF))
                    lines.append("")
                    height = redraw(lines, height)
                    if k.key() is not None:
                        break
                    time.sleep(POLL_S)
    except KeyboardInterrupt:
        pass
    finally:
        sys.stdout.write("\033[?25h")
        sys.stdout.flush()
        board.close_chain()
        log.close()

    bad = [sq for sq, verdict in results.items() if verdict != "ok"]
    print("\n  %s%d squares OK%s out of %d."
          % (GREEN, len(results) - len(bad), OFF, n))
    if bad:
        print("  %sdid not respond: %s%s" % (RED, " ".join(bad), OFF))
    print("  log: %s" % os.path.relpath(path, REPO))


COMMANDS = [
    ("1", "node", "Node test", "finished boards one at a time on the jig", cmd_node),
    ("2", "chain", "Chain test", "measure nodes wired together end to end", cmd_chain),
    ("3", "mapping", "Square mapping", "which node is under which square", cmd_mapping),
    ("4", "wiggle", "Contact hunt", "intermittent joint from the chain length", cmd_wiggle),
    ("5", "board", "Live board", "8x8 view, which square has a piece", cmd_board),
    ("6", "speed", "Clock sweep", "signal integrity or wiring?", cmd_speed),
    ("7", "raw", "Raw read", "live byte stream, for debugging", cmd_raw),
    ("8", "scan", "Node list", "which node is faulty and why", cmd_scan),
    ("9", "diag", "Fault finding", "which transition, which line", cmd_diag),
    ("10", "sweep", "Guided test", "the board says where to put the piece", cmd_sweep),
]
BY_NAME = {c[1]: c for c in COMMANDS}
BY_KEY = {c[0]: c for c in COMMANDS}


def menu(board):
    while True:
        print("\n%schessbit bench%s  %s%s%s" % (BOLD, OFF, DIM, board.port, OFF))
        for key, _name, title, blurb, _fn in COMMANDS:
            print("  %s%s%s  %-16s %s%s%s" % (BOLD, key, OFF, title, DIM, blurb, OFF))
        print("  %sq%s  Quit" % (BOLD, OFF))
        choice = input("\n> ").strip().lower()
        if choice in ("q", "quit", "exit"):
            return
        cmd = BY_KEY.get(choice) or BY_NAME.get(choice)
        if cmd is None:
            print("  unknown: %r" % choice)
            continue
        print("\n%s%s%s — %s" % (BOLD, cmd[2], OFF, cmd[3]))
        try:
            cmd[4](board)
        except KeyboardInterrupt:
            print("\n  interrupted")
        finally:
            board.close_chain()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", nargs="?", choices=sorted(BY_NAME),
                    help="command name; opens the menu if omitted")
    ap.add_argument("--port", help="serial port (auto-detected by default)")
    args = ap.parse_args()

    board = Board(find_port(args.port))
    try:
        if args.command:
            BY_NAME[args.command][4](board)
        else:
            menu(board)
    except (KeyboardInterrupt, EOFError):
        print("")
    finally:
        board.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
