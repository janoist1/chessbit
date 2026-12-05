"""Chess move reconstruction from square-occupancy events.

The board hardware only senses *occupancy* (magnet present / absent) per
square.  This module reconstructs chess moves from debounced LIFT/PLACE
event sequences.  It maintains a full piece map (which piece stands where)
starting from a known position, so piece identities are always known --
except for promotions, where the new piece type is physically unknowable
and defaults to a queen (amendable via `amend_promotion`).

Pure Python, no MicroPython dependencies -- unit-testable on CPython.

Square encoding: 0..63, index = rank * 8 + file, rank 0 = rank '1',
file 0 = file 'a'.  So a1=0, h1=7, a8=56, h8=63.

Event flow (driven by the main loop):

    tr = Tracker()
    out = tr.on_event(LIFT, sq, now_ms)   # from the debouncer
    out += tr.tick(now_ms)                # called periodically

Emitted events are dicts with an "ev" key:
    {"ev": "move", "uci": "e2e4", "fen": ..., "capture": None, ...}
    {"ev": "pending", ...}    board differs from last committed position
    {"ev": "desync", ...}     pending state did not resolve within timeout
"""

LIFT = 0
PLACE = 1

FILES = "abcdefgh"

START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"

# How long the board must be quiet (no events) before a matched move
# pattern is committed.  Guards against committing the king leg of a
# castle before the rook has moved, and against transients while a piece
# slides across squares.
COMMIT_DELAY_MS = 300

# After this long in an unmatched pending state, emit a "desync" event so
# the UI / user can intervene.
PENDING_TIMEOUT_MS = 10000


def sq_name(sq):
    return FILES[sq & 7] + str((sq >> 3) + 1)


def sq_index(name):
    return (int(name[1]) - 1) * 8 + FILES.index(name[0])


def _is_white(piece):
    return piece.isupper()


def _color(piece):
    return 'w' if piece.isupper() else 'b'


