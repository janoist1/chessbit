# chessbit

Per-square piece sensing for **any** chessboard. A tiny "chessbit node" module with one
Hall sensor goes under every square, the modules are daisy-chained with soldered wires,
and an ESP32 at the end of the chain reads the whole board. Each piece gets a magnet in
its base — the ESP32 recognizes every move and streams it to your computer as JSON
events.

**Retrofit it, or build the board around it.** The design does not assume a particular
board:

- **Retrofit an existing set** — the modules sit on a 4–6 mm carrier panel under the
  board, the magnets hide under the felt of the pieces. Nothing is drilled into the
  playing surface, no electronics are visible, and the set stays reversible to its
  original state.
- **Build your own board from scratch** — if you are making the board yourself, the
  carrier panel becomes part of the build: recess the modules into the body, route a
  wire channel, and skip the "thick wood" compromise entirely. Thinner material over
  the sensor means more magnetic margin, not less.
- **Use it for something else on a grid** — the chain is really a generic
  *magnet-present-per-cell* grid with a serial readout. Draughts/checkers, Go,
  tabletop games, inventory trays, teaching rigs: anything that needs to know which
  cells are occupied can use the same hardware, with chess-specific logic living only
  in the firmware's move detection.

## Two board revisions

There are two node designs. They are electrically different and **cannot share a
chain**, so pick one before ordering anything.

| | **node v2** *(recommended for new builds)* | **node v1** |
|---|---|---|
| Outline | 20 × 20 mm | 24 × 24 mm |
| Conductors per hop | 7 | 5 |
| Pad row order | `3V3 · 5V · LEDDATA · GND · CLK · DATA · LOAD` | `3V3 · GND · CLK · LOAD · DATA` |
| RGB LED | optional, one WS2812B 5050 per square | none |
| Dead-node detection | yes — see the marker bit below | no |
| Manufactured? | no, never fabricated | **yes** — 150 boards made, 32 assembled and reading correctly |
| Working directory | `hardware/kicad/sensor-node-v2/` | `hardware/kicad/sensor-node/` |

**Choose v2** if you are starting from nothing. It is smaller, which leaves room between
adjacent modules for the wire bundles; the decoupling sits against the ICs instead of
7 mm away; the silkscreen is legible and labels both the signals and the chain
direction; and it can carry an LED later without a redesign.

The deciding feature is not the LED, though. It is the **marker bit**: v2 ties one
otherwise-unused shift register input high, so every byte from a live node carries a
`1` that a dead node cannot produce.

| Byte | v1 | v2 |
|---|---|---|
| `0x80` / `0x81` | empty square | empty square |
| `0x00` / `0x01` | piece present **or node dead** | piece present |
| `0x00` | — | node dead, unpowered or unclocked |

On v1 an occupied square and a dead node are indistinguishable, which also makes the
chain length unmeasurable. On v2 both are solved, and that pays for itself the first
time you bring up a chain — with or without LEDs.

**Choose v1** if you already have v1 boards, or if you want the design that has actually
been through a fab and a bring-up. v2 is routed, DRC/ERC-clean and netlist-verified, but
no copy of it exists in copper. v1 is also simpler to wire: five conductors per hop
instead of seven, no 5 V rail, and no thermal budget to think about.

"No LED" is a weak reason to pick v1, though not quite a zero one. On v2 you leave the
LED unpopulated, bridge the `JP1` jumper so LED data passes through, and run five
conductors — the *board* is identical either way. The *cable* is not: v2's two LED
conductors sit in the middle of the pad row, so a sensor-only v2 build either carries
two idle wires or has them pulled out of the ribbon before soldering, which is a few
seconds per cable end. v1's five conductors are contiguous. That is the whole of the
difference, and it is not worth giving up the marker bit for.

> **Never mix revisions in one chain.** The pin orders differ. Wiring a v1 node straight
> across to a v2 node connects v1's GND to v2's 5 V. See
> [hardware/VERSIONS.md](hardware/VERSIONS.md).

## Key features

- **One module per square** — a TI DRV5032FA omnipolar Hall switch exactly at the center
  of the board (so magnet polarity does not matter during assembly) plus a 74HC165 shift
  register. No matrix, no ghosting.
