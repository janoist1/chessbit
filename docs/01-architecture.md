# System architecture

chessbit is a retrofit electronics kit that makes an existing wooden chessboard "smart": it senses piece positions from underneath the board, detects moves, and sends JSON events to the host over the USB serial port. This document summarizes the structure of the system, the main design decisions, and their rationale; the detailed wiring is described in [03-electronics.md](03-electronics.md).

## What is chessbit?

- **Retrofit system:** a 4–6 mm MDF/plywood carrier panel goes under the board, with one chessbit node under every square (64 for an 8×8 board), fixed at the exact square pitch. Soldered wires link neighboring nodes. The playing surface stays intact.
- **In the base of every piece** goes an 8×3 mm NdFeB (N42/N45) disc magnet, glued under the felt, pole facing down.
- **One ESP32 DevKitC** reads out the sensor chain with MicroPython (>= 1.22) firmware and serves the host over USB (e.g. [`tools/monitor.py`](../tools/monitor.py)).

## Principle of operation

The signal path has four stages: **magnet → Hall sensor → shift register chain → ESP32**.

1. **Magnet in the piece.** An 8×3 mm axial NdFeB disc (N42 minimum), the same pole facing down in every piece, glued with epoxy into an 8.5×3.5 mm recess under the felt. The same-pole convention costs nothing and leaves open the option of polarity encoding later.
2. **One Hall sensor per square.** A TI DRV5032FA (SOT-23) Hall switch sits under the center of each square. It is omnipolar (the magnet polarity does not matter at assembly), has a push-pull CMOS output, and is **active-low** on a magnetic field — hence `INVERT_BITS = True` in the firmware.
3. **74HC165 chain.** Both revisions shift one byte per node over the same Q7→DS chain. Bit 7 is the active-low sensor on D7. On v1, D0–D6 are grounded and an occupied square and a dead node both read `0x00`, so the chain length cannot be measured from an arbitrary occupancy frame. On v2, D0 is tied to 3V3 as a marker. A live node returns `0x81` for an empty square or `0x01` for an occupied square, while a dead or missing node reads `0x00`. See the [firmware byte dictionary](06-firmware.md#node-byte-format-and-chain-length).
4. **ESP32.** It latches the chain and reads it out over SPI at 50 Hz (64 bytes at 1 MHz take ~0.5 ms), debounces, detects moves, and writes JSON-line events to the serial console.

## Chain topology

The primary build uses **64 nodes of one revision in a serpentine chain**. Both place the DRV5032FA at the center of the PCB and have two 2.54 mm-pitch solder pad rows. The CTRL row faces the ESP32 and the NEXT row faces the next node.

| Node revision | Outline | Conductors per hop | Build status |
|---|---|---|---|
| **v2 (recommended for new builds)** | 20 × 20 mm | Seven with the optional WS2812B 5050 per square | Design verified, never fabricated |
| **v1** | 24 × 24 mm | Five | 150 fabricated, 32 assembled and reading correctly |

Choose v2 for the marker bit, which makes live-node detection and chain measurement possible. For a sensor-only v2 build, use the same PCB, leave the LED unpopulated, bridge `JP1` to pass LED data through, and run five conductors. Choose v1 if you already own the boards or want the design proven in fabrication and bring-up. See the [revision record](../hardware/VERSIONS.md).

> **Never mix v1 and v2 nodes in one chain.** A straight-across connection shorts v2's 5 V to v1's GND. Use the pinout for the revision on the silkscreen. See [electronics and wiring](03-electronics.md#pad-row-pinout).

```mermaid
flowchart LR
    E["ESP32 DevKitC<br>GPIO18=CLK · GPIO5=LOAD · GPIO19=MISO"]
    N1["node 1<br>CTRL · NEXT"]
    N2["node 2"]
    N8["node 8<br>(end of row)"]
    N9["node 9<br>(next row,<br>reversed)"]
    N64["node 64<br>NEXT left unconnected"]
    E ---|"3V3 and sensing signals"| N1
    N1 --- N2
    N2 -.- N8
    N8 ---|"row change"| N9
    N9 -.- N64
```

- The chain runs through the board **in a serpentine pattern**: every second row is wired in the reverse direction, so the wires between adjacent modules are always short. The firmware maps this to squares with the `NODE_SERPENTINE`, `NODES_FROM_RANK8`, and `NODE_FIRST_IS_FILE_H` switches ([`firmware/lib/board_state.py`](../firmware/lib/board_state.py), `build_node_map`).
- The 3V3, GND, CLK, and LOAD lines pass through every node. Sensing DATA steps toward the ESP32 from each node's Q7 into the preceding node's DS. On v2 with LEDs, LED data travels in the opposite direction and each rank needs a protected 5 V feed. See [power distribution](03-electronics.md#power).
- The NEXT pad row of the last module is left unconnected: the 100k pull-down resistor on the module terminates the DS input, so no termination is needed.
- Practical SPI ceiling on a soldered chain of ~4 m total length: 1 MHz is the operating value, and if instability appears, drop back to 250–500 kHz; never go above 4 MHz.
- For the wiring details, see: [03-electronics.md](03-electronics.md).

### Alternative build: chessbit strip

For larger production runs, the per-row **"chessbit strip v1"** strip remains: an 8-square PCB with a single 74HC165 and two 6-pin JST-XH connectors (J1 "CTRL" toward the master, J2 "NEXT" onward), with pre-crimped 1:1 cables. Its generator: [`hardware/generator/generate_strip_pcb.py`](../hardware/generator/generate_strip_pcb.py), fabrication: [04-pcb.md](04-pcb.md).

The strip uses the same shift protocol and packs eight sensor readings into each byte. The stock firmware selects one topology for square mapping with `CHAIN_MODE`. See [firmware configuration](06-firmware.md#configpy-settings).

### Rejected optimization: row sub-master

The idea of a per-row collector module (row sub-master / row collector) came up: one module would read 8 squares, leaving only a bare sensor die per square. This optimization was **rejected** because:

- **it saves little:** a 74HC165 costs ~$0.06 — the saving would be only ~$4 per board;
- **it would bring in a second module type** (the "all modules identical" principle would be broken);
- **it would require star-point cabling** between the squares and the sub-master, with more solder joints, instead of the current short wires running from neighbor to neighbor.

## Data flow

```mermaid
flowchart LR
    A["LOAD (/PL)<br>pulse: latch"] --> B["SPI shift<br>64 bytes (node mode), mode 2, 1 MHz"]
    B --> C["inversion +<br>square mapping<br>(INVERT_BITS, NODE_* switches)"]
    C --> D["debounce<br>125 ms"]
    D --> E["move detection<br>(final-state matching,<br>300 ms settle)"]
    E --> F["JSON event<br>over USB serial"]
```

- **Timing:** the sensor's internal sampling is 13.3–37 Hz (~75 ms in the worst case), the chain runs at 50 Hz, and the debounce is 125 ms — the worst case is ~200 ms detection latency, which is sufficient even for live (even blitz) play. Scanning faster would gain nothing, because the sensor's sampling period is the floor. The readout itself is fast: 64 bytes at 1 MHz take ~0.5 ms per scan (8 bytes in strip mode).
- **Move detection:** final-state matching (LiBoard algorithm: position + occupancy bitboard + set of recently lifted pieces). This makes the order of capture and castling moves irrelevant. A mismatch that stays unmatched for more than 10 s raises a `desync` warning.
- **Events** (JSON line, `ev` field): `boot`, `move` (uci + fen + capture + flags), `pending`, `desync`, `newgame`, `undo`, `synced`, `fen`, `error`. The default pawn promotion is queen and can be changed with the `promote <qrbn>` command.
- **Console commands:** `fen`, `board`, `raw`, `undo`, `sync`, `reset`, `promote <qrbn>` — see [`firmware/main.py`](../firmware/main.py).
- All timings and mapping switches can be set in [`firmware/config.py`](../firmware/config.py).

## Scalability

- **Any board size, without new hardware.** In node mode the board size is two constants in the firmware: `NODE_ROWS` and `NODE_COLS` in [`firmware/config.py`](../firmware/config.py) — a 6×6, 8×8, or 10×10 board is built with the same module, because the square pitch is fixed not by the PCB but by the placement on the carrier panel. The protocol and the move tracking are unchanged.
- **Square size:** node spacing is set during installation. Allow clearance for the PCB outline and wire bundles. Near a 24 mm square pitch, validate magnetic margin with a 3×3 fixture at the actual pitch, gap, and materials. The strip generator supports 40–57 mm pitches, with one Gerber variant per pitch. See the [assembly guide](05-assembly.md#bench-rig-single-square-test-before-the-full-build) and [revision record](../hardware/VERSIONS.md).
- **Magnet size for the geometry:** for squares ≤45 mm, 6×3 N42 (crosstalk margin); for >10 mm of wood, a 3–4 mm milled pocket or a 10×3 mm N42 (this requires a square of ≥45 mm).
- **Assembly variations:** the `NODE_SERPENTINE`, `NODES_FROM_RANK8`, and `NODE_FIRST_IS_FILE_H` switches in node mode, and the `STRIPS_FROM_RANK8`, `BIT0_IS_FILE_H`, and `SERPENTINE` switches in strip mode, also cover mirrored/rotated installations.

## Main design decisions and their rationale

The full, binding decision log: [`hardware/DECISIONS.md`](../hardware/DECISIONS.md). The essentials:

### Why the DRV5032FA?

- **Omnipolar:** the magnet polarity never matters at assembly — when gluing 32+ magnets by hand, this eliminates the biggest source of error.
- **Push-pull CMOS output:** it drives the 74HC165 D inputs directly, and **no pull-up resistor** is needed (64 components and the associated PCB area saved).
- **1.6 µA average current,** 1.65–5.5 V supply voltage, Bop at most ±4.8 mT, ~$0.18 each (at 100 pcs), assemblable by JLCPCB (LCSC C140921).
- With the 8×3 magnet there is a 6.1× margin at 6 mm of wood and 2.4× at 10 mm, relative to the worst-case Bop.

### Rejected alternatives

| Alternative | Why it was rejected |
|---|---|
| **A3144** (and clones) | Unipolar: enforcing magnet-polarity discipline has documentedly led many home builds to a dead end. The omnipolar DRV5032FA eliminates this at the root. |
| **DRV5032DU** (earlier recommendation) | In SOT-23 the DU variant is unipolar (south pole only) — it would bring back the same polarity discipline. The 80 Hz DG variant exists only in an X2SON package. The FA stays. |
| **AH1815** | Open-drain output: it would require a pull-up resistor per square. It survives only as a fallback (the generator's `--pullups` switch supports it if the primary becomes unobtainable — see R9). |
| **Reed switch** | Mechanical contact: large package, orientation-sensitive assembly, bounce, and not SMT-assemblable — a manufacturing and reliability dead end for a 64-sensor retrofit. |
| **Matrix multiplexing + power gating** | The two worst documented failure modes of earlier open projects: the settle time of sensors that are switched on and off, and matrix ghosting. A continuously powered digital sensor + 74HC165 chain sidesteps both — at 1.6 µA/sensor, power gating makes no sense anyway. |

### Why a shift register chain, and not an I2C expander?

- **Address-free expansion:** there are no device addresses in a 74HC165 chain — any number of modules (or strips) can be chained with identical wiring, and on the firmware side only `NODE_ROWS`×`NODE_COLS` (or `NUM_STRIPS`) grows.
- **Simple, robust signaling:** the chain is a unidirectional, clock-driven shift — there is no open-drain bus, no ACK/arbitration, which would become unreliable on a multi-meter cable broken up by connectors. The 1 MHz SPI runs with a 3.5× timing margin on the 4 m chain.
- **Cost:** the 74HC165D (LCSC C5613) was ~$0.06 per module or strip in the BOM snapshot. An I2C expander adds part cost, bus pull-ups, and address configuration.
- **Whole strip, not half:** according to JLCPCB prices, a half strip has no cost advantage ($13.90/10 whole vs. $14.20/20 half), but it would double the connectors and cable terminations — one complete 8-square strip is made per row.

### Other key decisions (in brief)

- **SPI mode 2 (polarity=1, phase=0), 1 MHz** — rationale and signal integrity: [03-electronics.md](03-electronics.md).
- **Fabrication:** JLCPCB, 2-layer FR4, 1.6 mm, HASL, 10 pcs per square pitch; the 1.6 mm thickness + carrier panel mounting neutralizes the roughly 3.45 mm of allowed warpage of the 460 mm strip.
- **Carrier panel:** the holes for every strip are made from a single CAD template — the square–sensor registration is fixed mechanically, because every extra mm of air gap directly eats into the magnetic margin.

## Known risks (R1–R10)

A concise summary; the full text is at the end of [`hardware/DECISIONS.md`](../hardware/DECISIONS.md).

| # | Risk | Gist / action |
|---|---|---|
| R1 | **Lateral position tolerance (main risk)** | Every margin figure is on-axis; at 10–15 mm from the center the field drops to a fraction, and the 57 mm square invites sloppy piece placement. The worst case (thickest wood, piece on the square corner) must be measured on a one-square bench rig before ordering 8 strips. The steel-disc flux concentrator is not a proven basis, only an experiment. |
| R2 | Layer thickness creep | Every extra mm (felt, connector-pin stub, loose carrier) halves the margin every 2–3 mm. Leads trimmed to ≤1 mm; the actual layer stack must be re-measured for each board. |
| R3 | Bop spread | Units vary between 1.5 and 4.8 mT: even with typical parts, a passing board can produce a silent or "sticky" square. The D2/D3 design rules must not be relaxed based on a few-sensor bench measurement. |
| R4 | SPI mode depends on the master | To be verified once with a grounded test input; if the image is rotated by bits, switch mode 2 ↔ 0. |
| R5 | 74HC165 3.3 V data is interpolated | The datasheets characterize at 2/4.5/6 V; 1 MHz is safe, and raising the clock blindly is forbidden. |
| R6 | JLCPCB manual audit | The 460×26 mm board has an ~18:1 aspect ratio; the instant quote passed, but the engineering review may bounce it. Fallback: the pre-priced 230 mm half strip. |
| R7 | Hidden steel | Staples/screws in the board or a steel weight in the piece base distort or draw off the flux — a sacrificial piece must be taken apart, and the board scanned end to end. |
| R8 | Firmware edge cases | Phantom captures from a stale "lifted" set, intermediate squares of a slid piece, up to 4 stable intermediate states of a slow castle, game recovery after power loss. |
| R9 | Sourcing snapshots | LCSC stock/prices, JLCPCB quotes, and magnet grades (cheap vendors exaggerate) are as of 2026-07-23 — re-verify when ordering. |
| R10 | Space under the board | The side-entry XH needs ~9–10 mm of depth at the edges; if unavailable, JST PH 2.0 mm (6-pin) is the fallback, with thinner wire. (Affects only the strip alternative — the node chain is connector-free.) |

> **Note on the cabling risk:** in the primary node build, the soldered wire chain removes the reliability concern of crimped cables/connectors — a soldered joint is more reliable in the long run, at the cost of ~700 solder joints of assembly work on an 8×8 board.

## Related documents

- [03-electronics.md](03-electronics.md) — circuit, connectors, wiring, signal integrity
- [`hardware/DECISIONS.md`](../hardware/DECISIONS.md) — decision log (binding)
- [`hardware/bom.csv`](../hardware/bom.csv) — bill of materials with LCSC numbers and prices
- [`firmware/config.py`](../firmware/config.py) — all firmware settings
