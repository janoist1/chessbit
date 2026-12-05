"""Wokwi demo entry point -- runs on the emulated ESP32 in MicroPython.

Drives the REAL chessbit driver (boardlink.ShiftChain) and the REAL bit
unpacking (board_state.unpack_bits) against a chain of custom 74HC165 chips,
one pushbutton per node standing in for a hall sensor.  Press a button in
the simulator (magnet present) and its square flips to occupied on the
serial monitor -- the node<->ESP32 read path, live.

This is one 8-node rank (config.NODE_COLS wide), the smallest layout that
shows the full chain working; regenerate the diagram with a bigger N to
model more.  SoftSPI in mode 0 is used here because bit-banged GPIO is the
most robust against the Wokwi timing model; on real hardware the firmware
default is hardware SPI mode 2 (see docs/03-elektronika.md and R4 -- if you
see a one-square rotation in the sim, that IS the mode dependency, live).

The logic is identical to firmware/main.py's read path; correctness of the
full pipeline is proven on CPython by tests/test_boardlink.py.
"""

import time

import board_state
import config
from boardlink import ShiftChain

N = 8   # nodes in this demo rank (one row)

# Chain-bit -> square map for a single straight row of N nodes.
sq_map = board_state.build_node_map(rows=1, cols=N, serpentine=False)

chain = ShiftChain(
    n_bytes=N,
    sck=config.PIN_SCK, miso=config.PIN_MISO,
    mosi=config.PIN_MOSI, load=config.PIN_LOAD,
    baud=config.SPI_BAUD,
    polarity=0, phase=0,   # mode 0 for the sim; HW default is mode 2
    soft=True)


def read_row():
    bits = board_state.unpack_bits(chain.read_raw(), invert=config.INVERT_BITS)
    occ = [0] * N
    for pos, sq in enumerate(sq_map):
        if sq is not None and sq < N:
            occ[sq] = bits[pos]
    return occ


def render(occ):
    cells = " ".join("#" if v else "." for v in occ)
    files = " ".join(chr(ord("a") + i) for i in range(N))
    return "  [{}]   ({})".format(cells, files)


print("chessbit Wokwi demo -- {}-node rank, SoftSPI mode 0".format(N))
print("press a button = place a magnet on that square")

prev = None
while True:
    occ = read_row()
    if occ != prev:
        raw = chain.read_raw()
        print("{}   raw={}".format(
            render(occ), " ".join("{:02X}".format(b) for b in raw)))
        prev = list(occ)
    time.sleep_ms(1000 // config.SCAN_HZ)
