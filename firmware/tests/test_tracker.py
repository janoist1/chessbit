"""Unit tests for the move tracker.  Run on CPython:

    cd firmware && python3 -m unittest discover -s tests -v
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from lib.tracker import (Tracker, LIFT, PLACE, sq_index, sq_name,
                         is_start_position, START_FEN)


class Sim:
    """Feeds LIFT/PLACE sequences with a virtual clock and collects events."""

    def __init__(self, fen=START_FEN):
        self.tr = Tracker(fen)
        self.now = 0
        self.events = []

    def do(self, kind, sq, gap_ms=50):
        self.now += gap_ms
        self.events += self.tr.on_event(kind, sq_index(sq), self.now)

    def lift(self, sq, gap_ms=50):
        self.do(LIFT, sq, gap_ms)

    def place(self, sq, gap_ms=50):
        self.do(PLACE, sq, gap_ms)

    def settle(self, ms=1000):
        self.now += ms
        self.events += self.tr.tick(self.now)

    def moves(self):
        return [e["uci"] for e in self.events if e["ev"] == "move"]


class TestBasicMoves(unittest.TestCase):
    def test_simple_pawn_move(self):
        s = Sim()
        s.lift("e2")
        s.place("e4")
        s.settle()
        self.assertEqual(s.moves(), ["e2e4"])
        self.assertTrue(s.tr.fen().startswith(
            "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3"))

    def test_no_commit_before_quiet_delay(self):
        s = Sim()
        s.lift("e2")
        s.place("e4")
        s.events += s.tr.tick(s.now + 100)   # < 300 ms quiet
        self.assertEqual(s.moves(), [])
        s.settle()
        self.assertEqual(s.moves(), ["e2e4"])

    def test_knight_move(self):
        s = Sim()
        s.lift("g1")
        s.place("f3")
        s.settle()
        self.assertEqual(s.moves(), ["g1f3"])

    def test_adjust_piece_is_not_a_move(self):
        s = Sim()
        s.lift("d2")
        s.place("d2")
        s.settle()
        self.assertEqual(s.moves(), [])
        self.assertFalse(s.tr.pending())

    def test_adjust_opponent_piece_then_move(self):
        s = Sim()
        s.lift("e7")            # white touches black pawn (j'adoube)
        s.place("e7")
        s.lift("e2")
        s.place("e4")
        s.settle()
        self.assertEqual(s.moves(), ["e2e4"])

    def test_two_full_moves(self):
        s = Sim()
        s.lift("e2"); s.place("e4"); s.settle()
        s.lift("e7"); s.place("e5"); s.settle()
        self.assertEqual(s.moves(), ["e2e4", "e7e5"])
        self.assertTrue(s.tr.fen().split()[1] == "w")


class TestCaptures(unittest.TestCase):
    def _to_capture_position(self, s):
        # 1. e4 d5 -> exd5 possible
        s.lift("e2"); s.place("e4"); s.settle()
        s.lift("d7"); s.place("d5"); s.settle()
        s.events.clear()

    def test_capture_victim_removed_first(self):
        s = Sim()
        self._to_capture_position(s)
        s.lift("d5")            # remove captured pawn first
        s.lift("e4")            # then pick up attacker
        s.place("d5")           # place attacker
        s.settle()
        self.assertEqual(s.moves(), ["e4d5"])
        ev = [e for e in s.events if e["ev"] == "move"][0]
        self.assertEqual(ev["capture"], "p")

    def test_capture_attacker_lifted_first(self):
        s = Sim()
        self._to_capture_position(s)
        s.lift("e4")            # pick up attacker first
        s.lift("d5")            # remove captured pawn
        s.place("d5")
        s.settle()
        self.assertEqual(s.moves(), ["e4d5"])

    def test_capture_not_committed_while_victim_in_air(self):
        s = Sim()
        self._to_capture_position(s)
        s.lift("e4")
        s.lift("d5")
        s.settle()              # attacker not placed yet
        self.assertEqual(s.moves(), [])
        s.place("d5")
        s.settle()
        self.assertEqual(s.moves(), ["e4d5"])


class TestSliding(unittest.TestCase):
    def test_rook_slide_transients(self):
        # Rook a1-a6 dragging across a3..a5 (a2 pawn gone in this position).
        fen = "rnbqkbnr/pppppppp/8/8/8/8/1PPPPPPP/RNBQKBNR w KQkq - 0 1"
        s = Sim(fen)
        s.lift("a1", gap_ms=20)
        s.place("a3", gap_ms=20)   # transient touches while sliding
        s.lift("a3", gap_ms=20)
        s.place("a4", gap_ms=20)
        s.lift("a4", gap_ms=20)
        s.place("a6", gap_ms=20)
        s.settle()
        self.assertEqual(s.moves(), ["a1a6"])


class TestCastling(unittest.TestCase):
    FEN_BOTH = "r3k2r/pppppppp/8/8/8/8/PPPPPPPP/R3K2R w KQkq - 0 1"

    def test_white_kingside_king_first(self):
        s = Sim(self.FEN_BOTH)
        s.lift("e1"); s.place("g1")
        s.settle()                       # must NOT commit as Ke1g1 yet
        self.assertEqual(s.moves(), [])
        s.lift("h1"); s.place("f1")
        s.settle()
        self.assertEqual(s.moves(), ["e1g1"])
        self.assertIn("castle", s.events[-1]["flags"])
        fen = s.tr.fen()
        self.assertIn("R4RK1", fen.split()[0])
        self.assertNotIn("K", fen.split()[2])

    def test_white_queenside(self):
        s = Sim(self.FEN_BOTH)
        s.lift("e1"); s.place("c1")
        s.lift("a1"); s.place("d1")
        s.settle()
        self.assertEqual(s.moves(), ["e1c1"])

    def test_black_kingside_rook_legs_interleaved(self):
        s = Sim("r3k2r/pppppppp/8/8/8/8/PPPPPPPP/R3K2R b KQkq - 0 1")
        s.lift("e8"); s.lift("h8"); s.place("g8"); s.place("f8")
        s.settle()
        self.assertEqual(s.moves(), ["e8g8"])

    def test_plain_king_move_still_works(self):
        s = Sim(self.FEN_BOTH)
        s.lift("e1"); s.place("f1")
        s.settle()
        self.assertEqual(s.moves(), ["e1f1"])


class TestEnPassant(unittest.TestCase):
    def test_en_passant(self):
        # 1. e4 a6 2. e5 d5 -> exd6 e.p.
        s = Sim()
        s.lift("e2"); s.place("e4"); s.settle()
        s.lift("a7"); s.place("a6"); s.settle()
        s.lift("e4"); s.place("e5"); s.settle()
        s.lift("d7"); s.place("d5"); s.settle()
        s.events.clear()
        s.lift("e5"); s.place("d6")
        s.settle()                       # diagonal to empty: wait for victim
        self.assertEqual(s.moves(), [])
        s.lift("d5")                     # remove the captured pawn
        s.settle()
        self.assertEqual(s.moves(), ["e5d6"])
        self.assertIn("en_passant", s.events[-1]["flags"])
        self.assertIsNone(s.tr.board[sq_index("d5")])


class TestPromotion(unittest.TestCase):
    FEN = "8/P7/8/8/8/8/7k/7K w - - 0 1"

    def test_promotion_defaults_to_queen(self):
        s = Sim(self.FEN)
        s.lift("a7"); s.place("a8")
        s.settle()
        self.assertEqual(s.moves(), ["a7a8q"])
        self.assertEqual(s.tr.board[sq_index("a8")], "Q")

    def test_amend_promotion(self):
        s = Sim(self.FEN)
        s.lift("a7"); s.place("a8"); s.settle()
        ev = s.tr.amend_promotion("n")
        self.assertEqual(ev["piece"], "N")
        self.assertEqual(s.tr.board[sq_index("a8")], "N")


class TestUndoAndSync(unittest.TestCase):
    def test_undo_simple_move(self):
        s = Sim()
        s.lift("e2"); s.place("e4"); s.settle()
        ev = s.tr.undo()
        self.assertEqual(ev["ev"], "undo")
        self.assertEqual(s.tr.fen(), START_FEN)

    def test_undo_capture_restores_victim(self):
        s = Sim()
        s.lift("e2"); s.place("e4"); s.settle()
        s.lift("d7"); s.place("d5"); s.settle()
        s.lift("d5"); s.lift("e4"); s.place("d5"); s.settle()
        s.tr.undo()
        self.assertEqual(s.tr.board[sq_index("d5")], "p")
        self.assertEqual(s.tr.board[sq_index("e4")], "P")

    def test_desync_reported_and_force_sync(self):
        s = Sim()
        s.lift("e2")
        s.lift("e7")                     # nonsense: both sides in the air
        s.settle(20000)
        self.assertTrue(any(e["ev"] == "desync" for e in s.events))
        occ = s.tr.occupancy()
        ev = s.tr.force_sync(occ)
        self.assertEqual(ev["ev"], "synced")
        self.assertFalse(s.tr.pending())


class TestHelpers(unittest.TestCase):
    def test_sq_roundtrip(self):
        for i in range(64):
            self.assertEqual(sq_index(sq_name(i)), i)

    def test_is_start_position(self):
        occ = [1 if (s >> 3) in (0, 1, 6, 7) else 0 for s in range(64)]
        self.assertTrue(is_start_position(occ))
        occ[sq_index("e2")] = 0
        self.assertFalse(is_start_position(occ))


if __name__ == "__main__":
    unittest.main()
