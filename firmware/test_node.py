"""Single-node bench test -- runs on the ESP32 with the pogo-pin jig.

Every node has to be proven good BEFORE it goes into the chain.  The
74HC165 modules are daisy-chained, so one dead module kills the read path
of the whole board -- and finding it after the modules are glued to the
carrier sheet and wired with five soldered wires each is a nightmare.

JIG WIRING
    Five pogo pins (or a 1x5 pin header pressed into the holes) onto one
    node's J1 pad row. Connect by signal name:

        3V3   -> ESP32 3V3
        GND   -> ESP32 GND
        CLK   -> config.PIN_SCK    (18)
        LOAD  -> config.PIN_LOAD   (5)
        DATA  -> config.PIN_MISO   (19)

    The node under test is the entire chain, so it reads back as one byte.
    Its own DATA_IN is held low by the on-board 100k pull-down (R1), which
    makes a break in the upstream data path read as zeros.

EXPECTED RAW BYTE (as read, before the firmware's INVERT_BITS)
    NODE_HW_REV=1: 0x80 empty, 0x00 magnet (or no signal).
    NODE_HW_REV=2: 0x81 empty, 0x01 magnet, 0x00 dead or unclocked.
    0xFF indicates a stuck-high read or an open connection.

USAGE
    Copy this file next to main.py on the board, then:

        import test_node

    Press Enter to test the node on the jig, 's' + Enter to skip/retry,
    'q' + Enter to stop and print the summary.
"""

import config
from lib.board_state import expected_node_bytes, node_status
from lib.boardlink import ShiftChain

HW_REV = getattr(config, "NODE_HW_REV", 1)
NO_MAGNET, MAGNET = expected_node_bytes(HW_REV)


def open_chain():
    """One node = one byte, wired exactly like the finished board."""
    return ShiftChain(1,
                      sck=config.PIN_SCK, miso=config.PIN_MISO,
                      mosi=config.PIN_MOSI, load=config.PIN_LOAD,
                      baud=config.SPI_BAUD, polarity=config.SPI_POLARITY,
                      phase=config.SPI_PHASE, soft=config.USE_SOFT_SPI)


def read_byte(chain, samples=8):
    """Read the node a few times; return the byte, or None if it flickers.

    An unstable value means a marginal contact on the jig far more often
    than a bad node, so it is worth separating from a hard failure.
    """
    first = chain.read_raw()[0]
    for _ in range(samples - 1):
        if chain.read_raw()[0] != first:
            return None
    return first


def diagnose(off, on):
    """Map the (no magnet, magnet) pair to a verdict and a likely cause."""
    if off is None or on is None:
        return False, "unstable reading -- reseat the node on the jig"
    if off == NO_MAGNET and on == MAGNET:
        return True, "ok"
    states = (node_status(off, HW_REV), node_status(on, HW_REV))
    if "dead" in states:
        return False, ("dead node (D0 marker missing) -- check power, CLK, "
                       "LOAD, DATA and U2 pin 11")
    if "frozen" in states:
        return False, "0xFF -- stuck-high DATA or no shifting; check CLK and U2"
    if off == MAGNET and on == MAGNET:
        return False, ("no signal (0x00 both ways) -- check 3V3/GND contact, "
                       "U1 solder joints, or a dead sensor")
    if off == NO_MAGNET and on == NO_MAGNET:
        return False, ("sensor does not react to the magnet -- U1 rotated, "
                       "wrong part, or the magnet is too far away")
    return False, "unexpected pattern: off=0x{:02X} on=0x{:02X}".format(off, on)


def main():
    chain = open_chain()
    passed = 0
    failed = []
    n = 0

    print("chessbit node test -- Enter = test, 's' = skip, 'q' = quit")
    while True:
        cmd = input("\n[{:3d} ok / {:3d} bad] place node, Enter> "
                    .format(passed, len(failed))).strip().lower()
        if cmd == "q":
            break
        if cmd == "s":
            continue

        n += 1
        off = read_byte(chain)
        print("  no magnet: {}".format(
            "0x{:02X}".format(off) if off is not None else "unstable"))

        input("  hold the magnet over the sensor, Enter> ")
        on = read_byte(chain)
        print("  magnet   : {}".format(
            "0x{:02X}".format(on) if on is not None else "unstable"))

        ok, why = diagnose(off, on)
        if ok:
            passed += 1
            print("  #{}: PASS".format(n))
        else:
            failed.append(n)
            print("  #{}: FAIL -- {}".format(n, why))

    print("\n=== {} tested: {} pass, {} fail ===".format(n, passed, len(failed)))
    if failed:
        print("failed: {}".format(", ".join(str(i) for i in failed)))


main()
