"""Exercises the real ShiftChain read path (lib/boardlink.py) on CPython
against a logical 74HC165-chain model (fake_machine).

tools/simulate.py validates the encode/decode MATH but rolls its own
packing; this test drives the actual firmware driver -- the LOAD latch
pulse and spi.readinto -- so a bug in boardlink.py itself (missing latch,
wrong byte order, off-by-one in the chain) is caught here, not on the bench.
"""

import os
import random
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)                          # fake_machine
sys.path.insert(0, os.path.join(HERE, ".."))      # config, lib
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))  # simulate

import fake_machine
sys.modules["machine"] = fake_machine             # boardlink imports `machine`

import config
from lib import board_state
from lib.boardlink import ShiftChain
from fake_machine import HC165Chain

import simulate  # reuse the tested encoder for cross-checking

START_OCC = [1] * 16 + [0] * 32 + [1] * 16        # ranks 1,2,7,8 occupied


def node_map():
    return board_state.build_node_map(
        rows=config.NODE_ROWS, cols=config.NODE_COLS,
        serpentine=config.NODE_SERPENTINE,
        rows_from_rank8=config.NODES_FROM_RANK8,
        first_col_is_file_h=config.NODE_FIRST_IS_FILE_H)


def strip_map():
    return board_state.build_square_map(
        n_strips=config.NUM_STRIPS,
        strips_from_rank8=config.STRIPS_FROM_RANK8,
        bit0_is_file_h=config.BIT0_IS_FILE_H,
        serpentine=config.SERPENTINE)


def read_occupancy(chain_driver, sq_map, marker_nodes=False):
    """The exact read path firmware/main.py runs, using the real driver."""
    return board_state.decode_occupancy(chain_driver.read_raw(), sq_map,
                                        config.INVERT_BITS,
                                        marker_nodes=marker_nodes)


class BoardlinkRoundTrip(unittest.TestCase):
    def setUp(self):
        fake_machine.reset()

    def _driver(self, n_bytes, wired=None):
        chain = HC165Chain((n_bytes if wired is None else wired) * 8)
        fake_machine.install_chain(chain, load_id=config.PIN_LOAD)
        sc = ShiftChain(
            n_bytes=n_bytes, sck=config.PIN_SCK, miso=config.PIN_MISO,
            mosi=config.PIN_MOSI, load=config.PIN_LOAD,
            baud=config.SPI_BAUD, polarity=config.SPI_POLARITY,
            phase=config.SPI_PHASE, soft=config.USE_SOFT_SPI)
        return chain, sc

    # --- node topology (the primary build) --------------------------------

    def test_node_start_position(self):
        sq_map = node_map()
        chain, sc = self._driver(config.NODE_ROWS * config.NODE_COLS)
        chain.load_occupancy(START_OCC, sq_map)
        self.assertEqual(read_occupancy(sc, sq_map), START_OCC)

    def test_v1_legacy_chain_keeps_zero_as_magnet(self):
        sq_map = board_state.build_node_map(rows=4)
        chain, sc = self._driver(32)
        occ = [1] * 32 + [0] * 32
        occ[sq_map[0]] = 0
        chain.load_occupancy(occ, sq_map)
        self.assertEqual(bytes(sc.read_raw()), b"\x80" + bytes(31))
        self.assertEqual(board_state.node_status(0x00, 1), "piece")
        self.assertEqual(read_occupancy(sc, sq_map), occ)

    def test_v2_counts_markers_with_magnets_and_preserves_positions(self):
        sq_map = board_state.build_node_map(rows=1, cols=6)
        chain, sc = self._driver(6, wired=5)
        occ = [0, 0, 1, 0, 1] + [0] * 59
        chain.load_occupancy(occ, sq_map[:40], marker_nodes=True)
        chain.parallel[8:16] = [0] * 8       # dead byte with more nodes behind it
        chain.parallel[24:32] = [1] * 8      # stuck high despite bit 0 being set
        raw = sc.read_raw()
        self.assertEqual(bytes(raw), b"\x81\x00\x01\xff\x01\x00")
        self.assertEqual(board_state.count_live_nodes(raw), 3)
        self.assertEqual(board_state.node_status(0x00, 2), "dead")
        self.assertEqual(board_state.node_status(0xFF, 2), "frozen")
        self.assertEqual(board_state.node_status(0x01, 2), "piece")
        self.assertEqual(board_state.node_status(0x81, 2), "idle")
        got = read_occupancy(sc, sq_map, marker_nodes=True)
        self.assertEqual(got[:6], [0, None, 1, None, 1, None])

    def test_node_single_square_maps_correctly(self):
        """One magnet on each square in turn must light exactly that square --
        catches any chain-order / serpentine / off-by-one wiring bug."""
        sq_map = node_map()
        chain, sc = self._driver(config.NODE_ROWS * config.NODE_COLS)
        for square in range(64):
            occ = [0] * 64
            occ[square] = 1
            chain.load_occupancy(occ, sq_map)
            got = read_occupancy(sc, sq_map)
            self.assertEqual(got, occ,
                             "square {} misrouted through the chain".format(square))

    def test_node_random_positions(self):
        sq_map = node_map()
        chain, sc = self._driver(config.NODE_ROWS * config.NODE_COLS)
        rng = random.Random(1234)
        for _ in range(200):
            occ = [rng.randint(0, 1) for _ in range(64)]
            chain.load_occupancy(occ, sq_map)
            self.assertEqual(read_occupancy(sc, sq_map), occ)

    # --- strip topology (the alternative build) ---------------------------

    def test_strip_random_positions(self):
        sq_map = strip_map()
        chain, sc = self._driver(config.NUM_STRIPS)
        rng = random.Random(5678)
        for _ in range(200):
            occ = [rng.randint(0, 1) for _ in range(64)]
            chain.load_occupancy(occ, sq_map)
            self.assertEqual(read_occupancy(sc, sq_map), occ)

    # --- driver-level guarantees ------------------------------------------

    def test_read_raw_pulses_load_every_read(self):
        """read_raw must latch (pulse /PL) on every call; without it the
        register would keep clocking out stale/zero data."""
        sq_map = node_map()
        chain, sc = self._driver(config.NODE_ROWS * config.NODE_COLS)
        chain.load_occupancy(START_OCC, sq_map)
        sc.read_raw()
        sc.read_raw()
        self.assertEqual(chain.latch_count, 2)

    def test_matches_simulate_encoder(self):
        """The bytes the real driver clocks out must equal the bytes the
        (independently tested) tools/simulate.py encoder predicts."""
        sq_map = node_map()
        n_bytes = config.NODE_ROWS * config.NODE_COLS
        chain, sc = self._driver(n_bytes)
        rng = random.Random(42)
        for _ in range(50):
            occ = [rng.randint(0, 1) for _ in range(64)]
            chain.load_occupancy(occ, sq_map)
            expected = simulate.pack_chain(occ, sq_map, n_bytes)
            self.assertEqual(bytes(sc.read_raw()), bytes(expected))


if __name__ == "__main__":
    unittest.main(verbosity=2)
