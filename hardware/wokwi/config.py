# chessbit firmware configuration -- edit to match your wiring and mounting.

# --- Shift register chain ------------------------------------------------

# "node":  one chessbit node module per square, chained with soldered
#          wires (the default build -- any board size, one PCB design).
# "strip": 8-square chessbit strip PCBs, one per rank.
CHAIN_MODE = "node"

# node mode: board dimensions in modules (rows x cols); the chain snakes
# row by row starting at the module wired to the ESP32.
NODE_ROWS = 8
NODE_COLS = 8
NODE_SERPENTINE = True      # every 2nd row wired in reverse file order
NODES_FROM_RANK8 = False    # node #1's row is rank 8 instead of rank 1
NODE_FIRST_IS_FILE_H = False  # node #1 sits on the h-file side of its row

# strip mode: number of 8-square strips in the chain.
NUM_STRIPS = 8

# ESP32 pins (defaults fit an ESP32-DevKitC / WROOM-32 using VSPI).
# Strip cable pinout: 1=3V3 2=GND 3=CLK 4=GND 5=LOAD 6=DATA.
PIN_SCK = 18        # -> CLK on every strip (74HC165 CP);   100R series (R4/R5)
PIN_MISO = 19       # <- DATA from strip #1 J1 (74HC165 Q7)
PIN_MOSI = 23       # unused by the chain, must still be assigned for HW SPI
PIN_LOAD = 5        # -> LOAD on every strip (74HC165 /PL); 100R series (R4/R5)

# SPI mode 2 (polarity=1, phase=0) reads the pre-loaded Q7 bit before the
# first shift edge -- the contract-clean setting for the 74HC165.  If a
# one-bit rotation is ever observed, the documented fallback is mode 0
# (polarity=0, phase=0) at <= 2 MHz.
SPI_BAUD = 1_000_000    # never above 4 MHz on multi-meter cabling
SPI_POLARITY = 1
SPI_PHASE = 0

# Set True to fall back to machine.SoftSPI (any pins, slower).
USE_SOFT_SPI = False

# Hall switches are active-low: output low = magnet present. Keep True.
INVERT_BITS = True

# --- Square mapping (see lib/board_state.build_square_map) ----------------

# Defaults match the chessbit strip v1 PCB mounted with the J1 "CTRL"
# connector on the a-file side and strip #1 under rank 1: the strip wires
# sensor S1 (J1 end) to D7, so D0 is the h-file sensor.
STRIPS_FROM_RANK8 = False   # True: strip #1 (closest to ESP32) is under rank 8
BIT0_IS_FILE_H = True       # register input D0 sits on the h-file side
SERPENTINE = False          # every 2nd strip mounted rotated 180 degrees

# --- Scanning / debouncing -------------------------------------------------

SCAN_HZ = 50                # chain read frequency
DEBOUNCE_MS = 125           # a change must persist this long to be accepted
                            # (DRV5032FA adds up to ~75 ms sampling latency)

# --- Move tracking ---------------------------------------------------------

COMMIT_DELAY_MS = 300       # quiet time before a matched move is committed
PENDING_TIMEOUT_MS = 10000  # unmatched diff -> desync warning after this long
AUTO_NEWGAME = True         # occupancy == start setup -> reset the game

# --- Output ---------------------------------------------------------------

VERBOSE_EVENTS = False      # also emit raw lift/place events as JSON
