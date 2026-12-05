"""Raw chain bits -> debounced per-square occupancy.

Pure Python (no MicroPython dependencies) so it is unit-testable on CPython.

The shift-register chain delivers one bit per square, packed into bytes by
the SPI read:

- byte k of the buffer comes from the k-th 74HC165 counted from the ESP32
  (the ESP32's MISO is wired to strip #1's serial output),
- within a byte, bit 7 (MSB, clocked out first) is the register's D7 input
  and bit 0 is D0.

On the reference strip PCB (chessbit strip v1), sensors S1..S8 connect to
D7..D0 -- the first bit clocked out (byte bit 7 = D7) is sensor S1 at the
J1/CTRL end, and register input D0 is the far-end sensor S8.  With strips
mounted J1-toward-the-a-file this means `bit0_is_file_h=True`.  How the
chain maps to actual board squares depends on mounting; `build_square_map`
covers the usual variants with three flags.
"""

SENSOR_BIT = 0x80
NODE_MARKER = 0x01
FROZEN_BYTE = 0xFF


def expected_node_bytes(hw_rev):
    """Return the raw (empty, magnet) bytes for the selected node revision."""
    marker = NODE_MARKER if hw_rev == 2 else 0
    return SENSOR_BIT | marker, marker


def has_node_marker(byte):
    """A v2 node must clock out its high D0. An all-high byte is stuck."""
    return byte != FROZEN_BYTE and bool(byte & NODE_MARKER)


def count_live_nodes(buf):
    """Count v2 replies; a missing reply does not move later nodes."""
    return sum(1 for byte in buf if has_node_marker(byte))


def node_status(byte, hw_rev):
    """Interpret a raw per-square node byte for diagnostics."""
    if byte == FROZEN_BYTE:
        return "frozen"
    if hw_rev == 2 and not has_node_marker(byte):
        return "dead"
    return "idle" if byte & SENSOR_BIT else "piece"


def build_square_map(n_strips=8,
                     strips_from_rank8=False,
                     bit0_is_file_h=False,
                     serpentine=False):
    """Return a list: chain bit position (0 = first bit clocked out, i.e.
    byte 0 bit 7) -> square index (rank*8+file, a1=0), or None for unused
    bits.

    strips_from_rank8: strip #1 (nearest the ESP32) lies under rank 8
        instead of rank 1.
    bit0_is_file_h: sensor D0 of a strip is on the 'h' side instead of 'a'.
    serpentine: every second strip is mounted rotated 180 degrees (chain
        snakes back and forth), which flips its file order.
    """
    mapping = [None] * (n_strips * 8)
    for strip in range(n_strips):
        rank = (n_strips - 1 - strip) if strips_from_rank8 else strip
        for d in range(8):                      # register input D0..D7
            f = (7 - d) if bit0_is_file_h else d
            if serpentine and (strip & 1):
                f = 7 - f
            # First bit clocked out of a register is D7 (bit position 0 of
            # that byte's stream); D0 comes last.
            chain_pos = strip * 8 + (7 - d)
            mapping[chain_pos] = rank * 8 + f
    return mapping


def build_node_map(rows=8, cols=8, serpentine=True,
                   rows_from_rank8=False, first_col_is_file_h=False):
    """Mapping for chains of per-square 'chessbit node' modules: one byte
    per node, sensor on register input D7, so only the FIRST bit of each
    byte (byte bit 7) carries data.  Node 0 is the module wired to the
    master; the chain then snakes across the board.

    serpentine: every second row is wired in reverse file order (the
        natural layout when the chain snakes back and forth).
    rows_from_rank8: node 0's row is rank 8 instead of rank 1.
    first_col_is_file_h: node 0 sits on the h-file side of its row.
    Returns a chain-bit-position -> square map sized rows*cols*8, usable
    with unpack_bits() exactly like the strip mapping.
    """
    mapping = [None] * (rows * cols * 8)
    for idx in range(rows * cols):
        r, col = idx // cols, idx % cols
        if serpentine and (r & 1):
            col = cols - 1 - col
        rank = (rows - 1 - r) if rows_from_rank8 else r
        f = (cols - 1 - col) if first_col_is_file_h else col
        mapping[idx * 8] = rank * 8 + f     # D7 is clocked out first
    return mapping


def unpack_bits(buf, invert=True):
    """Expand SPI bytes into a flat list of bits in chain order (first bit
    clocked out first).  Hall switches are active-low (output low when a
    magnet is present), so `invert=True` yields 1 = piece present."""
    bits = []
    for byte in buf:
        if invert:
            byte ^= 0xFF
        for i in range(7, -1, -1):
            bits.append((byte >> i) & 1)
    return bits


def decode_occupancy(buf, square_map, invert=True, marker_nodes=False):
    """Map sensor bits to squares. A v2 square without a reply is unknown."""
    bits = unpack_bits(buf, invert=invert)
    occupancy = [0] * 64
    for pos, square in enumerate(square_map):
        if square is not None:
            if marker_nodes and not has_node_marker(buf[pos // 8]):
                occupancy[square] = None
            else:
                occupancy[square] = bits[pos]
    return occupancy


class Debouncer:
    """Timestamp-based debouncing: a square's reported state flips only
    after the raw reading has disagreed with it continuously for
    `debounce_ms`.  Timestamps absorb scan-loop jitter (e.g. MicroPython
    GC pauses), which sample-count debouncing does not."""

    def __init__(self, n_squares=64, debounce_ms=125, initial=None):
        self.n = n_squares
        self.debounce_ms = debounce_ms
        self.state = list(initial) if initial else [0] * n_squares
        self._since = [None] * n_squares   # when the disagreement started

    def feed(self, raw, now_ms):
        """`raw`: list of 0/1 samples or None for unknown squares. Returns
        (square, new_state) transitions that just became stable."""
        changes = []
        for s in range(self.n):
            if raw[s] is None or raw[s] == self.state[s]:
                self._since[s] = None
            elif self._since[s] is None:
                self._since[s] = now_ms
            elif now_ms - self._since[s] >= self.debounce_ms:
                self.state[s] = raw[s]
                self._since[s] = None
                changes.append((s, raw[s]))
        return changes


def render_ascii(occ, board=None):
    """Debug view: 8x8 grid, rank 8 on top.  With a piece map, shows piece
    letters; otherwise '#' for occupied."""
    lines = []
    for r in range(7, -1, -1):
        cells = []
        for f in range(8):
            s = r * 8 + f
            if board is not None and board[s]:
                cells.append(board[s])
            elif occ[s]:
                cells.append('#')
            else:
                cells.append('.')
        lines.append("{} {}".format(r + 1, " ".join(cells)))
    lines.append("  a b c d e f g h")
    return "\n".join(lines)
