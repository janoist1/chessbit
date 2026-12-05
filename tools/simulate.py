#!/usr/bin/env python3
"""End-to-end simulator for the chessbit pipeline -- no hardware required.

Given a list of chess moves, this drives the REAL firmware logic through the
whole chain the physical board would produce:

    moves -> per-piece magnet occupancy (with realistic lift/place ordering
    for captures, castling and en passant)
          -> hall-sensor bits (active-low)
          -> 74HC165 chain bytes (packed exactly as the shift registers do)
          -> SPI readback (unpack_bits)
          -> square mapping (build_node_map / build_square_map)
          -> timestamp debounce (Debouncer)
          -> move reconstruction (Tracker)
          -> JSON event stream (as printed on the device's serial console)

It then asserts the reconstructed move list equals the input -- a full
round-trip self-check of the electronics encoding and the move logic.
The physical SPI transfer and the analog magnetics are the only parts not
modelled (the magnet field margins are covered analytically in
hardware/DECISIONS.md).

Runs on CPython:  python3 tools/simulate.py [--game ruy|promo] [--mode node|strip]
                  python3 tools/simulate.py --moves "e2e4 e7e5 g1f3"
                  python3 tools/simulate.py --json      # machine-readable stream
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "firmware"))

import config
from lib import board_state, tracker
from lib.tracker import LIFT, PLACE, sq_index, sq_name

SCAN_DT_MS = 1000 // config.SCAN_HZ
MICRO_GAP_MS = max(config.DEBOUNCE_MS + 30, 150)   # per lift/place transition
MOVE_QUIET_MS = config.COMMIT_DELAY_MS + 250       # settle before next move

BACK_RANK = "RNBQKBNR"

# A Ruy Lopez fragment exercising a plain move, a knight move, a castle
# (O-O), a pawn capture and an en-passant capture.
GAME_RUY = "e2e4 e7e5 g1f3 b8c6 f1c4 f8c5 e1g1 g8f6 d2d4 e5d4 e4e5 d7d5 e5d6"

# An endgame position one move from promotion; the move promotes to a
# queen (the tracker's default) -- shows the promotion flag end to end.
FEN_PROMO = "4k3/P7/8/8/8/8/8/4K3 w - - 0 1"
GAME_PROMO = "a7a8q"


def start_board(fen=None):
    if fen:
        # reuse the tracker's tested FEN parser for the seed position
        return list(tracker.Tracker(fen).board)
    b = [None] * 64
    for f in range(8):
        b[f] = BACK_RANK[f]
        b[8 + f] = "P"
        b[48 + f] = "p"
        b[56 + f] = BACK_RANK[f].lower()
    return b


def occ_of(board):
    return [1 if p else 0 for p in board]


def move_events(board, uci, capture_order="attacker"):
    """Apply `uci` to `board` (mutating it) and return the ordered list of
    physical (kind, square) transitions a player would produce."""
    frm, to = sq_index(uci[0:2]), sq_index(uci[2:4])
    piece = board[frm]
    if piece is None:
        raise ValueError("no piece on {} for move {}".format(uci[0:2], uci))
    df = (to & 7) - (frm & 7)

    # castling: king moves two files, rook jumps beside it
    if piece in "Kk" and abs(df) == 2:
        rank = frm >> 3
        rfrm, rto = ((rank * 8 + 7, rank * 8 + 5) if df > 0
                     else (rank * 8 + 0, rank * 8 + 3))
        board[to], board[frm] = piece, None
        board[rto], board[rfrm] = board[rfrm], None
        return [("L", frm), ("L", rfrm), ("P", rto), ("P", to)]

    # en passant: pawn moves diagonally onto an empty square
    if piece in "Pp" and (frm & 7) != (to & 7) and board[to] is None:
        victim = to - 8 if piece == "P" else to + 8
        board[to], board[frm], board[victim] = piece, None, None
        return [("L", frm), ("L", victim), ("P", to)]

    # ordinary capture
    if board[to] is not None:
        ev = ([("L", to), ("L", frm), ("P", to)] if capture_order == "victim"
              else [("L", frm), ("L", to), ("P", to)])
        board[to], board[frm] = piece, None
    else:
        ev = [("L", frm), ("P", to)]
        board[to], board[frm] = piece, None

    # promotion: occupancy is identical to a plain move; only the piece
    # identity changes (the tracker assumes a queen anyway)
    if len(uci) >= 5:
        board[to] = uci[4].upper() if piece == "P" else uci[4].lower()
    return ev


def build_chain(mode):
    """Return (square_map, n_bytes) for the configured chain topology."""
    if mode == "strip":
        m = board_state.build_square_map(
            n_strips=config.NUM_STRIPS,
            strips_from_rank8=config.STRIPS_FROM_RANK8,
            bit0_is_file_h=config.BIT0_IS_FILE_H,
            serpentine=config.SERPENTINE)
        return m, config.NUM_STRIPS
    m = board_state.build_node_map(
        rows=config.NODE_ROWS, cols=config.NODE_COLS,
        serpentine=config.NODE_SERPENTINE,
        rows_from_rank8=config.NODES_FROM_RANK8,
        first_col_is_file_h=config.NODE_FIRST_IS_FILE_H)
    return m, config.NODE_ROWS * config.NODE_COLS


def pack_chain(occ, square_map, n_bytes, marker_nodes=False):
    """Encode occupancy the way the hall sensors + 74HC165 chain do:
    active-low sensor lines, MSB (D7) clocked out first. V2 nodes have
    D0 high and the other unused inputs grounded."""
    buf = bytearray(n_bytes)
    if marker_nodes:
        for i in range(n_bytes):
            buf[i] = board_state.NODE_MARKER
    for pos, sq in enumerate(square_map):
        if sq is None:
            raw = 0                      # grounded unused input
        else:
            raw = 0 if occ[sq] else 1    # active low: present -> line low
        if raw:
            buf[pos >> 3] |= 1 << (7 - (pos & 7))
    return buf


def read_back(buf, square_map, marker_nodes=False):
    """The firmware read path: unpack the SPI bytes and map to squares."""
    return board_state.decode_occupancy(buf, square_map, config.INVERT_BITS,
                                        marker_nodes=marker_nodes)


def simulate(moves, mode="node", capture_order="attacker", emit=None,
             start_fen=None):
    square_map, n_bytes = build_chain(mode)
    marker_nodes = mode == "node" and config.NODE_HW_REV == 2

    # Build the physical transition timeline from the move list.
    sim_board = start_board(start_fen)
    initial_occ = occ_of(sim_board)
    timeline = []          # (time_ms, square, new_state)
    t = MICRO_GAP_MS
    for uci in moves:
        for kind, sq in move_events(sim_board, uci, capture_order):
            timeline.append((t, sq, 1 if kind == "P" else 0))
            t += MICRO_GAP_MS
        t += MOVE_QUIET_MS
    end_ms = t + MOVE_QUIET_MS

    # Run main.py's scan loop against the synthetic frames.
    deb = board_state.Debouncer(64, config.DEBOUNCE_MS, initial=initial_occ)
    tr = tracker.Tracker(fen=start_fen or tracker.START_FEN,
                         commit_delay_ms=config.COMMIT_DELAY_MS,
                         pending_timeout_ms=config.PENDING_TIMEOUT_MS)
    occ = list(initial_occ)
    events, ti = [], 0
    now = 0
    while now <= end_ms:
        while ti < len(timeline) and timeline[ti][0] <= now:
            _, sq, st = timeline[ti]
            occ[sq] = st
            ti += 1
        raw = pack_chain(occ, square_map, n_bytes, marker_nodes=marker_nodes)
        frame = read_back(raw, square_map, marker_nodes=marker_nodes)
        assert frame == occ, "chain encode/decode mismatch at t={}".format(now)
        for sq, state in deb.feed(frame, now):
            for e in tr.on_event(PLACE if state else LIFT, sq, now):
                events.append(e)
                if emit:
                    emit(e)
        for e in tr.tick(now):
            events.append(e)
            if emit:
                emit(e)
        now += SCAN_DT_MS

    return tr, events, square_map


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--game", choices=["ruy", "promo"], default="ruy")
    ap.add_argument("--moves", help="space-separated UCI moves (overrides --game)")
    ap.add_argument("--fen", help="start position (default: standard opening)")
    ap.add_argument("--mode", choices=["node", "strip"], default=config.CHAIN_MODE)
    ap.add_argument("--capture-order", choices=["attacker", "victim"],
                    default="attacker", help="which piece is lifted first")
    ap.add_argument("--json", action="store_true",
                    help="stream raw JSON events (as the device prints them)")
    args = ap.parse_args()

    start_fen = args.fen
    if args.moves:
        moves = args.moves.split()
    elif args.game == "promo":
        moves = GAME_PROMO.split()
        start_fen = start_fen or FEN_PROMO
    else:
        moves = GAME_RUY.split()

    emit = (lambda e: print(json.dumps(e))) if args.json else None
    tr, events, square_map = simulate(moves, args.mode, args.capture_order,
                                      emit, start_fen)

    got = [e["uci"] for e in events if e["ev"] == "move"]

    if not args.json:
        print("chessbit simulator -- mode: {}, {} moves, "
              "{}x{} squares mapped\n".format(
                  args.mode, len(moves),
                  config.NODE_ROWS if args.mode == "node" else 8,
                  config.NODE_COLS if args.mode == "node" else 8))
        for e in events:
            if e["ev"] == "move":
                flags = (" [" + ",".join(e["flags"]) + "]") if e.get("flags") else ""
                cap = " x{}".format(e["capture"]) if e.get("capture") else ""
                print("  {:5s} {}{}{}".format(e["color"], e["uci"], cap, flags))
        print("\n" + board_state.render_ascii(tr.occupancy(), tr.board))
        print("\nFEN: " + tr.fen())

    # Round-trip self-check: reconstructed moves must equal the input
    # (promotion suffix defaults to queen, so compare on from/to squares).
    exp = [m[:4] for m in moves]
    rec = [m[:4] for m in got]
    if exp == rec:
        print("\nOK: {} moves reconstructed exactly through the full "
              "encode/decode pipeline.".format(len(rec)))
        return 0
    print("\nFAIL: reconstruction mismatch", file=sys.stderr)
    print("  expected:", " ".join(exp), file=sys.stderr)
    print("  got:     ", " ".join(rec), file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
