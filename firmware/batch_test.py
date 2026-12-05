"""Batch node tester -- one Enter per board, hands stay on the jig.

Built for the production run: 150 nodes have to be proven good before any
of them is wired into a chain, because one dead module kills the read path
of the whole board and finding it afterwards means unsoldering five wires.

    Enter   test the node now on the jig
    q       stop and print the summary

Each round runs itself: the no-magnet reading is checked first and a bad
node fails immediately without ever asking for the magnet, then the script
says when to bring the magnet in and watches the sensor continuously.  As
soon as the field is seen the node passes and the prompt comes back, so
the fast path is a single keystroke per board.  Enter during the magnet
wait gives up on a node that never reacts.

The built-in LED follows the sensor while the magnet is expected, so the
board itself can be watched instead of the screen.

JIG WIRING (one node's J1 pad row, connect by signal name)

    3V3   -> ESP32 3V3
    GND   -> ESP32 GND
    CLK   -> config.PIN_SCK
    LOAD  -> config.PIN_LOAD
    DATA  -> config.PIN_MISO

The bus is released to high-Z between boards, so nodes can be swapped with
the ESP32 still powered from USB -- see ShiftChain.release().

EXPECTED RAW BYTE (as read, before the firmware's INVERT_BITS)

    NODE_HW_REV=1: 0x80 empty, 0x00 magnet (or no signal).
    NODE_HW_REV=2: 0x81 empty, 0x01 magnet, 0x00 dead or unclocked.
    0xFF indicates a stuck-high read or an open connection.

USAGE

    mpremote connect <port> cp firmware/batch_test.py :
    mpremote connect <port> repl
    >>> import batch_test
"""

import sys
import time

try:
    import uselect as select
except ImportError:          # host-side import for linting only
    import select

import config
from lib.board_state import expected_node_bytes, node_status
from lib.boardlink import ShiftChain

try:
    from machine import Pin
except ImportError:
    Pin = None

HW_REV = getattr(config, "NODE_HW_REV", 1)
NO_MAGNET, MAGNET = expected_node_bytes(HW_REV)

SETTLE_MS = 60          # let the node's supply come up before the first read
POLL_MS = 40            # magnet-watch period
MAGNET_TIMEOUT_MS = 30000

_poll = select.poll()
_poll.register(sys.stdin, select.POLLIN)


def _drain():
    """Throw away anything already typed, so a stray key does not count."""
    while _poll.poll(0):
        sys.stdin.read(1)


def _pressed():
    """True if a key is waiting -- any key, not just Enter."""
    if _poll.poll(0):
        sys.stdin.read(1)
        return True
    return False


def _led():
    profile = config.BOARDS[config.BOARD]
    pin = profile.get("led")
    if pin is None or Pin is None:
        return None, False
    return Pin(pin, Pin.OUT), bool(profile.get("led_active_low"))


def open_chain():
    """One node = one byte, wired exactly like the finished board."""
    return ShiftChain(1,
                      sck=config.PIN_SCK, miso=config.PIN_MISO,
                      mosi=config.PIN_MOSI, load=config.PIN_LOAD,
                      baud=config.SPI_BAUD, polarity=config.SPI_POLARITY,
                      phase=config.SPI_PHASE, soft=config.USE_SOFT_SPI)


def read_stable(chain, samples=8):
    """Read the node a few times; return the byte, or None if it flickers.

    An unstable value means a marginal contact on the jig far more often
    than a bad node, so it is worth separating from a hard failure.
    """
    first = chain.read_raw()[0]
    for _ in range(samples - 1):
        if chain.read_raw()[0] != first:
            return None
    return first


def explain_idle(off):
    """Explain a failed node reading."""
    if off is None:
        return "unstable value -- bad contact on the jig, press the node down harder"
    if off == MAGNET:
        return ("0x00 without magnet -- no power, or bad U1 solder joint, "
                "or a magnet was left near the board")
    state = node_status(off, HW_REV)
    if state == "dead":
        return "0x%02X -- dead node, D0 marker bit missing; check power, CLK, LOAD, DATA, U2/11" % off
    if state == "frozen":
        return "0xFF -- the shift register is not shifting, or DATA is open"
    return "unexpected byte: 0x{:02X}".format(off)


def test_one(chain, led, active_low):
    """Run one board.  Returns (ok, reason)."""
    chain.read_raw()                 # the first frame after power-up is junk
    time.sleep_ms(SETTLE_MS)

    off = read_stable(chain)
    if off != NO_MAGNET:
        return False, explain_idle(off)
    print("  no magnet   : 0x%02X OK -- bring the magnet" % NO_MAGNET)

    _drain()
    t0 = time.ticks_ms()
    while True:
        raw = chain.read_raw()[0]
        if led is not None:
            led.value(0 if (raw == MAGNET) == active_low else 1)
        if raw == MAGNET:
            print("  magnet      : 0x%02X DETECTED" % MAGNET)
            return True, "ok"
        if HW_REV == 2 and node_status(raw, HW_REV) in ("dead", "frozen"):
            return False, explain_idle(raw)
        if _pressed():
            return False, ("the sensor did not respond to the magnet -- U1 reversed, "
                           "bad part, or the magnet is too far away")
        if time.ticks_diff(time.ticks_ms(), t0) > MAGNET_TIMEOUT_MS:
            return False, "timed out waiting for the magnet"
        time.sleep_ms(POLL_MS)


def main():
    led, active_low = _led()
    passed = 0
    failed = []
    n = 0

    print("chessbit batch test -- Enter = measure, q = quit")
    try:
        while True:
            cmd = input("\n[{:3d} pass / {:3d} fail] node on the jig, Enter> "
                        .format(passed, len(failed))).strip().lower()
            if cmd == "q":
                break

            n += 1
            chain = open_chain()
            try:
                ok, why = test_one(chain, led, active_low)
            finally:
                chain.release()
                if led is not None:
                    led.value(1 if active_low else 0)

            if ok:
                passed += 1
                print("  #{}: PASS".format(n))
            else:
                failed.append(n)
                print("  #{}: FAIL -- {}".format(n, why))
    except KeyboardInterrupt:
        print("")

    print("\n=== {} measurements: {} pass, {} fail ===".format(n, passed, len(failed)))
    if failed:
        print("failed units: {}".format(", ".join(str(i) for i in failed)))


main()
