"""chessbit -- ESP32 MicroPython firmware entry point.

Scans the 74HC165 hall-sensor chain, debounces, tracks the game and emits
JSON-line events on the USB serial console.  Accepts one-line text commands
on the same console:

    fen              print current FEN
    board            print ASCII board
    raw              print one raw occupancy frame (for mapping setup)
    undo             revert last committed move (after restoring pieces)
    sync             adopt current physical occupancy as truth
    reset            reset game to the standard initial position
    promote <qrbn>   amend the piece type of the last promotion
"""

import json
import select
import sys
import time

import config
from lib import board_state, tracker
from lib.boardlink import ShiftChain


def emit(obj):
    print(json.dumps(obj))


def main():
    marker_nodes = config.CHAIN_MODE == "node" and getattr(config, "NODE_HW_REV", 1) == 2
    if config.CHAIN_MODE == "node":
        n_bytes = config.NODE_ROWS * config.NODE_COLS
        sq_map = board_state.build_node_map(
            rows=config.NODE_ROWS, cols=config.NODE_COLS,
            serpentine=config.NODE_SERPENTINE,
            rows_from_rank8=config.NODES_FROM_RANK8,
            first_col_is_file_h=config.NODE_FIRST_IS_FILE_H)
    else:
        n_bytes = config.NUM_STRIPS
        sq_map = board_state.build_square_map(
            n_strips=config.NUM_STRIPS,
            strips_from_rank8=config.STRIPS_FROM_RANK8,
            bit0_is_file_h=config.BIT0_IS_FILE_H,
            serpentine=config.SERPENTINE)

    chain = ShiftChain(
        n_bytes=n_bytes,
        sck=config.PIN_SCK, miso=config.PIN_MISO,
        mosi=config.PIN_MOSI, load=config.PIN_LOAD,
        baud=config.SPI_BAUD, polarity=config.SPI_POLARITY,
        phase=config.SPI_PHASE, soft=config.USE_SOFT_SPI)

    tr = tracker.Tracker(
        commit_delay_ms=config.COMMIT_DELAY_MS,
        pending_timeout_ms=config.PENDING_TIMEOUT_MS)

    def decode(raw):
        return board_state.decode_occupancy(raw, sq_map, config.INVERT_BITS,
                                            marker_nodes=marker_nodes)

    last_health = None

    def report_chain(raw):
        nonlocal last_health
        live = board_state.count_live_nodes(raw)
        frozen = sum(1 for byte in raw if byte == board_state.FROZEN_BYTE)
        health = (live, frozen)
        if health != last_health:
            emit({"ev": "chain", "live_nodes": live,
                  "dead_or_missing_nodes": n_bytes - live - frozen,
                  "not_shifting_nodes": frozen})
            last_health = health

    # Start debounced state from what is physically on the board.
    raw = chain.read_raw()
    first = [0 if state is None else state for state in decode(raw)]
    deb = board_state.Debouncer(64, config.DEBOUNCE_MS, initial=first)
    if not tracker.is_start_position(first):
        emit({"ev": "boot", "warning": "board is not in the start position",
              "occupied": sum(first)})
        tr.force_sync(first)
    else:
        emit({"ev": "boot", "occupied": sum(first)})
    if marker_nodes:
        report_chain(raw)

    poller = select.poll()
    poller.register(sys.stdin, select.POLLIN)
    period_ms = 1000 // config.SCAN_HZ
    was_start = tracker.is_start_position(first)

    while True:
        t0 = time.ticks_ms()

        raw = chain.read_raw()
        if marker_nodes:
            report_chain(raw)
        occ = decode(raw)
        for sq, state in deb.feed(occ, time.ticks_ms()):
            kind = tracker.PLACE if state else tracker.LIFT
            if config.VERBOSE_EVENTS:
                emit({"ev": "place" if state else "lift",
                      "sq": tracker.sq_name(sq)})
            for e in tr.on_event(kind, sq, time.ticks_ms()):
                emit(e)
        for e in tr.tick(time.ticks_ms()):
            emit(e)

        # Auto new-game: full start setup appears after it wasn't there.
        if config.AUTO_NEWGAME:
            is_start = tracker.is_start_position(deb.state)
            if is_start and not was_start and tr.history:
                tr.reset()
                emit({"ev": "newgame", "fen": tr.fen()})
            was_start = is_start

        # Console commands (non-blocking).
        if poller.poll(0):
            handle_command(sys.stdin.readline().strip(), tr, deb)

        dt = time.ticks_diff(time.ticks_ms(), t0)
        if dt < period_ms:
            time.sleep_ms(period_ms - dt)


def handle_command(line, tr, deb):
    if not line:
        return
    parts = line.split()
    cmd = parts[0].lower()
    if cmd == "fen":
        emit({"ev": "fen", "fen": tr.fen()})
    elif cmd == "board":
        print(board_state.render_ascii(tr.occupancy(), tr.board))
    elif cmd == "raw":
        print(board_state.render_ascii(deb.state))
    elif cmd == "undo":
        emit(tr.undo() or {"ev": "error", "msg": "nothing to undo"})
    elif cmd == "sync":
        emit(tr.force_sync(deb.state))
    elif cmd == "reset":
        tr.reset()
        emit({"ev": "newgame", "fen": tr.fen()})
    elif cmd == "promote" and len(parts) == 2 and parts[1] in "qrbn":
        emit(tr.amend_promotion(parts[1])
             or {"ev": "error", "msg": "last move was not a promotion"})
    else:
        emit({"ev": "error", "msg": "unknown command: " + line})


main()
