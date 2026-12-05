"""Unit tests for bit unpacking, square mapping and debouncing."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from lib.board_state import (build_square_map, build_node_map, unpack_bits,
                             Debouncer, render_ascii)


class TestUnpack(unittest.TestCase):
    def test_invert_and_order(self):
        # Active-low: 0xFF = no magnets anywhere.
        self.assertEqual(unpack_bits(b"\xff", invert=True), [0] * 8)
        # First bit of the stream is the byte's MSB (the register's D7).
        bits = unpack_bits(bytes([0b01111111]), invert=True)
        self.assertEqual(bits, [1, 0, 0, 0, 0, 0, 0, 0])

    def test_no_invert(self):
        self.assertEqual(unpack_bits(b"\x80", invert=False),
                         [1, 0, 0, 0, 0, 0, 0, 0])


class TestSquareMap(unittest.TestCase):
    def test_default_mapping_covers_all_squares(self):
        m = build_square_map()
        self.assertEqual(sorted(x for x in m if x is not None),
                         list(range(64)))

    def test_default_first_chain_bit_is_h1(self):
        # Strip 1 under rank 1; first bit clocked out is D7 = sensor 8 = h.
        m = build_square_map()
        self.assertEqual(m[0], 7)          # h1
        self.assertEqual(m[7], 0)          # a1 (last bit of byte 0)
        self.assertEqual(m[8], 15)         # h2

    def test_strips_from_rank8(self):
        m = build_square_map(strips_from_rank8=True)
        self.assertEqual(m[0], 63)         # h8
        self.assertEqual(m[7], 56)         # a8

    def test_bit0_is_file_h(self):
        m = build_square_map(bit0_is_file_h=True)
        self.assertEqual(m[0], 0)          # D7 now sits on the a-file side
        self.assertEqual(m[7], 7)

    def test_serpentine_flips_odd_strips(self):
        m = build_square_map(serpentine=True)
        self.assertEqual(m[0], 7)          # strip 0 unchanged: h1
        self.assertEqual(m[8], 8)          # strip 1 flipped: a2 first

    def test_smaller_board(self):
        m = build_square_map(n_strips=4)
        self.assertEqual(len(m), 32)
        self.assertEqual(sorted(x for x in m if x is not None),
                         list(range(32)))


class TestNodeMap(unittest.TestCase):
    def test_covers_all_squares_once(self):
        m = build_node_map()
        squares = [x for x in m if x is not None]
        self.assertEqual(sorted(squares), list(range(64)))

    def test_only_first_bit_of_each_byte_used(self):
        m = build_node_map()
        self.assertEqual(len(m), 64 * 8)
        for pos, sq in enumerate(m):
            if pos % 8 == 0:
                self.assertIsNotNone(sq)
            else:
                self.assertIsNone(sq)

    def test_serpentine_default(self):
        m = build_node_map()             # node 0 = a1, snake upward
        self.assertEqual(m[0], 0)        # a1
        self.assertEqual(m[7 * 8], 7)    # node 7 -> h1
        self.assertEqual(m[8 * 8], 15)   # node 8 -> h2 (row reversed)
        self.assertEqual(m[15 * 8], 8)   # node 15 -> a2

    def test_straight_rows(self):
        m = build_node_map(serpentine=False)
        self.assertEqual(m[8 * 8], 8)    # node 8 -> a2

    def test_from_rank8_and_file_h(self):
        m = build_node_map(rows_from_rank8=True, first_col_is_file_h=True)
        self.assertEqual(m[0], 63)       # h8
        self.assertEqual(m[7 * 8], 56)   # a8

    def test_small_board(self):
        m = build_node_map(rows=6, cols=6)
        squares = [x for x in m if x is not None]
        self.assertEqual(len(squares), 36)


class TestDebouncer(unittest.TestCase):
    def test_requires_stable_time(self):
        d = Debouncer(4, debounce_ms=125)
        raw = [1, 0, 0, 0]
        self.assertEqual(d.feed(raw, 0), [])      # disagreement starts
        self.assertEqual(d.feed(raw, 100), [])    # not yet stable
        self.assertEqual(d.feed(raw, 130), [(0, 1)])
        self.assertEqual(d.state[0], 1)

    def test_glitch_rejected(self):
        d = Debouncer(1, debounce_ms=125)
        d.feed([1], 0)
        self.assertEqual(d.feed([0], 60), [])     # glitch resets the timer
        d.feed([1], 80)
        self.assertEqual(d.feed([1], 180), [])    # only 100 ms since reset
        self.assertEqual(d.feed([1], 210), [(0, 1)])

    def test_jitter_tolerant(self):
        # One late sample (GC pause) must not delay acceptance further.
        d = Debouncer(1, debounce_ms=125)
        d.feed([1], 0)
        self.assertEqual(d.feed([1], 500), [(0, 1)])

    def test_initial_state(self):
        d = Debouncer(2, debounce_ms=125, initial=[1, 0])
        self.assertEqual(d.feed([1, 0], 0), [])
        self.assertEqual(d.state, [1, 0])

    def test_missing_node_sample_holds_state_and_breaks_debounce(self):
        d = Debouncer(2, debounce_ms=125, initial=[1, 0])
        self.assertEqual(d.feed([0, 1], 0), [])
        self.assertEqual(d.feed([None, None], 100), [])
        self.assertEqual(d.feed([0, 1], 150), [])
        self.assertEqual(d.state, [1, 0])
        self.assertEqual(d.feed([0, 1], 275), [(0, 0), (1, 1)])


class TestRender(unittest.TestCase):
    def test_render_dimensions(self):
        occ = [0] * 64
        occ[0] = 1
        text = render_ascii(occ)
        lines = text.splitlines()
        self.assertEqual(len(lines), 9)
        self.assertTrue(lines[7].startswith("1 #"))


if __name__ == "__main__":
    unittest.main()
