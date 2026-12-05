"""Shared host-side plumbing for the chessbit bench tools.

Everything that talks to the ESP32 lives here so the individual bench
commands in chessbit.py stay short: a serial transport, a small helper
library pushed onto the board, terminal key handling and the colours.

The split matters because `mpremote run` executes through the raw REPL and
never forwards stdin -- an input() prompt on the board can only be reached
by typing `import ...` into a REPL by hand.  So the board does the reading
and the host does the talking.
"""

import glob
import os
import select
import sys
import termios
import tty

try:
    from mpremote.transport_serial import SerialTransport
except ImportError:  # pragma: no cover - depends on the host's installation
    import shutil

    # mpremote is often installed under a different interpreter than the
    # default python3 (Homebrew keeps it with the python it was built
    # against).  Re-exec into that one rather than making the user find it.
    _mpr = shutil.which("mpremote")
    _interp = None
    if _mpr:
        with open(_mpr, "r", errors="replace") as _fh:
            _first = _fh.readline()
        if _first.startswith("#!"):
            _interp = _first[2:].strip().split()[0]
    _argv0 = os.path.abspath(sys.argv[0])
    if not os.path.isfile(_argv0):      # "python3 -c ..." has nothing to re-run
        sys.exit("run a script file, or use the python that has mpremote")
    if _interp and os.path.realpath(_interp) != os.path.realpath(sys.executable):
        os.execv(_interp, [_interp, _argv0] + sys.argv[1:])
    sys.exit("mpremote is not installed for this Python.  pip install mpremote")

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCAL_BOARDLINK = os.path.join(REPO, "firmware", "lib", "boardlink.py")

# The firmware's mapping code is pure Python, so the bench can build the very
# same square map the board will use instead of reimplementing it here.
sys.path.insert(0, os.path.join(REPO, "firmware"))

import config
from lib.board_state import (count_live_nodes, expected_node_bytes,
                             has_node_marker, node_status)

HW_REV = getattr(config, "NODE_HW_REV", 1)
NO_MAGNET, MAGNET = expected_node_bytes(HW_REV)
UNSTABLE = -1

GREEN = "\033[32m"
RED = "\033[31m"
YELLOW = "\033[33m"
BOLD = "\033[1m"
DIM = "\033[2m"
OFF = "\033[0m"

# Runs on the ESP32.  Kept to plain reads so one round trip stays a few ms.
BOARD_SETUP = """
import time
import config
from machine import Pin
from lib.boardlink import ShiftChain

_prof = config.BOARDS[config.BOARD]
_lp = _prof.get('led')
_led = Pin(_lp, Pin.OUT) if _lp is not None else None
_lal = bool(_prof.get('led_active_low'))
_c = None

def _setled(on):
    if _led is not None:
        _led.value(int(bool(on) != _lal))

def _open(n=1, baud=0):
    global _c
    _c = ShiftChain(n, sck=config.PIN_SCK, miso=config.PIN_MISO,
                    mosi=config.PIN_MOSI, load=config.PIN_LOAD,
                    baud=(baud or config.SPI_BAUD),
                    polarity=config.SPI_POLARITY,
                    phase=config.SPI_PHASE, soft=config.USE_SOFT_SPI)
    _c.read_raw()          # the first frame after power-up is undefined
    time.sleep_ms(60)      # let the nodes' supply settle

def _close():
    global _c
    if _c is not None:
        _c.release()       # float the bus so the next board can be swapped in
        _c = None
    _setled(False)

def _hex():
    return ''.join('%02X' % b for b in _c.read_raw())

def _rd(n=8):
    v = _c.read_raw()[0]
    for _ in range(n - 1):
        if _c.read_raw()[0] != v:
            return -1
    return v

def _watch(magnet):
    v = _rd(2)
    _setled(v == magnet)
    return v

"""


def find_port(explicit=None):
    if explicit:
        return explicit
    env = os.environ.get("CHESSBIT_PORT")
    if env:
        return env
    for pattern in ("/dev/cu.SLAB_USBtoUART", "/dev/cu.usbserial-*",
                    "/dev/cu.wchusbserial*", "/dev/ttyUSB*", "/dev/ttyACM*"):
        hits = sorted(glob.glob(pattern))
        if hits:
            return hits[0]
    sys.exit("no serial port -- plug in the ESP32, or pass: --port")


