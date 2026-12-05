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
NODES_FROM_RANK8 = True     # node #1's row is rank 8 instead of rank 1
NODE_FIRST_IS_FILE_H = False  # node #1 sits on the h-file side of its row

# 1: D0 grounded. Empty/magnet bytes are 0x80/0x00.
# 2: D0 tied to 3V3. Empty/magnet bytes are 0x81/0x01.
# Select the revision for the whole node chain. Strip mode ignores this.
NODE_HW_REV = 1

# Physical count for the v1 bench. Its 0x00 magnet byte is also the tail
# from R1 pulling DS low, so v1 can only estimate length with magnets off
# when this is None. In v2, the tools and firmware count replies with
# bit 0 set (excluding 0xFF, a stuck read).
NODES_WIRED = 32

# strip mode: number of 8-square strips in the chain.
NUM_STRIPS = 8

# --- Dev board profile -----------------------------------------------------

# Which dev board the chain is wired to.  The pin numbers come from the
# table below -- add an entry for a new board instead of editing the pins
# by hand, so swapping hardware stays a one-line change.
BOARD = "ttgo-t7-v14"

BOARDS = {
    # LilyGO TTGO T7 v1.4 Mini32.  Two traps on this board: GPIO18 is
    # LED_BUILTIN (the LED would load the clock) and GPIO5 is a strapping
    # pin that must be high at boot -- so CLK and LOAD move to 22 and 21.
    # Measured on the bench: the built-in LED is on GPIO19, so MISO moved
    # to 25 -- otherwise the LED hangs on the data line and flickers with
    # every SPI frame.  Freed up, GPIO19 now drives the LED deliberately.
    "ttgo-t7-v14": {"sck": 22, "miso": 25, "mosi": 23, "load": 21,
                    "led": 19, "led_active_low": False},
    # ESP32-DevKitC / WROOM-32: the native VSPI pins are all free.
    "esp32-devkitc": {"sck": 18, "miso": 19, "mosi": 23, "load": 5,
                      "led": None, "led_active_low": False},
}

# Any free GPIO works on either board: the ESP32 routes hardware SPI
# through the GPIO matrix, and at 1 MHz the non-IOMUX path costs nothing.
# Avoid GPIO34-39 for CLK/LOAD (input-only) and GPIO1/3 (USB-serial).
# Strip cable pinout: 1=3V3 2=GND 3=CLK 4=GND 5=LOAD 6=DATA.
_pins = BOARDS[BOARD]
PIN_SCK = _pins["sck"]      # -> CLK  on every node (74HC165 CP);  100R series
PIN_MISO = _pins["miso"]    # <- DATA from node #1 J1 (74HC165 Q7)
PIN_MOSI = _pins["mosi"]    # unused by the chain, still needed for HW SPI
PIN_LOAD = _pins["load"]    # -> LOAD on every node (74HC165 /PL); 100R series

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