- **Soldered wire chain, no connectors** — the pad rows on adjacent modules are wired
  1:1 with AWG 24–26 wire or ribbon; nothing crimped, nothing that can work loose. An
  8×8 board needs ~64 modules: about $23 of components plus ~$5 of wire for v1,
  about $28 for v2 including the LEDs.
- **One PCB design for any board size** — the modules are identical and the square pitch
  is set when you mount them on the carrier panel; 6×6, 8×8 or 10×10 runs on the same
  hardware, with only `NODE_ROWS`/`NODE_COLS` changing in the firmware.
- **MicroPython firmware** — 50 Hz scan, timestamped debounce, end-state legal-move
  matching; events arrive as JSON lines over USB serial. `NODE_HW_REV` selects the board
  revision and defaults to `1`.
- **Open hardware, verified by machine** — parametric KiCad generators, a full bill of
  materials with LCSC part numbers, a documented decision log
  ([hardware/DECISIONS.md](hardware/DECISIONS.md)), and a versioning scheme with frozen,
  hash-manifested releases ([hardware/VERSIONS.md](hardware/VERSIONS.md)).

For larger production runs the alternative 8-square "chessbit strip" build remains
documented and protocol-compatible with the nodes — see [docs/04-pcb.md](docs/04-pcb.md).

## System overview

```mermaid
flowchart LR
    B["Piece<br/>8x3 mm NdFeB magnet in the base"] -->|magnetic field through the board| CHAIN
    subgraph CHAIN["chessbit nodes — one module under every square, 64 in a serpentine chain"]
        N1["node 1<br/>DRV5032FA + 74HC165"] --- N2["node 2"] --- NX["…"] --- N64["node 64"]
    end
    E["ESP32<br/>MicroPython firmware"] -->|"CLK, LOAD"| CHAIN
    CHAIN -->|"DATA (Q7 → DS chain)"| E
    E -->|"USB serial, JSON line events"| H["Host computer<br/>tools/monitor.py"]
```

Short wires run between adjacent modules, joining the two edge pad rows 1:1; the last
module's outgoing side is left unpopulated, and the on-board 100k pull-down terminates
its DS input. The master reads one byte per module — the sensor is bit 7 on both
revisions — so all 64 bytes of a full 8×8 board take ~0.5 ms over 1 MHz SPI.

The exact conductor order differs between revisions and is given in
[docs/03-electronics.md](docs/03-electronics.md). Two 100 Ω series resistors on CLK and
LOAD **at the ESP32 end** are mandatory on both: without them a chain double-clocks and
slips a bit partway down.

## Repository layout

```
chessbit/
├── docs/                      # documentation (01–07)
├── hardware/
│   ├── DECISIONS.md           # binding decision log (D1–D10, risks R1–R10)
│   ├── VERSIONS.md            # revision scheme, what each revision changed, order records
│   ├── bom.csv                # bill of materials with LCSC part numbers and prices
│   ├── freeze_release.py      # freezes a revision into an immutable, hash-manifested release
│   ├── generator/             # parametric KiCad 9 generators for every board
│   ├── releases/              # frozen releases; node-v1.0 is the manufactured one
│   ├── sim/                   # ngspice signal-integrity study of the chain
│   └── kicad/
│       ├── sensor-node-v2/    # chessbit node v2 — recommended, plus its review reports
│       ├── sensor-node/       # chessbit node v1 — manufactured, with ready-made gerbers
│       └── sensor-strip/      # chessbit strip — alternative 8-square build
├── firmware/                  # MicroPython (ESP32): main.py, config.py, lib/, tests/
├── tools/                     # serial monitor, bench and diagnostic tooling, simulation
└── Makefile                   # central generation / verification / simulation
```

Everything can be generated and verified from one place: `make` lists the targets,
`make all` runs the full check (PCB generation + DRC + ERC + netlist match + tests +
simulation) across every board. The whole chain can be exercised without hardware:
`make sim` plays a game through the real firmware logic (details:
[docs/06-firmware.md](docs/06-firmware.md)).

## Quick start

1. **Pick a revision** — see the table above. The rest of this list assumes v2; where v1
   differs, each document says so.