class Cbreak:
    """Read single keys without Enter, and put the terminal back after."""

    def __enter__(self):
        self.tty = sys.stdin.isatty()
        if not self.tty:            # piped input: no raw mode, no give-up key
            return self
        self.fd = sys.stdin.fileno()
        self.saved = termios.tcgetattr(self.fd)
        tty.setcbreak(self.fd)
        return self

    def __exit__(self, *exc):
        if self.tty:
            termios.tcsetattr(self.fd, termios.TCSADRAIN, self.saved)

    def drain(self):
        while self.tty and select.select([sys.stdin], [], [], 0)[0]:
            os.read(self.fd, 64)

    def pressed(self):
        return self.key() is not None

    def key(self):
        """The key waiting, or None.  Returns it so callers can act on it.

        pressed() threw the character away, which meant any key could only
        ever mean "stop" -- a live view cannot offer a second action, such
        as opening a detail pane, without knowing which key arrived.
        """
        if self.tty and select.select([sys.stdin], [], [], 0)[0]:
            data = os.read(self.fd, 64)
            return data.decode("utf-8", "replace")[:1] or ""
        return None


class Board:
    """The ESP32 under the bench, held in the raw REPL for the session."""

    def __init__(self, port):
        self.port = port
        self.t = SerialTransport(port)
        self.t.enter_raw_repl(soft_reset=True)
        self._sync_driver()
        self.t.exec(BOARD_SETUP)

    def _sync_driver(self):
        """Push the current driver, so release() is guaranteed to be there."""
        try:
            self.t.fs_put(LOCAL_BOARDLINK, "lib/boardlink.py")
        except Exception as exc:               # noqa: BLE001 - advisory only
            print("%s(copying boardlink.py was skipped: %s)%s" % (DIM, exc, OFF))

    def call(self, expr):
        """Evaluate an expression on the board and return it as an int."""
        return int(self.t.eval(expr))

    def text(self, expr):
        """Evaluate an expression that returns a str."""
        return self.t.eval(expr).decode().strip().strip("'\"")

    def open(self, n_bytes=1, baud=0):
        """Open the chain; baud=0 keeps config.SPI_BAUD."""
        self.t.exec("_open(%d, %d)" % (n_bytes, baud))

    def close_chain(self):
        self.t.exec("_close()")

    def read_bytes(self):
        return bytes.fromhex(self.text("_hex()"))

    def close(self):
        try:
            self.close_chain()
            self.t.exit_raw_repl()
        finally:
            self.t.close()


# Byte bit -> 74HC165 pin. D1-D6 (and D0 on v1) should read low.
HC165_PIN = {7: "6 (D7)", 6: "5 (D6)", 5: "4 (D5)", 4: "3 (D4)",
             3: "14 (D3)", 2: "13 (D2)", 1: "12 (D1)", 0: "11 (D0)"}


def chain_len(data):
    """Count v2 replies, or estimate v1 length by trimming silent tail bytes."""
    if HW_REV == 2:
        return count_live_nodes(data)
    return chain_extent(data)


def chain_extent(data):
    """Byte position after the last reply, including any holes before it."""
    n = len(data)
    while n > 0 and not is_reply(data[n - 1]):
        n -= 1
    return n


def is_reply(byte):
    return has_node_marker(byte) if HW_REV == 2 else byte not in (0x00, 0xFF)


def classify(byte):
    return node_status(byte, HW_REV)


def stuck_pins(byte):
    """Grounded inputs that read high on this byte, as 74HC165 pin labels."""
    return [HC165_PIN[b] for b in range(6, 0 if HW_REV == 2 else -1, -1)
            if byte & (1 << b)]


def explain_idle(off):
    """Explain a failed node reading."""
    if off == UNSTABLE:
        return "unstable value -- bad contact on the jig, press the node down harder"
    if off == MAGNET:
        return ("0x00 without magnet -- no contact/power, bad U1 solder joint, "
                "or a magnet was left near the board")
    state = classify(off)
    if state == "dead":
        return "0x%02X -- dead node, D0 marker bit missing; check power, CLK, LOAD, DATA, U2/11" % off
    if state == "frozen":
        return "0xFF -- the shift register is not shifting, or DATA is open"
    return "unexpected byte: 0x%02X" % off