class Tracker:
    def __init__(self, fen=START_FEN,
                 commit_delay_ms=COMMIT_DELAY_MS,
                 pending_timeout_ms=PENDING_TIMEOUT_MS):
        self.commit_delay_ms = commit_delay_ms
        self.pending_timeout_ms = pending_timeout_ms
        self.reset(fen)

    # ------------------------------------------------------------------
    # Setup / state export
    # ------------------------------------------------------------------

    def reset(self, fen=START_FEN):
        self.board = [None] * 64          # committed piece map
        self.side = 'w'
        self.castling = set()             # subset of "KQkq"
        self.ep_square = None             # en-passant target square index
        self.halfmove = 0
        self.fullmove = 1
        self._load_fen(fen)

        self.phys = self._occ_list()      # mirrored physical occupancy
        self._touched = {}                # sq -> list of LIFT/PLACE since commit
        self._last_event_ms = None
        self._pending_since_ms = None
        self._pending_reported = False
        self._desync_reported = False
        self.history = []                 # committed move records (for undo)

    def _load_fen(self, fen):
        parts = fen.split()
        rows = parts[0].split('/')
        for r in range(8):
            f = 0
            for ch in rows[7 - r]:
                if ch.isdigit():
                    f += int(ch)
                else:
                    self.board[r * 8 + f] = ch
                    f += 1
        self.side = parts[1] if len(parts) > 1 else 'w'
        if len(parts) > 2 and parts[2] != '-':
            self.castling = set(parts[2])
        else:
            self.castling = set()
        if len(parts) > 3 and parts[3] != '-':
            self.ep_square = sq_index(parts[3])
        else:
            self.ep_square = None
        self.halfmove = int(parts[4]) if len(parts) > 4 else 0
        self.fullmove = int(parts[5]) if len(parts) > 5 else 1

    def fen(self):
        rows = []
        for r in range(7, -1, -1):
            row = ""
            empty = 0
            for f in range(8):
                p = self.board[r * 8 + f]
                if p is None:
                    empty += 1
                else:
                    if empty:
                        row += str(empty)
                        empty = 0
                    row += p
            if empty:
                row += str(empty)
            rows.append(row)
        castling = "".join(c for c in "KQkq" if c in self.castling) or "-"
        ep = sq_name(self.ep_square) if self.ep_square is not None else "-"
        return "{} {} {} {} {} {}".format(
            "/".join(rows), self.side, castling, ep,
            self.halfmove, self.fullmove)

    def _occ_list(self):
        return [1 if p else 0 for p in self.board]

    def occupancy(self):
        """Committed occupancy as a list of 64 ints (1 = occupied)."""
        return self._occ_list()

    def pending(self):
        return bool(self._touched)

    # ------------------------------------------------------------------
    # Event input
    # ------------------------------------------------------------------

    def on_event(self, kind, sq, now_ms):
        """Feed one debounced occupancy transition.  Returns emitted events."""
        self.phys[sq] = 1 if kind == PLACE else 0
        self._touched.setdefault(sq, []).append(kind)
        self._last_event_ms = now_ms
        if self._pending_since_ms is None:
            self._pending_since_ms = now_ms
        self._desync_reported = False

        # If every touched square is back to its committed state and no
        # piece is unaccounted for, the player merely adjusted pieces.
        if self._all_settled():
            self._clear_pending()
            return []
        return self.tick(now_ms)

    def tick(self, now_ms):
        """Periodic driver.  Commits matched patterns after the quiet delay,
        reports pending/desync states.  Returns emitted events."""
        out = []
        if not self._touched:
            return out

        quiet = (self._last_event_ms is not None
                 and now_ms - self._last_event_ms >= self.commit_delay_ms)

        match = self._match_pattern()
        if match and (quiet or match.get("urgent")):
            out.append(self._commit(match))
            return out

        if not self._pending_reported and quiet:
            self._pending_reported = True
            out.append({
                "ev": "pending",
                "vacated": [sq_name(s) for s in self._vacated()],
                "filled": [sq_name(s) for s in self._filled()],
            })

        if (not self._desync_reported
                and now_ms - self._pending_since_ms >= self.pending_timeout_ms):
            self._desync_reported = True
            out.append({
                "ev": "desync",
                "vacated": [sq_name(s) for s in self._vacated()],
                "filled": [sq_name(s) for s in self._filled()],
                "hint": "unmatched board change; fix pieces or send 'sync'",
            })
        return out

    # ------------------------------------------------------------------
    # Pattern matching
    # ------------------------------------------------------------------

    def _vacated(self):
        return sorted(s for s in self._touched
                      if self.board[s] is not None and not self.phys[s])

    def _filled(self):
        return sorted(s for s in self._touched
                      if self.board[s] is None and self.phys[s])

    def _all_settled(self):
        return all(self.phys[s] == (1 if self.board[s] else 0)
                   for s in self._touched)

    def _lifted_and_replaced(self):
        """Squares that were occupied before, saw a LIFT, and are occupied
        again now -- capture destinations look like this (captured piece
        out, capturing piece in)."""
        res = []
        for s, kinds in self._touched.items():
            if self.board[s] is not None and self.phys[s] and LIFT in kinds:
                res.append(s)
        return sorted(res)

    def _match_pattern(self):
        """Try to explain the current diff as one complete move.
        Returns a match dict or None."""
        vac = self._vacated()
        fil = self._filled()
        side = self.side

        own_vac = [s for s in vac if _color(self.board[s]) == side]
        opp_vac = [s for s in vac if _color(self.board[s]) != side]

        # --- castling: king + rook both moved ---------------------------
        m = self._match_castle(own_vac, fil)
        if m:
            return m

        # --- en passant: pawn moved diagonally, victim pawn removed -----
        if len(own_vac) == 1 and len(opp_vac) == 1 and len(fil) == 1:
            a, c, b = own_vac[0], opp_vac[0], fil[0]
            if (self.board[a] in 'Pp' and self.board[c] in 'Pp'
                    and b == self.ep_square
                    and (c & 7) == (b & 7) and (c >> 3) == (a >> 3)
                    and abs((a & 7) - (b & 7)) == 1):
                return {"kind": "ep", "frm": a, "to": b, "victim": c}

        # --- capture: own piece vacated, an opponent square was lifted
        #     and re-filled (by the capturing piece) ----------------------
        if len(own_vac) == 1 and not fil and not opp_vac:
            cands = [s for s in self._lifted_and_replaced()
                     if _color(self.board[s]) != side]
            if len(cands) > 1:
                cands = [s for s in cands
                         if self._reachable(own_vac[0], s)]
            if len(cands) == 1:
                return {"kind": "capture", "frm": own_vac[0], "to": cands[0]}
            return None

        # --- simple move -------------------------------------------------
        if len(own_vac) == 1 and len(fil) == 1 and not opp_vac:
            a, b = own_vac[0], fil[0]
            piece = self.board[a].upper()
            # King moving two files can only be a castle: wait for the rook.
            if piece == 'K' and abs((a & 7) - (b & 7)) == 2:
                return None
            # Pawn landing diagonally on an empty square can only be en
            # passant: wait for the victim to be removed.
            if piece == 'P' and (a & 7) != (b & 7):
                return None
            return {"kind": "move", "frm": a, "to": b}

        return None

    def _match_castle(self, own_vac, fil):
        side = self.side
        rank = 0 if side == 'w' else 7
        king, rook = ('K', 'R') if side == 'w' else ('k', 'r')
        specs = [
            ('K' if side == 'w' else 'k',                       # right flag
             [4 + rank * 8, 7 + rank * 8],                      # e1,h1 vacated
             [5 + rank * 8, 6 + rank * 8],                      # f1,g1 filled
             4 + rank * 8, 6 + rank * 8),                       # king from,to
            ('Q' if side == 'w' else 'q',
             [0 + rank * 8, 4 + rank * 8],                      # a1,e1 vacated
             [2 + rank * 8, 3 + rank * 8],                      # c1,d1 filled
             4 + rank * 8, 2 + rank * 8),
        ]
        for flag, need_vac, need_fil, kfrm, kto in specs:
            if (flag in self.castling
                    and sorted(own_vac) == sorted(need_vac)
                    and sorted(fil) == sorted(need_fil)
                    and self.board[kfrm] == king
                    and self.board[need_vac[1] if need_vac[0] == kfrm
                                   else need_vac[0]] == rook):
                return {"kind": "castle", "frm": kfrm, "to": kto,
                        "flag": flag}
        return None

    def _reachable(self, frm, to):
        """Loose geometric reachability for the mover on `frm` -- used only
        to disambiguate, not to enforce legality."""
        piece = self.board[frm]
        if piece is None:
            return False
        p = piece.upper()
        df = (to & 7) - (frm & 7)
        dr = (to >> 3) - (frm >> 3)
        adf, adr = abs(df), abs(dr)
        if p == 'N':
            return (adf, adr) in ((1, 2), (2, 1))
        if p == 'K':
            return max(adf, adr) == 1
        if p == 'P':
            fwd = 1 if _is_white(piece) else -1
            return dr == fwd and adf == 1        # capture geometry only
        if p == 'B' and adf != adr:
            return False
        if p == 'R' and adf and adr:
            return False
        if p == 'Q' and not (adf == adr or adf == 0 or adr == 0):
            return False
        # Sliding pieces: path over committed board must be clear.
        stepf = (df > 0) - (df < 0)
        stepr = (dr > 0) - (dr < 0)
        s = frm
        while True:
            s += stepf + stepr * 8
            if s == to:
                return True
            if self.board[s] is not None:
                return False

    # ------------------------------------------------------------------
    # Committing
    # ------------------------------------------------------------------

    def _commit(self, match):
        frm, to = match["frm"], match["to"]
        piece = self.board[frm]
        kind = match["kind"]
        captured = None
        promo = None
        flags = []

        record = {
            "kind": kind, "frm": frm, "to": to, "piece": piece,
            "captured": None, "victim_sq": None,
            "prev_castling": set(self.castling),
            "prev_ep": self.ep_square,
            "prev_halfmove": self.halfmove,
        }

        if kind == "castle":
            rank = frm >> 3
            if match["flag"] in 'Kk':
                r_frm, r_to = rank * 8 + 7, rank * 8 + 5
            else:
                r_frm, r_to = rank * 8 + 0, rank * 8 + 3
            self.board[to] = piece
            self.board[frm] = None
            self.board[r_to] = self.board[r_frm]
            self.board[r_frm] = None
            record["rook"] = (r_frm, r_to)
            flags.append("castle")
        else:
            if kind == "capture":
                captured = self.board[to]
            elif kind == "ep":
                victim = match["victim"]
                captured = self.board[victim]
                self.board[victim] = None
                record["victim_sq"] = victim
                flags.append("en_passant")
            self.board[to] = piece
            self.board[frm] = None
            record["captured"] = captured
            if kind == "capture":
                record["victim_sq"] = to

            # Promotion: piece type is physically unknown; default queen.
            if piece in 'Pp' and (to >> 3) in (0, 7):
                promo = 'Q' if piece == 'P' else 'q'
                self.board[to] = promo
                record["promo"] = promo
                flags.append("promotion_assumed_queen")

        # Castling rights bookkeeping.
        for s, lost in ((4, 'KQ'), (60, 'kq'), (7, 'K'), (0, 'Q'),
                        (63, 'k'), (56, 'q')):
            if frm == s or to == s:
                self.castling -= set(lost)

        # En-passant target for the *next* move.
        self.ep_square = None
        if piece in 'Pp' and abs((to >> 3) - (frm >> 3)) == 2:
            self.ep_square = (frm + to) >> 1

        # Halfmove clock / fullmove counter.
        if piece in 'Pp' or captured is not None:
            self.halfmove = 0
        else:
            self.halfmove += 1
        if self.side == 'b':
            self.fullmove += 1
        moved_side = self.side
        self.side = 'b' if self.side == 'w' else 'w'

        self.history.append(record)
        self._clear_pending()

        uci = sq_name(frm) + sq_name(to) + (promo.lower() if promo else "")
        legal_geom = kind in ("castle", "ep") or self._geom_ok(record)
        if not legal_geom:
            flags.append("geometry_suspect")
        return {
            "ev": "move",
            "uci": uci,
            "color": moved_side,
            "piece": piece,
            "capture": captured,
            "flags": flags,
            "fen": self.fen(),
        }

    def _geom_ok(self, record):
        """Post-hoc geometry sanity flag (board already updated, so test on
        a reverted copy is overkill; approximate with piece pattern only)."""
        frm, to, piece = record["frm"], record["to"], record["piece"]
        p = piece.upper()
        df = (to & 7) - (frm & 7)
        dr = (to >> 3) - (frm >> 3)
        adf, adr = abs(df), abs(dr)
        if p == 'N':
            return (adf, adr) in ((1, 2), (2, 1))
        if p == 'K':
            return max(adf, adr) == 1
        if p == 'P':
            fwd = 1 if _is_white(piece) else -1
            if record["captured"] is not None:
                return dr == fwd and adf == 1
            return df == 0 and (dr == fwd or
                                (dr == 2 * fwd and (frm >> 3) in (1, 6)))
        if p == 'B':
            return adf == adr and adf > 0
        if p == 'R':
            return (adf == 0) != (adr == 0)
        if p == 'Q':
            return adf == adr or adf == 0 or adr == 0
        return True

    def _clear_pending(self):
        self._touched = {}
        self._pending_since_ms = None
        self._pending_reported = False
        self._desync_reported = False

    # ------------------------------------------------------------------
    # Corrections
    # ------------------------------------------------------------------

    def amend_promotion(self, piece_char):
        """Fix the piece type of the last move if it was a promotion.
        `piece_char` in 'qrbn'.  Returns an event dict or None."""
        if not self.history or "promo" not in self.history[-1]:
            return None
        rec = self.history[-1]
        new = piece_char.upper() if rec["piece"] == 'P' else piece_char.lower()
        self.board[rec["to"]] = new
        rec["promo"] = new
        return {"ev": "promotion_amended",
                "square": sq_name(rec["to"]), "piece": new,
                "fen": self.fen()}

    def undo(self):
        """Revert the last committed move (for physical takebacks).
        Returns an event dict or None."""
        if not self.history:
            return None
        rec = self.history.pop()
        frm, to = rec["frm"], rec["to"]
        self.board[frm] = rec["piece"]
        self.board[to] = None
        if rec["kind"] == "castle":
            r_frm, r_to = rec["rook"]
            self.board[r_frm] = self.board[r_to]
            self.board[r_to] = None
        elif rec["captured"] is not None:
            self.board[rec["victim_sq"]] = rec["captured"]
        self.castling = rec["prev_castling"]
        self.ep_square = rec["prev_ep"]
        self.halfmove = rec["prev_halfmove"]
        if self.side == 'w':
            self.fullmove -= 1
        self.side = 'b' if self.side == 'w' else 'w'
        self.phys = self._occ_list()
        self._clear_pending()
        return {"ev": "undo", "fen": self.fen()}

    def force_sync(self, occ):
        """Adopt the given physical occupancy as truth.  Pieces on squares
        whose occupancy matches the committed map keep their identity;
        anything else becomes unknown ('?').  Returns an event dict."""
        unknown = []
        for s in range(64):
            have = 1 if self.board[s] else 0
            if occ[s] and not have:
                self.board[s] = '?'
                unknown.append(sq_name(s))
            elif not occ[s] and have:
                self.board[s] = None
        self.phys = list(occ)
        self._clear_pending()
        return {"ev": "synced", "unknown": unknown}


def is_start_position(occ):
    """True if the occupancy bitmap matches the standard initial setup
    (ranks 1,2,7,8 fully occupied, ranks 3-6 empty)."""
    for s in range(64):
        expect = 1 if (s >> 3) in (0, 1, 6, 7) else 0
        if occ[s] != expect:
            return False
    return True