2. **Bench rig** — before ordering everything, build a single-square test (sensor +
   magnet + the real thickness of your board), see risk R1 in
   [hardware/DECISIONS.md](hardware/DECISIONS.md). This matters most if your squares are
   near 24 mm, where neighboring magnets start to interfere.
3. **Have the PCBs made** — one design, any board size. Generate with
   `make pcb-node-v2`, or use the ready-made v1 gerbers at
   [hardware/kicad/sensor-node/sensor-node-24mm-gerbers.zip](hardware/kicad/sensor-node/sensor-node-24mm-gerbers.zip).
   Details: [docs/04-pcb.md](docs/04-pcb.md).
4. **Source the components and magnets** — from [hardware/bom.csv](hardware/bom.csv);
   details: [docs/02-components.md](docs/02-components.md).
5. **Carrier panel + soldering** — glue the magnets into the pieces, mount the modules
   on the carrier panel at the square pitch, then solder the wire chain:
   [docs/05-assembly.md](docs/05-assembly.md).
6. **Firmware** — install MicroPython (>= 1.22) on the ESP32, then set `CHAIN_MODE` and
   `NODE_HW_REV` in [firmware/config.py](firmware/config.py):
   [docs/06-firmware.md](docs/06-firmware.md).
7. **Play** — run `python3 tools/monitor.py` on the host and start the game:
   [docs/06-firmware.md](docs/06-firmware.md).

## Documentation

| Document | Contents |
|---|---|
| [docs/01-architecture.md](docs/01-architecture.md) | System architecture and principle of operation |
| [docs/02-components.md](docs/02-components.md) | Sourcing the parts (BOM, magnets, suppliers) |
| [docs/03-electronics.md](docs/03-electronics.md) | Electronics, pinouts, wiring |
| [docs/04-pcb.md](docs/04-pcb.md) | PCB generation and manufacturing (JLCPCB) |
| [docs/05-assembly.md](docs/05-assembly.md) | Assembly and installation under the board |
| [docs/06-firmware.md](docs/06-firmware.md) | Installing and configuring the firmware |
| [docs/07-roadmap.md](docs/07-roadmap.md) | Roadmap |
| [hardware/VERSIONS.md](hardware/VERSIONS.md) | Revision scheme, what changed between revisions, and why |
| [hardware/DECISIONS.md](hardware/DECISIONS.md) | Binding decision log and open risks |

The firmware unit tests run on the development machine:
`cd firmware && python3 -m unittest discover -s tests` (50 tests).

## Status

**v1 — built and working.** 150 boards were manufactured and 32 are assembled into a
chain that reads correctly. Bringing it up took weeks, and the two things that cost the
most are now documented: a chain without the 100 Ω series resistors double-clocks, and
slowing the SPI clock does **not** rule that out, because ringing follows the output's
edge rate rather than the clock frequency.

**v2 — designed and verified, not yet fabricated.** Both generators produce DRC- and
ERC-clean output across every option, the schematic netlist matches the board pad for
pad, and the design has been through an adversarial pre-manufacture review and a
signal-integrity study of the full 64-node chain. The chain itself needs no design
change. Three things are still open and are **not** board changes:

- **Thermal.** 64 LEDs at full white is 19.2 W into a closed cavity. The LED rail needs a
  hardware cutoff, not a firmware brightness cap: a WS2812 holds its last frame if the
  controller crashes, so stopping the data does not remove the load.
- **Power distribution.** 5 V must be injected per rank through a protected feed, and
  the master needs defined powered-off behavior on CLK, LOAD, MISO and LED data.
- **Magnetic margin at small square pitches.** The field calculations behind D2/D3 assume
  40–57 mm squares. Near 24 mm the neighboring magnets sum to roughly the operate
  threshold, which can produce false positives. A 3×3 magnetic fixture at your real
  pitch, gap and materials settles it.

Build a pilot panel before a full run. The project's own decision log has said so since
the beginning (R1), and skipping it is why v1's bring-up took as long as it did.

## License

Free for noncommercial use; **commercial use needs written permission**. Software is
under the [PolyForm Noncommercial License 1.0.0](LICENSE-CODE.md), and the hardware
design and documentation are under
[CC BY-NC-SA 4.0](LICENSE-HARDWARE-DOCS.txt). See [LICENSE](LICENSE) for the split, what
is allowed without asking, and how to request a commercial license.
