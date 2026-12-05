# Firmware

The chessbit firmware runs under MicroPython on the ESP32. It reads the 74HC165 chain at 50 Hz, debounces the readings, reconstructs moves from changes in square occupancy, and writes JSON-line events over USB serial. `CHAIN_MODE` selects per-square nodes or 8-square strips. In node mode, `NODE_HW_REV` selects v1 or v2. v2 adds chain health reporting through its marker bit, including on sensor-only builds.

See [electronics and wiring](03-electronics.md) and the [revision record](../hardware/VERSIONS.md).

## Installing MicroPython on the ESP32

You need an ESP32 DevKitC (WROOM-32), the official `ESP32_GENERIC` MicroPython build (**1.22 or newer**) from [micropython.org](https://micropython.org/download/ESP32_GENERIC/), and `esptool`:

```sh
pip install esptool
# the port is e.g. /dev/tty.usbserial-0001 on macOS, /dev/ttyUSB0 on Linux
esptool.py --chip esp32 --port /dev/tty.usbserial-0001 erase_flash
esptool.py --chip esp32 --port /dev/tty.usbserial-0001 --baud 460800 \
    write_flash -z 0x1000 ESP32_GENERIC-v1.22.x.bin
```

(Replace the `.bin` file name with the version you actually downloaded.)

## Uploading the chessbit files

`mpremote` is the official tool; from the repo's `firmware/` directory:

```sh
pip install mpremote
cd firmware
mpremote cp config.py main.py :
mpremote cp -r lib :
mpremote reset
```

`main.py` starts automatically at boot, and from then on JSON events stream over the USB serial console (115200 baud). For interactive poking around use `mpremote repl` (exit: `Ctrl-]`), or the more convenient [tools/monitor.py](../tools/monitor.py) (see below). If the board is already running, `mpremote` interrupts it by itself to copy.

## config.py settings

Every tunable value lives in [firmware/config.py](../firmware/config.py) — adjust it to match your own wiring and assembly:

| Setting | Default | What it does |
|---|---|---|
| `CHAIN_MODE` | `"node"` | `"node"`: chain of per-square node modules, joined with soldered wires (the default build); `"strip"`: 8-square strips |
| `NODE_HW_REV` | `1` | `1` for node v1, `2` for node v2, including sensor-only v2. Strip mode ignores this setting. |
| `NODES_WIRED` | `32` | Physical count for the v1 bench tools. Set it to the number of v1 nodes you wired. v2 diagnostics count marker replies. |
| `NODE_ROWS` / `NODE_COLS` | `8` / `8` | node mode: board size in modules (rows × columns) — any size (6×6, 10×10) works with no new hardware |
| `NODE_SERPENTINE` | `True` | node mode: every second row is wired in reverse file order (the chain snakes) |
| `NODES_FROM_RANK8` | `True` | node mode: `True` if node 1 is on rank 8 |
| `NODE_FIRST_IS_FILE_H` | `False` | node mode: `True` if module #1 sits at the h-file end of its own row |
| `NUM_STRIPS` | `8` | strip mode: number of 8-square strips in the chain (8 on a standard board) |
| `STRIPS_FROM_RANK8` | `False` | strip mode: `True` if strip #1 (the one closest to the ESP32) is under rank 8, not rank 1 |
| `BIT0_IS_FILE_H` | `True` | strip mode: the register's `D0` input sits on the h-file side — on the strip v1 PCB this is the default case if J1 is on the a-file side |
| `SERPENTINE` | `False` | strip mode: `True` if every second strip is mounted rotated by 180° (the chain snakes) |
| `BOARD` | `"ttgo-t7-v14"` | ESP32 pin profile. Select `"esp32-devkitc"` for the DevKitC wiring table. |
| `PIN_SCK` | `22` | CLK to every 74HC165 `CP`. Fit a 100 Ω series resistor at the ESP32 end. |
| `PIN_MISO` | `25` | DATA from the first node's CTRL row or the first strip's J1 (74HC165 `Q7`) |
| `PIN_MOSI` | `23` | Assign for hardware SPI. Leave it unwired to the chain. |
| `PIN_LOAD` | `21` | LOAD to every 74HC165 `/PL`. Fit a 100 Ω series resistor at the ESP32 end. |
| `SPI_BAUD` | `1_000_000` | 1 MHz; on multi-meter cabling or a wired chain never go above 4 MHz — if the soldered chain is unstable, drop back to 250–500 kHz |
| `SPI_POLARITY` / `SPI_PHASE` | `1` / `0` | SPI mode 2 — samples the loaded Q7 bit before the first shift edge; if you see a one-bit rotation, the documented fallback is mode 0 at ≤ 2 MHz (R4) |
| `USE_SOFT_SPI` | `False` | `True` → `machine.SoftSPI` on arbitrary pins (slower) |
| `INVERT_BITS` | `True` | the Hall switches are active-low (low output = magnet present); leave it `True` |
| `SCAN_HZ` | `50` | chain scan frequency |
| `DEBOUNCE_MS` | `125` | a change must hold continuously for this long to be accepted (the DRV5032FA itself adds up to ~75 ms of sampling delay) |
| `COMMIT_DELAY_MS` | `300` | a recognized move is committed after this much quiet time |
| `PENDING_TIMEOUT_MS` | `10000` | if a mismatch does not resolve into a move within this time → `desync` event |
| `AUTO_NEWGAME` | `True` | when the physical position returns to the start position, the game restarts automatically |
| `VERBOSE_EVENTS` | `False` | `True` → the raw `lift`/`place` events are also emitted as JSON |

### Node byte format and chain length

Both revisions deliver one byte per node. Bit 7 is the active-low sensor on `D7` and shifts out first. On v1, D0–D6 are grounded. On v2, D0 is tied to 3V3, so every live node sets bit 0 as a marker. The table shows raw bytes before applying `INVERT_BITS`.

| Reading | Node v1 (`NODE_HW_REV = 1`) | Node v2 (`NODE_HW_REV = 2`) |
|---|---|---|
| Empty square | `0x80` | `0x81` |
| Piece present | `0x00` | `0x01` |
| Dead, unpowered, unclocked, or missing reply | `0x00` (same as piece present) | `0x00` (marker absent) |
| Stuck-high read | `0xFF` | `0xFF` (excluded from the marker count) |

**v2:** Count replies with bit 0 set, excluding `0xFF`, to measure the responding chain length even when pieces are on the board. A dead or missing reply reduces that count and leaves its position in the frame blank. The firmware keeps the configured square map and reports the count in `chain` events.

**v1:** A zero can be an occupied square, a dead node, or the tail after the last node. An arbitrary frame cannot determine the chain length. Set `NODES_WIRED` for v1 bench diagnostics. With the magnets removed, the bench tools can estimate the length from the last nonzero reply. See [tools/chessbit.py](../tools/chessbit.py).

An 8×8 node frame is 64 bytes and takes about 0.5 ms at 1 MHz. Strip mode reads eight bytes with all eight bits used for sensors (about 64 µs). Both fit within the 50 Hz scan cycle. See the [square mapping and node decoder](../firmware/lib/board_state.py).

## Serial JSON protocol — reference

Outbound, every event is a single line of JSON with an `ev` key. Inbound, commands are single-line text (terminated with a newline).

### Events

**`boot`** — at startup. If the board is not in the start position, it warns and accepts the current occupancy as the truth:

```json
{"ev": "boot", "occupied": 32}
{"ev": "boot", "warning": "board is not in the start position", "occupied": 31}
```

**`chain`** — in v2 node mode, at startup and when chain health changes. `live_nodes` counts marker replies, `dead_or_missing_nodes` counts positions with neither a marker nor a stuck-high byte, and `not_shifting_nodes` counts `0xFF` bytes.

```json
{"ev": "chain", "live_nodes": 62, "dead_or_missing_nodes": 1, "not_shifting_nodes": 1}
```

**`move`** — a committed move. `uci`: the move in UCI (with a `q/r/b/n` suffix for promotion); `color`: the side moving (`w`/`b`); `piece`: the FEN letter of the moving piece; `capture`: the FEN letter of the captured piece, or `null`; `flags`: a list whose possible elements are `castle`, `en_passant`, `promotion_assumed_queen`, `geometry_suspect` (the move is geometrically suspicious, e.g. a slid piece); `fen`: the position after the move.

```json
{"ev": "move", "uci": "e2e4", "color": "w", "piece": "P", "capture": null, "flags": [], "fen": "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1"}
{"ev": "move", "uci": "e4d5", "color": "w", "piece": "P", "capture": "p", "flags": [], "fen": "rnbqkbnr/ppp1pppp/8/3P4/8/8/PPPP1PPP/RNBQKBNR b KQkq - 0 2"}
{"ev": "move", "uci": "e1g1", "color": "w", "piece": "K", "capture": null, "flags": ["castle"], "fen": "r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQ1RK1 b kq - 5 4"}
{"ev": "move", "uci": "e5d6", "color": "w", "piece": "P", "capture": "p", "flags": ["en_passant"], "fen": "rnbqkbnr/1pp1pppp/p2P4/8/8/8/PPPP1PPP/RNBQKBNR b KQkq - 0 3"}
{"ev": "move", "uci": "e7e8q", "color": "w", "piece": "P", "capture": null, "flags": ["promotion_assumed_queen"], "fen": "k3Q3/8/8/8/8/8/8/4K3 b - - 0 42"}
```

**`pending`** — the board differs from the last committed position, but the difference does not (yet) resolve into a move; it appears once, after the quiet time has elapsed. `vacated`: squares that emptied, `filled`: squares that became occupied:

```json
{"ev": "pending", "vacated": ["e2"], "filled": []}
```

**`desync`** — the pending mismatch did not resolve within `PENDING_TIMEOUT_MS`:

```json
{"ev": "desync", "vacated": ["e2"], "filled": ["e5"], "hint": "unmatched board change; fix pieces or send 'sync'"}
```

**`newgame`** — the game restarted (the `reset` command, or, with `AUTO_NEWGAME`, restoring the start position):

```json
{"ev": "newgame", "fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"}
```

**`undo`** — the last move was undone (the response to the `undo` command):

```json
{"ev": "undo", "fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"}
```

**`synced`** — the response to the `sync` command: the physical occupancy became the truth. `unknown` lists the squares where a piece ended up whose identity cannot be known — these appear as `?` on the internal board:

```json
{"ev": "synced", "unknown": ["e4"]}
```

**`fen`** — the response to the `fen` command:

```json
{"ev": "fen", "fen": "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1"}
```

**`promotion_amended`** — the response to the `promote` command:

```json
{"ev": "promotion_amended", "square": "e8", "piece": "R", "fen": "k3R3/8/8/8/8/8/8/4K3 b - - 0 42"}
```

**`error`** — an invalid or unparseable command:

```json
{"ev": "error", "msg": "unknown command: foo"}
{"ev": "error", "msg": "nothing to undo"}
{"ev": "error", "msg": "last move was not a promotion"}
```

**`lift` / `place`** — only with `VERBOSE_EVENTS = True`, for every debounced raw transition:

```json
{"ev": "lift", "sq": "e2"}
{"ev": "place", "sq": "e4"}
```

### Commands

| Command | Effect | Response |
|---|---|---|
| `fen` | get the current position | `fen` event |
| `board` | internal board with piece letters | **raw ASCII, not JSON** (multi-line drawing) |
| `raw` | debounced physical occupancy (`#` = occupied) — for dialing in the sensor map | **raw ASCII, not JSON** |
| `undo` | undo the last committed move (put the pieces back first!) | `undo` or `error` |
| `sync` | accept the current physical occupancy as the truth | `synced` |
| `reset` | reset the game to the standard start position | `newgame` |
| `promote <qrbn>` | correct the piece type of the last promotion (e.g. `promote r`) | `promotion_amended` or `error` |

## Move detection behavior

The hardware sees only occupancy (magnet present / absent). Starting from the start position, the tracker keeps a full piece map, so the identity of the pieces is always known — the only exception is promotion. A recognized move pattern is committed only after the board has been quiet for `COMMIT_DELAY_MS` (300 ms) — which is why a half-finished castling is never committed, and why the transients of pieces slid across squares do not cause trouble.

```mermaid
stateDiagram-v2
    state "Idle" as N
    state "Pending" as P
    state "Desync" as D
    [*] --> N
    N --> P: LIFT/PLACE event
    P --> N: every affected square restored — adjustment, no event
    P --> N: pattern matches + 300 ms quiet — move event
    P --> D: still no match after 10 s — desync event
    D --> N: pieces fixed or sync command
```

- **Simple move:** one own square empties, one empty square fills.
- **Adjustment:** if every touched square returns to its committed state, the pending state is cleared with no event — adjusting a piece does not generate a move.
- **Capture — in either order:** the target square must see a LIFT and must end up occupied. So it does not matter whether you first remove the captured piece and then place your own, or first lift your own piece; if there are several capture candidates, the geometric reachability of the piece decides.
- **Castling:** the king's two-square move on its own is deliberately not committed — the firmware waits for the rook, and only after the full pattern (e.g. e1+h1 empty, f1+g1 filled, with castling rights still alive) does the `move` arrive with the `castle` flag, with `uci` being the king's move (e.g. `e1g1`). By the rules of chess you start with the king; during a slow castle a `pending` event may appear, which is harmless.
- **En passant:** a pawn's diagonal move to an empty square is committed only if the target square is the legal en-passant square and the captured pawn has already been removed from the board — until then the firmware waits.
- **Promotion:** a pawn reaching the last rank physically turns into an unrecognizable piece, so it defaults to a queen (`promotion_assumed_queen` flag, `q` suffix in the UCI). If it became something else, it can be corrected afterward with the `promote <qrbn>` command — only for the most recent move, and only if that was a promotion.
- **How to undo:** first put the pieces physically back where they were before the move, and only then send the `undo` command — in the reverse order the tracker would try to interpret the putting-back as a move.
- **After a desync:** either adjust the pieces to the last committed position (verifiable with the `board` command), or have the physical state accepted with `sync` — in the latter case the unknown pieces get a `?` mark.
- **Automatic new game:** with `AUTO_NEWGAME = True`, if the full start position is restored on the board during or after a game, a `newgame` event arrives and the counter is zeroed.

## Using tools/monitor.py

A host-side serial monitor: it draws the position nicely after every move, collects the UCI move list, and forwards typed commands to the board. It needs `pyserial`:

```sh
pip install pyserial
python3 tools/monitor.py /dev/tty.usbserial-0001 115200
```

With no arguments the defaults are `/dev/ttyUSB0` and 115200 baud. Besides the board commands above (`fen`, `board`, `raw`, `undo`, `sync`, `reset`, `promote <qrbn>`), it has one local command: `moves` prints the UCI move list so far (it can be pasted into any engine/GUI, or converted with python-chess). Exit: `Ctrl-C`.

## Running the unit tests

Move detection (`lib/tracker.py`) and the bit mapping/debounce (`lib/board_state.py`) are pure Python with no MicroPython dependency, so the tests run on plain CPython:

```sh
cd firmware
python3 -m unittest discover -s tests
```

Expect 50 passing tests, covering both node revisions. Run the tests before uploading changes to `config.py` or `lib/`.

## Simulation without hardware

[tools/simulate.py](../tools/simulate.py) plays through the **entire electronics→software chain** without a physical board: from a given game it generates the magnet occupancy, turns that into the Hall sensors' active-low signal, then encodes it into 74HC165 chain bytes (exactly as the hardware would), and finally reads it back with the *real* firmware modules (`unpack_bits` → square mapping → `Debouncer` → `Tracker`). At the end it checks that the reconstructed move sequence matches the input — so the chain encoding and the move detection are proven correct together. The physical SPI transfer and the analog magnetics are the only things not modeled (the margins of the latter are covered analytically in [DECISIONS.md](../hardware/DECISIONS.md)).

```sh
python3 tools/simulate.py                       # node chain, Ruy Lopez game
python3 tools/simulate.py --mode strip          # same, in the strip topology
python3 tools/simulate.py --game promo          # promotion (to a queen)
python3 tools/simulate.py --moves "e2e4 e7e5 g1f3"   # custom move sequence (UCI)
python3 tools/simulate.py --fen "<FEN>" --moves "..."  # arbitrary start position
python3 tools/simulate.py --json                # raw JSON event stream (as on the device)
```

With the `--capture-order attacker|victim` switch, both realistic capture orders (the capturing piece first, or the removed piece first) can be tried — it recognizes both correctly.

## Central build: Makefile

The [Makefile](../Makefile) in the repo root drives generation, checking, and simulation from one place (the KiCad paths are macOS defaults and can be overridden on other systems):

| Command | What it does |
|---|---|
| `make test` | Firmware unit tests (50) |
| `make sim` / `sim-strip` / `sim-promo` | Simulation of the full chain |
| `make pcb` | Regenerate node v1 (24 mm), node v2 (20 mm), and the strip (50 mm pitch) |
| `make drc` / `drc-all` | DRC on the three default layouts / across v1 node sizes and strip pitches |
| `make erc` | ERC on all three schematics |
| `make netcheck` | Pad-level netlist match check, schematic↔PCB |
| `make gerbers` | Manufacturing Gerbers and ZIPs for node v1 and the strip |
| `make renders` | PCB renders for node v1 and the strip |
| `make status` | Overview: where each file (PCB, schematic, Gerber, render, doc) is and when it was last updated |
| `make all` | `pcb + drc + erc + netcheck + test + sim` in one go, with a status overview at the end |
| `make clean` | Delete generated Gerbers, ZIPs, and reports |
