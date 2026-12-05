#!/usr/bin/env python3
"""chessbit bench -- menüs teszt-CLI az összeszerelt hardverhez.

    python3 tools/chessbit.py            # menü
    python3 tools/chessbit.py node       # egyből egy parancs

Az ESP32-vel egyszer épül fel a kapcsolat, és a menü végig tartja, így a
parancsok között nincs újracsatlakozás.

Új parancs hozzáadása: írj egy fv(board) függvényt, és vedd fel a
COMMANDS listába -- a menü, a súgó és a parancssori indítás magától követi.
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
    print("  mágnes nélkül: 0x%02X rendben — jöhet a mágnes" % NO_MAGNET)

    keys.drain()
    deadline = time.monotonic() + MAGNET_TIMEOUT_S
    while True:
        raw = board.call("_watch(%d)" % MAGNET)
        if raw == MAGNET:
            print("  mágnes:        0x%02X ÉRZÉKELVE" % MAGNET)
            return True, "ok"
        if HW_REV == 2 and raw != UNSTABLE and classify(raw) in ("dead", "frozen"):
            return False, explain_idle(raw)
        if keys.pressed():
            return False, ("a szenzor nem reagált a mágnesre -- U1 fordítva, "
                           "rossz alkatrész, vagy túl messze a mágnes")
        if time.monotonic() > deadline:
            return False, "időtúllépés a mágnesre várva"
        time.sleep(POLL_S)


def cmd_node(board):
    """Kész node-ok egyesével, futószalagon."""
    passed, failed, n = 0, [], 0
    print("Enter = mérés, q = vissza a menübe\n")
    while True:
        cmd = input("[%s%d jó%s / %s%d rossz%s] node a jigre, Enter> "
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
            print("  %s#%d: JÓ%s\n" % (GREEN, n, OFF))
        else:
            failed.append(n)
            print("  %s#%d: ROSSZ — %s%s\n" % (RED, n, why, OFF))
        sys.stdout.write("\a" if ok else "\a\a")
        sys.stdout.flush()

    print("=== %d mérés: %s%d jó%s, %s%d rossz%s ==="
          % (n, GREEN, passed, OFF, RED, len(failed), OFF))
    if failed:
        print("rossz darabok: %s" % ", ".join(str(i) for i in failed))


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
        print("  %sa lánc %d node-ot válaszol, a config %d-et mond -- "
              "vagy bábu áll a lánc végén, vagy hiányzik egy forrasztás%s"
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
        print("  %sINGADOZÓ hossz: %s -- szakadós forrasztás a láncban%s"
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
            print("  %sHIBÁS  node #%d%s: %s" % (RED, i + 1, OFF, explain_idle(byte)))
            continue
        print("  %sHIBÁS  node #%d: 0x%02X%s — a szenzorbit mágnes nélkül is "
              "alacsony, ez a mező sosem fog jelezni." % (RED, i + 1, byte, OFF))
        print("         A 74HC165 6-os lába (D7) vagy az U1 szenzor a gyanús: "
              "U1 fordítva ült be, az OUT lába a GND-re zár, vagy halott.")
    for i, byte in untidy:
        print("  %sjó     node #%d: 0x%02X%s — %s lebeg, de ez %shasználaton "
              "kívüli láb%s: a mező működik."
              % (YELLOW, i + 1, byte, OFF,
                 ", ".join("pin " + p for p in stuck_pins(byte)),
                 BOLD, OFF))
    if untidy:
        print("  %sA lebegő lábak földforrasztását ellenőrizd, amíg kéznél van a lap.%s"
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
    return "  %s%s   %s(még %d érintetlen)%s" % (
        " ".join(cells), tail, DIM, left, OFF)


def cmd_chain(board):
    """Egymásba fűzött node-ok: hossz, sorrend, hiányzó láncszem."""
    input("Vedd el a mágneseket a lánc közeléből, aztán Enter> ")

    n, data, seen = probe_span(board)
    warn_unstable(seen)
    if n == 0:
        board.close_chain()
        print("  %sNem látok élő node-ot.%s Első bájt: 0x%02X — nézd meg az "
              "ESP32↔node #1 bekötést (3V3, GND, CLK, LOAD, DATA)."
              % (RED, OFF, data[0] if data else 0))
        return

    if HW_REV == 2:
        print("  %s%d válaszoló node%s, az utolsó a(z) %d. helyen."
              % (BOLD, chain_len(data), OFF, n))
    else:
        print("  %s%d node%s a láncban." % (BOLD, n, OFF))
    report_pin_faults(data, n)
    junk = [i for i in range(n, len(data)) if data[i] != 0x00]
    if junk:
        print("  %sA lánc vége után szemét van (0x%02X a(z) %d. bájton) — "
              "vagy több node van, mint amennyi válaszol.%s"
              % (YELLOW, data[junk[0]], junk[0] + 1, OFF))

    answer = input("  Ennyi? Enter = igen, vagy írd be a helyes számot> ").strip()
    if answer:
        try:
            n = int(answer)
        except ValueError:
            print("  nem szám, marad %d" % n)
    board.close_chain()
    board.open(n)

    # With all magnets removed, check that each sensor can read high.
    base = board.read_bytes()
    live = [classify(base[i]) == "idle" for i in range(n)]
    dead = [i + 1 for i in range(n) if not live[i]]
    if dead:
        print("  %sMágnes nélkül is sötét: %s%s — ezek nem élő node-ok."
              % (RED, ", ".join(map(str, dead)), OFF))
        print("  %sVagy a lánc rövidebb, mint hitted, vagy ezek a lapok nem "
              "kapnak tápot / adatot.%s" % (DIM, OFF))

    print("\n  Húzd végig a mágnest a láncon, egyik node-ról a másikra.")
    print("  %sBármely billentyű = vége.%s\n" % (DIM, OFF))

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
    print("\n=== %d bájt, %d élő, %s%d válaszolt a mágnesre%s ==="
          % (n, len(tested), GREEN, len(tested) - len(missing), OFF))
    if dead:
        print("%snem élő: %s%s — először ezek tápját (J1 3V3/GND) és a "
              "DATA láncszemet ellenőrizd az előttük lévő node felől."
              % (RED, ", ".join(map(str, dead)), OFF))
    if missing:
        print("%snem reagált: %s%s" % (RED, ", ".join(map(str, missing)), OFF))
        print("  Ha összefüggő farok hiányzik, a lista első eleme előtti "
              "DATA drót szakadt; ha egyetlen szám, az a node rossz.")
    if smear:
        print("%sEgy mágnesre 3+ node jelzett, %d alkalommal.%s" 
              % (YELLOW, smear, OFF))
        print("  Ez jellemzően a %sLOAD (/PL) vagy a CLK busz szakadása%s: "
              "latch nélkül a 74HC165 nem a saját szenzorát adja ki, hanem "
              "a szomszédjától előző körben beléptetett bájtot, így egy "
              "mágnes több indexen jelenik meg." % (BOLD, OFF))
        print("  Mérd a J1 LOAD és CLK padját a node #1-éhez "
              "képest a smear első indexétől kezdve.")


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
    """Melyik node melyik mező alatt van — a config flagek kiszámolása."""
    n, _, seen = probe_span(board)
    warn_unstable(seen)
    board.close_chain()
    if n == 0:
        print("  %sNem látok élő node-ot.%s" % (RED, OFF))
        return
    rows = cols = 8
    if n != rows * cols:
        print("  %sA lánc %d node hosszú, nem 64.%s A mapping 8x8-at feltételez, "
              "úgyhogy ez most csak tájékoztató." % (YELLOW, n, OFF))
    print("  %d node. Tegyél egy bábut (mágnest) a kért mezőre, aztán Enter.\n" % n)

    board.open(n)
    left = candidates(rows, cols)
    asked = []
    for want in ("a1", "h1", "a8", "h8"):
        if len(left) <= 1:
            break
        raw = input("  Mágnes a %s%s%s mezőre, Enter (s = kihagy)> "
                    % (BOLD, want, OFF)).strip().lower()
        if raw == "s":
            continue
        node = lit_node(board, n)
        if node is None:
            print("    %snem érzékelek mágnest%s — közelebb, és újra"
                  % (RED, OFF))
            continue
        if node == -1:
            print("    %stöbb node jelez egyszerre%s — csak egy mágnes legyen"
                  % (RED, OFF))
            continue
        target = sq_index(want)
        print("    node #%d" % (node + 1))
        asked.append((want, node))
        left = [(f, m) for f, m in left if m[node] == target]
        if not left:
            print("    %sEz egyik lehetséges elrendezéssel sem fér össze.%s"
                  % (RED, OFF))
            print("    Vagy a lánc sorrendje más, mint amit a firmware ismer, "
                  "vagy elgépelted a mezőt.")
            return

    if not asked:
        board.close_chain()
        return

    print("\n=== eredmény ===")
    if len(left) > 1:
        print("%s%d elrendezés is illeszkedik%s — mérj még egy sarkot."
              % (YELLOW, len(left), OFF))
    flags, m = left[0]
    for name, value in zip(FLAGS, flags):
        print("%s = %s" % (name, value))
    print("%sNODE_ROWS = %d / NODE_COLS = %d%s" % (DIM, rows, cols, OFF))
    print("\nMásold be a firmware/config.py-ba.")

    # Live check: read the array back through the map that was just derived.
    print("\n  Ellenőrzés: mozgasd a bábut, kiírom a mezőt. "
          "%sBármely billentyű = vége.%s" % (DIM, OFF))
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
    """Szakadó kontaktus keresése: a lánc hossza élőben, piszkálás közben."""
    input("Vedd el a mágneseket a lánc közeléből, aztán Enter> ")
    board.open(PROBE_LEN)
    print("\n  Piszkáld sorban a forrasztásokat és a drótokat. A szám a lánc")
    print("  hossza — ahol megugrik, ott van a hiba.")
    print("  %sBármely billentyű = vége.%s\n" % (DIM, OFF))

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
    print("\n=== %d mérés ===" % total)
    for n in sorted(tally):
        share = 100.0 * tally[n] / total
        mark = "  %s<-- leggyakoribb%s" % (DIM, OFF) if n == best else ""
        print("  %2d node: %5.1f%%%s" % (n, share, mark))

    if len(tally) == 1:
        print("\n%sA hossz végig %d volt — ez nem kontakthiba, hanem tartós "
              "szakadás.%s" % (YELLOW, best, OFF))
    else:
        low = min(tally)
        print("\n%sA hossz ingadozik (%d..%d) — kontakthiba.%s"
              % (YELLOW, low, max(tally), OFF))
        if HW_REV == 2:
            print("  A kieső node pozícióját a scan paranccsal keresd meg.")
        else:
            print("  A gyanús kötés a %s%d. node J2%s és a %s%d. node J1%s között "
                  "van (a lánc ott áll meg a legrosszabb esetben)."
                  % (BOLD, low, OFF, BOLD, low + 1, OFF))
            print("  Nézd meg mind az 5 padot mindkét oldalon: a hossz csak a "
                  "DATA-tól függ, de a 3V3/GND kontakthiba ugyanígy néz ki.")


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
        self._write("start: %d node a láncban" % n)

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
        self._write(("HIBA  " if fault else "FIGY  ") + text)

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
                           "a lánc innentől befagyott: %s (0xFF) — nincs CLK, "
                           "a mögötte lévő %d node nem látszik"
                           % (self.square(frozen_from), self.n - frozen_from))
            else:
                self._write("a lánc újra végig olvas")

        for i in range(self.n if frozen_from is None else frozen_from):
            new = classify(data[i])
            if untidy(data[i]):
                self._once(i, "floating",
                           "%s: lebegő láb, bájt 0x%02X (%s) — a mező működik "
                           "de érdemes megforrasztani"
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
                                        "bábu rajta" if new == "piece"
                                        else "bábu levéve"))
                q = self.flips[i]
                q.append(now)
                while q and now - q[0] > CHATTER_WINDOW_S:
                    q.popleft()
                # A piece is put down once; a joint that is making and
                # breaking contact announces itself by doing it over and
                # over, which is the only way to tell the two apart.
                if len(q) >= CHATTER_HITS and i not in self.chattering:
                    self.chattering.add(i)
                    self._once(i, "chatter","%s: %dx váltott %.0f másodpercen belül — "
                               "bizonytalan jel: vagy a mágnes áll a "
                               "kapcsolási küszöbön, vagy szakadós a kontaktus"
                               % (self.square(i), len(q), CHATTER_WINDOW_S))
                elif len(q) < CHATTER_HITS:
                    self.chattering.discard(i)

    # -- what the user sees ------------------------------------------------

    FAULT_LABEL = {"dead": "halott (hiányzik a D0 jelzőbit)",
                   "frozen": "befagyott (nincs CLK)",
                   "floating": "lebegő láb (kozmetikai)",
                   "chatter": "bizonytalan jel (küszöb vagy kontakt)"}

    def status(self, expanded):
        """One line: enough to notice a fault, never enough to hide the board."""
        tail = "%s · napló: %s%s" % (DIM, self.rel_path(), OFF)
        if not self.counts:
            return "%s✓ nincs hiba%s" % (GREEN, tail)
        bits = []
        if self.events:
            bits.append("%s⚠ %d hiba%s" % (RED, len(self.events), OFF))
        if self.warnings:
            bits.append("%s%d figyelmeztetés%s"
                        % (YELLOW, len(self.warnings), OFF))
        return ("%s · %sd = %s%s"
                % (" · ".join(bits), DIM,
                   "becsuk" if expanded else "részletek", tail))

    def detail(self):
        """The fault list, shown only when asked for -- it costs rows."""
        if not self.counts:
            return []
        out = ["  %sÉrintett node-ok%s  %s(a legkisebb sorszámút javítsd "
               "először — az elfedi a mögötte lévőket)%s" % (BOLD, OFF, DIM, OFF)]
        for (node, kind), times in sorted(self.counts.items()):
            colour = YELLOW if kind == "floating" else RED
            out.append("    %s%-20s%s %-34s %s%dx%s"
                       % (colour, self.square(node), OFF,
                          self.FAULT_LABEL[kind], DIM, times, OFF))
        last = (self.events or self.warnings)[-1][1]
        out.append("    %sutolsó: %s%s" % (DIM, last, OFF))
        return out

    def rel_path(self):
        try:
            return os.path.relpath(self.path, REPO)
        except ValueError:                     # noqa: PERF203 - different drive
            return self.path

    def close(self):
        secs = time.time() - self.started
        self._write("vége: %d frame, %.0f s, %d hiba, %d figyelmeztetés"
                    % (self.frames, secs, len(self.events),
                       len(self.warnings)))
        self.fh.close()

        print("\n  %s%d frame %.0f másodperc alatt%s"
              % (DIM, self.frames, secs, OFF))
        if not self.counts:
            print("  %s%sNem volt egyetlen hiba sem.%s" % (BOLD, GREEN, OFF))
        else:
            print("  %sÉrintett node-ok:%s" % (BOLD, OFF))
            for (node, kind), times in sorted(self.counts.items()):
                print("    %s%-22s%s %-34s %dx"
                      % (YELLOW if kind == "floating" else RED,
                         self.square(node), OFF,
                         self.FAULT_LABEL[kind], times))
            print("  %sA legkisebb sorszámút javítsd először.%s" % (DIM, OFF))
        print("  %snapló: %s%s" % (DIM, self.rel_path(), OFF))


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
    lines.append("  %s%d bábu%s · %s%d node%s · %ssárga = lebegő láb, a mező "
                 "működik%s" % (GREEN, found, OFF, BOLD, replies, OFF, DIM, OFF))
    if missing:
        # Naming all of them filled a line and a half once the chain broke
        # early; the chain order is what matters, so lead with the first.
        first = min(missing, key=lambda sq: sq2node[sq])
        lines.append("  %s%s✕ első kieső mező: %s — %d mező nem válaszol%s"
                     % (BOLD, RED, square_name(first), len(missing), OFF))
    return lines


def _aim(mark, hit):
    """Put the cross-hairs on a square without changing its width."""
    return "\033[7m%s\033[27m" % mark if hit else mark


def cmd_board(board):
    """Élő 8x8 tábla: melyik mezőn van bábu."""
    import config

    rows, cols = config.NODE_ROWS, config.NODE_COLS
    n, _, seen = probe_span(board)
    warn_unstable(seen)
    board.close_chain()
    if n == 0:
        print("  %sNem látok élő node-ot.%s" % (RED, OFF))
        return
    if n < rows * cols:
        print("  %s%d node van bekötve a %d-ből — a hiányzók '-' jellel.%s"
              % (DIM, n, rows * cols, OFF))
    sq2node = square_to_node(rows, cols)
    board.open(n)

    watcher = Watcher(n, sq2node)
    height, expanded, reach = 0, False, 0
    print("  %sd = hibák részletei · bármely más billentyű = vége%s" % (DIM, OFF))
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
    """Órajel-sweep: a hiba a bekötésben van, vagy a jelintegritásban?"""
    input("Vedd el a mágneseket a lánc közeléből, aztán Enter> ")
    print("\n  Ugyanaz a lánc, csökkenő SPI-órajelen. Ha lassabban hosszabb,")
    print("  a baj a jelalakkal van, nem a huzalozással.\n")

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
        print("  %7d Hz   %shossz %-7s%s  első rossz bájt 0x%02X"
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
    print("\n=== összegzés ===")
    if unstable_fast:
        print("%s%d Hz fölött instabil — ez várható, a lánc %d Hz-re van "
              "méretezve, nem jelent hibát.%s"
              % (DIM, config.SPI_BAUD, config.SPI_BAUD, OFF))
    if best[1] > baseline:
        print("%sLassabb órajelen hosszabb a lánc (%d -> %d node).%s"
              % (YELLOW, baseline, best[1], OFF))
        print("  Ez %sjelintegritás%s, nem szakadás — ezért tűnnek jónak a "
              "multiméteres mérések." % (BOLD, OFF))
        print("  Sorrendben: 1) 100 Ohm soros ellenallas a CLK es a LOAD "
              "vonalba, az ESP32 labanal;")
        print("              2) ha ez kevés, SPI_BAUD = %d a config.py-ban."
              % best[0])
    elif all(r[1] == r[2] == baseline for r in slower):
        print("A hossz %d Hz-től lefelé mindenhol %d, és stabil."
              % (config.SPI_BAUD, baseline))
        print("  Ez %snem órajel-probléma.%s" % (BOLD, OFF))
        extent = chain_extent(sample) if HW_REV == 2 else baseline
        if not report_pin_faults(sample, extent):
            print("  %sHa ennél több node-od van, a %d. bekötését nézd meg "
                  "(3V3, GND, DATA).%s" % (DIM, extent + 1, OFF))
    else:
        print("A hossz ingadozik, de nem javul lassítva — kontakthiba a "
              "valószínű ok. Futtasd a %swiggle%s parancsot." % (BOLD, OFF))


# --------------------------------------------------------------------------
# 6 -- raw bytes, for when something is just weird
# --------------------------------------------------------------------------

def cmd_raw(board):
    """Nyers bájtsor élőben — debughoz."""
    raw = input("Hány bájtot olvassak? Enter = %d> " % PROBE_LEN).strip()
    n = int(raw) if raw.isdigit() else PROBE_LEN
    board.open(n)
    print("  %sBármely billentyű = vége.%s\n" % (DIM, OFF))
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
        if state != "jó":
            return i, state, why
    return None, None, None


def where(node):
    """Human bearings for a node number: its row, and the square above it."""
    row, col = divmod(node - 1, 8)
    place = "%d. sor %d. node-ja" % (row + 1, col + 1)
    try:
        sq2node = square_to_node(8, 8)
        for square, n in sq2node.items():
            if n == node - 1:
                place += ", %s mező alatt" % (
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
        return "jó", ""
    if HW_REV == 2 and all(classify(byte) in ("idle", "piece") for byte in counter):
        stray = next((byte for byte in counter if untidy(byte)), None)
        if stray is not None:
            return "jó", "lebegő nem használt láb (0x%02X) — a mező működik" % stray
        return "jó", ""
    if len(counter) > 1:
        return "INGADOZIK", "szakadós forrasztás — ezt forraszd újra"
    byte, = counter
    state = classify(byte)
    if state == "frozen":
        return "BEFAGYOTT", "nem tol: nincs CLK ezen a node-on"
    if state == "dead":
        return "HALOTT", explain_idle(byte)
    if byte == MAGNET:
        return "HALOTT", "nincs táp/DATA, vagy mágnes van rajta"
    if state == "idle":
        return "jó", "lebegő nem használt láb (0x%02X) — a mező működik" % byte
    return "HIBÁS", "váratlan bájt"


def cmd_scan(board):
    """Melyik node a hibás — bájt-eloszlás több tucat olvasásból."""
    input("Vedd el a mágneseket a lánc közeléből, aztán Enter> ")
    board.open(PROBE_LEN)
    print("  %d olvasás..." % SCAN_FRAMES)
    hist, lengths = sample_hist(board)
    longest = max(lengths)
    extent = scan_extent(hist, lengths)
    print("\n  hossz: %s" % ", ".join(
        "%d node (%dx)" % (n, c) for n, c in sorted(lengths.items())))
    warn_unstable(set(lengths))

    # One node past the end too: a frozen node is invisible in the length,
    # because it is the very thing that hides everything behind it.
    bad = []
    print("\n  %-5s %-24s %s" % ("node", "bájtok", "állapot"))
    for i in range(min(extent + 1, PROBE_LEN)):
        counter = hist[i]
        if i >= extent and is_end_marker(counter):
            break
        state, why = _verdict(counter)
        bytes_seen = " ".join("%02X×%d" % kv for kv in
                              sorted(counter.items(), key=lambda kv: -kv[1]))
        colour = GREEN if state == "jó" else (
            YELLOW if state == "INGADOZIK" else RED)
        print("  %-5d %-24s %s%s%s %s%s%s"
              % (i + 1, bytes_seen, colour, state, OFF, DIM, why, OFF))
        if state != "jó":
            bad.append(i + 1)

    print("")
    if not bad and longest == 0:
        print("  %sNem látok élő node-ot; a lánc eleje 0x00.%s" % (RED, OFF))
    elif not bad:
        print("  %s%sMind a %d node hibátlan.%s" % (BOLD, GREEN, longest, OFF))
    else:
        print("  %sJavítandó node-ok: %s%s"
              % (BOLD, ", ".join(str(x) for x in bad), OFF))
        print("  %sA legkisebb sorszámút javítsd először — az elfedi a "
              "mögötte lévőket.%s" % (DIM, OFF))
    board.close_chain()


# --------------------------------------------------------------------------
# 9 -- locate the fault: which junction, which wire
# --------------------------------------------------------------------------

def _probe(a, b, what):
    print("     csipogó: %s%s%s  <->  %s%s%s   (%s)"
          % (BOLD, a, OFF, BOLD, b, OFF, what))


def _diag_frozen(board, k):
    """A node whose Q7 never moves: 0xFF on every frame.

    Only three things reach a node besides data: 3V3, CLK and LOAD.  If the
    register is never clocked it keeps presenting whatever LOAD last latched
    into it, which is its own sensor bit -- so a magnet on *that* node still
    changes the byte.  That single observation separates a missing clock
    from a missing supply or load pulse, with no meter at all.
    """
    print("  A %d. node bájtja befagyott (0xFF): a shift regiszter nem tol." % k)
    print("  %sTedd rá a mágnest erre az egy node-ra%s (%s), aztán Enter> "
          % (BOLD, OFF, where(k)), end="")
    input()
    hist, _ = sample_hist(board, 12)
    seen = set(hist[k - 1])
    print("     olvasva: %s" % " ".join("%02X" % x for x in sorted(seen)))

    if seen and max(seen) < 0x80:
        print("\n  %sA bájt reagált a mágnesre.%s" % (GREEN, OFF))
        print("  Tehát a node %skapja a 3V3-at és a LOAD-ot%s, és a DATA-ja "
              "eljut visszafelé." % (BOLD, OFF))
        print("  %sEgyetlen hibás vonal marad: a CLK.%s" % (BOLD + RED, OFF))
        print("  Javítandó: a %d. és %d. node közti %sCLK%s szakasz, "
              "elsőként a %d. node padja (az a frissebb forrasztás)."
              % (k - 1, k, BOLD, OFF, k))
        _probe("%d. node CLK pad" % (k - 1), "%d. node CLK pad" % k,
               "ha nem csipog, megvan")
        _probe("ESP32 GPIO22", "%d. node CLK pad" % k,
               "ha ez sem csipog, a szakadás feljebb van")
        return

    print("\n  %sA bájt nem reagált a mágnesre.%s" % (YELLOW, OFF))
    print("  Akkor nem csak a CLK hiányzik: a LOAD vagy a táp sem ér oda.")
    print("  Sorrendben mérd:")
    _probe("%d. node 3V3 pad" % k, "GND", "~3 V kell; 0 V = szakadt táp")
    _probe("ESP32 GPIO21", "%d. node LOAD pad" % k, "LOAD vonal")
    _probe("ESP32 GPIO22", "%d. node CLK pad" % k, "CLK vonal")


def _diag_dead(k, byte):
    """Follow up on a steady invalid byte."""
    print("  A %d. node bájtja mindig 0x%02X." % (k, byte))
    if HW_REV == 2:
        print("  %s" % explain_idle(byte))
    print("  A DS-en 100k lehúzás van, ezért a %snyitott DATA is 0x00%s-t ad, "
          "nem 0xFF-et." % (BOLD, OFF))
    print("  Két lehetőség, ebben a sorrendben:")
    _probe("%d. node 3V3 pad" % k, "GND", "~3 V kell; 0 V = nincs táp")
    _probe("%d. node DATA-ki (Q7)" % k, "%d. node DATA-be (DS)" % (k - 1),
           "a visszafelé menő DATA szakasz")
    if HW_REV == 2:
        print("  %sHa a táp és a DATA jó, mérd meg a CLK/LOAD jelet és az U2 "
              "11-es lábán a 3V3-at.%s" % (DIM, OFF))
    else:
        print("  %sHa a táp és a DATA is jó, akkor a node U2-je (74HC165) halott, "
              "vagy mágnes van rajta.%s" % (DIM, OFF))


def _diag_flaky(k, counter):
    """Several different values from one position: contact, not wiring."""
    print("  A %d. node bájtja %singadozik%s: %s"
          % (k, YELLOW, OFF,
             " ".join("%02X×%d" % kv for kv in sorted(counter.items(),
                                                      key=lambda kv: -kv[1]))))
    print("  Ingadozás = %sszakadós kontaktus%s, nem szakadás. Multiméterrel "
          "jónak fog tűnni, mert a mérés közben épp érintkezik."
          % (BOLD, OFF))
    print("  Javítandó: a %d. és %d. node közti %smind az öt%s forrasztás, "
          "mindkét végén." % (k - 1, k, BOLD, OFF))
    print("  %sUtána rögzítsd a node-ot mechanikusan, különben visszajön.%s"
          % (DIM, OFF))


def cmd_diag(board):
    """Hol a hiba — a hibás node-tól a konkrét vonalig."""
    input("Vedd el a mágneseket a lánc közeléből, aztán Enter> ")
    board.open(PROBE_LEN)
    print("  %d olvasás..." % SCAN_FRAMES)
    hist, lengths = sample_hist(board)
    longest = max(lengths)
    warn_unstable(set(lengths))

    i, state, _why = first_fault(hist, scan_extent(hist, lengths))
    if i is None:
        if longest == 0:
            print("  %sNem látok élő node-ot; a lánc eleje 0x00.%s" % (RED, OFF))
            board.close_chain()
            return
        print("\n  %s%sMind a %d node hibátlan — nincs mit keresni.%s"
              % (BOLD, GREEN, longest, OFF))
        # A soft reset restarts the ESP32 but never the nodes: they stay on
        # 3V3 across it.  A node that came up on a marginal supply (parasitic
        # power through the CLK/LOAD protection diodes, say) still clocks out
        # the expected idle byte, because the 74HC165 works before the sensor
        # does -- so the chain looks perfect and no square ever triggers.
        print("  %sHa a lánc hibátlan, de egy mező sem érzékel mágnest: "
              "húzd ki és dugd vissza az USB-t.%s" % (DIM, OFF))
        print("  %sA soft reset csak az ESP32-t indítja újra, a node-okat "
              "nem — azoknak igazi power cycle kell.%s" % (DIM, OFF))
        board.close_chain()
        return

    k = i + 1
    print("\n  %sElső hibás pozíció: %d. node%s — %s"
          % (BOLD, k, OFF, where(k)))
    if k > 1:
        print("  %sAz előtte lévő %d node hibátlan, tehát a hiba a "
              "%d->%d átmenetben van.%s" % (DIM, k - 1, k - 1, k, OFF))
    print("")

    if state == "INGADOZIK":
        _diag_flaky(k, hist[i])
    elif state == "BEFAGYOTT":
        _diag_frozen(board, k)
    else:
        _diag_dead(k, next(iter(hist[i])))

    print("\n  %sJavítás után: make diag újra. A mögötte lévő node-okról "
          "addig semmit nem tudunk.%s" % (DIM, OFF))
    board.close_chain()


# --------------------------------------------------------------------------

# --------------------------------------------------------------------------
# 10 -- a guided walk: the tool says where to put the piece
# --------------------------------------------------------------------------

SWEEP_HOLD_FRAMES = 3   # frames a reading must hold before it counts


def cmd_sweep(board):
    """Vezetett teszt: a tábla megmondja, hova tedd a bábut."""
    import config

    rows, cols = config.NODE_ROWS, config.NODE_COLS
    n, _, _ = probe_span(board)
    board.close_chain()
    if n == 0:
        print("  %sNem látok élő node-ot.%s" % (RED, OFF))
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

    print("  Egy bábut tologatsz végig a láncon. A kiemelt mezőre tedd.")
    print("  %sEnter/s = kihagyás · q = vége%s" % (DIM, OFF))
    print("  napló: %s" % os.path.relpath(path, REPO))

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
                        lines.append("  %s%s%s — tedd rá a bábut   %s(%d/%d kész)%s"
                                     % (BOLD, name, OFF, DIM, node, n, OFF))
                    else:
                        lines.append("  %s%s%s — %sez a node nem válaszol, "
                                     "nem tesztelhető%s   %s(s = tovább)%s"
                                     % (BOLD, name, OFF, RED, OFF, DIM, OFF))
                    lines.append("  %snode %d · bájt 0x%02X%s"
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
                        results[name] = "néma" if not live else "kihagyva"
                        log.write("%-3s node %2d  %s  0x%02X  %.0fs\n"
                                  % (name, node + 1,
                                     "NEMA" if not live else "SKIP", byte,
                                     time.time() - started))
                        break
                    time.sleep(POLL_S)
                # Wait for the piece to leave before pointing at the next
                # square, otherwise its magnet can trip the neighbour.
                while results[name] == "ok" and classify(data[node]) == "piece":
                    data = board.read_bytes()
                    lines = draw_board(data, n, sq2node, reach, square)
                    lines.append("  %s%s rendben%s — vedd le a bábut"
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
    print("\n  %s%d mező rendben%s a %d-ből."
          % (GREEN, len(results) - len(bad), OFF, n))
    if bad:
        print("  %snem reagált: %s%s" % (RED, " ".join(bad), OFF))
    print("  napló: %s" % os.path.relpath(path, REPO))


COMMANDS = [
    ("1", "node", "Node teszt", "kész lapok egyesével a jigen", cmd_node),
    ("2", "chain", "Lánc teszt", "egymásba fűzött node-ok végigmérése", cmd_chain),
    ("3", "mapping", "Mező-hozzárendelés", "melyik node melyik mező alatt", cmd_mapping),
    ("4", "wiggle", "Kontakt-keresés", "szakadó forrasztás a lánc hosszából", cmd_wiggle),
    ("5", "board", "Élő tábla", "8x8 nézet, melyik mezőn van bábu", cmd_board),
    ("6", "speed", "Órajel-sweep", "jelintegritás vagy bekötés?", cmd_speed),
    ("7", "raw", "Nyers olvasás", "bájtsor élőben, debughoz", cmd_raw),
    ("8", "scan", "Node-lista", "melyik node hibás és miért", cmd_scan),
    ("9", "diag", "Hibakeresés", "melyik átmenet, melyik vonal", cmd_diag),
    ("10", "sweep", "Vezetett teszt", "a tábla mondja, hova tedd a bábut", cmd_sweep),
]
BY_NAME = {c[1]: c for c in COMMANDS}
BY_KEY = {c[0]: c for c in COMMANDS}


def menu(board):
    while True:
        print("\n%schessbit bench%s  %s%s%s" % (BOLD, OFF, DIM, board.port, OFF))
        for key, _name, title, blurb, _fn in COMMANDS:
            print("  %s%s%s  %-16s %s%s%s" % (BOLD, key, OFF, title, DIM, blurb, OFF))
        print("  %sq%s  Kilépés" % (BOLD, OFF))
        choice = input("\n> ").strip().lower()
        if choice in ("q", "quit", "exit"):
            return
        cmd = BY_KEY.get(choice) or BY_NAME.get(choice)
        if cmd is None:
            print("  ismeretlen: %r" % choice)
            continue
        print("\n%s%s%s — %s" % (BOLD, cmd[2], OFF, cmd[3]))
        try:
            cmd[4](board)
        except KeyboardInterrupt:
            print("\n  megszakítva")
        finally:
            board.close_chain()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", nargs="?", choices=sorted(BY_NAME),
                    help="parancs neve; elhagyva menüt nyit")
    ap.add_argument("--port", help="soros port (alapból automatikus)")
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
