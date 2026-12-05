"""Host-side stand-in for MicroPython's `machine` module.

It lets firmware/lib/boardlink.py run unchanged on CPython by modelling the
74HC165 sensor chain the way the silicon actually behaves:

  * a rising edge on the LOAD (/PL) pin latches every register's parallel
    D-inputs into the shift stage,
  * each SPI clock then shifts the whole chain out MSB-first -- the D7 input
    of the register nearest the ESP32 leaves first, exactly matching
    board_state.build_node_map()/build_square_map() bit-position 0.

This exercises the REAL read path (ShiftChain.read_raw: latch pulse +
spi.readinto) that tools/simulate.py bypasses.

Scope: the mock is purely LOGICAL.  It reproduces bit order and the chain
topology, so it catches wiring/bit-order/off-by-one and missing-latch bugs.
It does NOT model analog timing: SPI mode (polarity/phase) and baud rate
change nothing here.  Those margins are covered by the ngspice
signal-integrity sim (hardware/sim/) and hardware/DECISIONS.md.

Install it from a test with:

    import fake_machine, sys
    sys.modules["machine"] = fake_machine
    fake_machine.reset()
"""


class HC165Chain:
    """A chain of 74HC165 parallel-in / serial-out registers.

    `n_bits` is the total number of parallel inputs across the chain
    (registers * 8).  Chain-bit position 0 is the first bit clocked out,
    i.e. the D7 input of the register wired to the ESP32 -- the same index
    space board_state's square maps use.
    """

    def __init__(self, n_bits):
        self.n_bits = n_bits
        self.parallel = [0] * n_bits   # live wire level at each D-input
        self.latched = None            # snapshot taken on the LOAD edge
        self.latch_count = 0

    def load_occupancy(self, occ, sq_map, marker_nodes=False):
        """Drive the parallel inputs from a 64-square occupancy list, exactly
        as the hall switches + grounded inputs present them to the register:

            unused / grounded D-input  -> 0
            D0 on a v2 node            -> 1
            sensor, magnet present     -> 0   (DRV5032 is active-low)
            sensor, no magnet          -> 1
        """
        assert len(sq_map) == self.n_bits, "sq_map size != chain width"
        self.parallel = [
            0 if sq is None else (0 if occ[sq] else 1) for sq in sq_map
        ]
        if marker_nodes:
            for pos in range(7, self.n_bits, 8):
                self.parallel[pos] = 1

    def latch(self):
        """Capture the parallel inputs -- the 74HC165 /PL rising edge."""
        self.latched = list(self.parallel)
        self.latch_count += 1

    def shift_out(self, n):
        """Return the next `n` serial bits.  Positions past the end of the
        chain read 0 -- the DS input of the last register is tied low
        (the 100k pulldown / GND), so an over-long read shifts in zeros."""
        if self.latched is None:
            # No LOAD pulse happened: the register outputs whatever was last
            # shifted in, i.e. zeros here.  Surfacing this as all-zeros makes
            # a firmware path that forgets to pulse LOAD fail loudly.
            return [0] * n
        return [self.latched[i] if i < self.n_bits else 0 for i in range(n)]


class _Bus:
    """Shared virtual wiring: the one chain the LOAD Pin and the SPI act on."""

    def __init__(self):
        self.chain = None
        self.load_id = None


_BUS = _Bus()


def reset():
    """Clear the virtual board between tests."""
    _BUS.chain = None
    _BUS.load_id = None


def install_chain(chain, load_id):
    """Wire `chain` onto the bus and mark which Pin id is LOAD (/PL)."""
    _BUS.chain = chain
    _BUS.load_id = load_id


class Pin:
    IN = 0
    OUT = 1
    PULL_UP = 1
    PULL_DOWN = 2

    def __init__(self, id, mode=-1, pull=-1, value=None):
        self.id = id
        self._v = 1 if value else 0

    def value(self, v=None):
        if v is None:
            return self._v
        prev, self._v = self._v, (1 if v else 0)
        # Rising edge on the LOAD line latches the chain (74HC165 /PL).
        if (_BUS.chain is not None and self.id == _BUS.load_id
                and prev == 0 and self._v == 1):
            _BUS.chain.latch()

    def on(self):
        self.value(1)

    def off(self):
        self.value(0)


class SPI:
    """Just enough of machine.SPI for ShiftChain: construction + readinto."""

    MSB = 0
    LSB = 1

    def __init__(self, id=None, baudrate=1_000_000, polarity=0, phase=0,
                 bits=8, firstbit=0, sck=None, mosi=None, miso=None):
        self.baudrate = baudrate
        self.polarity = polarity
        self.phase = phase

    def readinto(self, buf, write=0x00):
        """Clock len(buf)*8 bits out of the chain, MSB-first per byte."""
        if _BUS.chain is None:
            raise RuntimeError("no HC165Chain installed on the bus")
        bits = _BUS.chain.shift_out(len(buf) * 8)
        for k in range(len(buf)):
            byte = 0
            for j in range(8):
                if bits[k * 8 + j]:
                    byte |= 1 << (7 - j)
            buf[k] = byte

    def deinit(self):
        pass


class SoftSPI(SPI):
    pass
