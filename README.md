# chessbit

Per-square piece sensing for **any** chessboard. A tiny "chessbit node" module
(24 × 24 mm, one Hall sensor) goes under every square, the modules are daisy-chained
with soldered wires, and an ESP32 at the end of the chain reads the whole board. Each
piece gets a magnet in its base — the ESP32 recognizes every move and streams it to
your computer as JSON events.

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

## Key features

- **One module per square** — "chessbit node v1" is a 24 × 24 mm PCB: a TI DRV5032FA
  omnipolar Hall switch exactly at the center of the board (so magnet polarity does not
  matter during assembly) plus a 74HC165 shift register. No matrix, no ghosting.
- **Soldered wire chain, no connectors** — 5 solder pads on each side of adjacent
  modules (1 = 3V3, 2 = GND, 3 = CLK, 4 = LOAD, 5 = DATA) wired 1:1 with AWG 24–26
  wire; nothing crimped, nothing that can work loose. An 8×8 board needs ~64 modules,
  about $35 of components plus ~12 m of wire.
- **One PCB design for any board size** — the modules are identical and the square
  pitch is set when you mount them on the carrier panel; 6×6, 8×8 or 10×10 runs on the
  same hardware, with only `NODE_ROWS`/`NODE_COLS` changing in the firmware.
- **MicroPython firmware** — runs on an ESP32 DevKitC: 50 Hz scan, timestamped
  debounce, end-state legal-move matching; events arrive as JSON lines over USB serial.
- **Open hardware** — parametric KiCad generators, a full bill of materials with LCSC
  part numbers, and a documented decision log ([hardware/DECISIONS.md](hardware/DECISIONS.md)).

For larger production runs the alternative 8-square "chessbit strip" build remains
documented and protocol-compatible with the nodes — see [docs/04-pcb.md](docs/04-pcb.md).

## System overview

```mermaid
flowchart LR
    B["Piece<br/>8x3 mm NdFeB magnet in the base"] -->|magnetic field through the board| CHAIN
    subgraph CHAIN["chessbit node v1 — one module under every square, 64 in a serpentine chain"]
        N1["node 1<br/>DRV5032FA + 74HC165"] --- N2["node 2"] --- NX["…"] --- N64["node 64"]
    end
    E["ESP32 DevKitC<br/>MicroPython firmware"] -->|"CLK, LOAD"| CHAIN
    CHAIN -->|"DATA (Q7 → DS chain)"| E
    E -->|"USB serial, JSON line events"| H["Host computer<br/>tools/monitor.py"]
```

Five short wires run between adjacent modules (1 = 3V3, 2 = GND, 3 = CLK, 4 = LOAD,
5 = DATA), joining the two edge pad rows 1:1; the last module's "NEXT" side is left
unpopulated, and the on-board 100k pull-down terminates its DS input. The master reads
one byte per module (the sensor is bit 7): all 64 bytes of a full 8×8 board take
~0.5 ms over 1 MHz SPI.

## Repository layout

```
chessbit/
├── docs/                  # documentation (01–07)
├── hardware/
│   ├── DECISIONS.md       # binding decision log (D1–D10, risks R1–R10)
│   ├── bom.csv            # bill of materials with LCSC part numbers and prices (node + strip)
│   ├── generator/         # generate_node_pcb.py, generate_strip_pcb.py — parametric KiCad 9 PCB generators
│   └── kicad/
│       ├── sensor-node/   # chessbit node v1 — the primary design, with ready-made gerbers
│       └── sensor-strip/  # chessbit strip v1 — alternative strip build
├── firmware/              # MicroPython (ESP32): main.py, config.py, lib/, tests/
├── tools/                 # monitor.py (serial monitor), simulate.py (chain simulation)
└── Makefile               # central generation / verification / simulation
```

Everything can be generated and verified from one place: `make` lists the targets,
`make all` runs the full check (PCB generation + DRC + ERC + netlist match + tests +
simulation). The whole chain can be exercised without hardware: `make sim` plays a game
through the real firmware logic (details: [docs/06-firmware.md](docs/06-firmware.md)).

## Quick start

1. **Bench rig** — before ordering everything, build a single-square test (sensor +
   magnet + the real thickness of your board), see risk R1 in
   [hardware/DECISIONS.md](hardware/DECISIONS.md).
2. **Have the node PCBs made** — one design, any board size. Ready-made gerbers:
   [hardware/kicad/sensor-node/sensor-node-24mm-gerbers.zip](hardware/kicad/sensor-node/sensor-node-24mm-gerbers.zip);
   order ~70 for an 8×8 board (JLCPCB, panelized, ~$0.10 each). Details:
   [docs/04-pcb.md](docs/04-pcb.md).
3. **Source the components and magnets** — from [hardware/bom.csv](hardware/bom.csv);
   details: [docs/02-components.md](docs/02-components.md).
4. **Carrier panel + soldering** — glue the magnets into the pieces, mount the modules
   on the carrier panel at the square pitch, then solder the wire chain:
   [docs/05-assembly.md](docs/05-assembly.md).
5. **Firmware** — install MicroPython (>= 1.22) on the ESP32 and set up
   [firmware/config.py](firmware/config.py) (`CHAIN_MODE = "node"` is the default):
   [docs/06-firmware.md](docs/06-firmware.md).
6. **Play** — run `python3 tools/monitor.py` on the host and start the game:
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

The firmware unit tests run on the development machine:
`cd firmware && python3 -m unittest discover -s tests` (50 tests).

## Status

**v1 — prototype.** The node PCB generator's output is DRC-clean (verified with
kicad-cli 9.0.6 at 24–30 mm board sizes), the gerbers are exported and the firmware is
unit-tested, but no complete board has been built from it yet. Before having 64 modules
manufactured, the single-square bench rig with your own board and pieces is strongly
recommended — a piece placed off-center and thick wood are the two main risks (R1, R2
in [hardware/DECISIONS.md](hardware/DECISIONS.md)).

## License

Free for noncommercial use; **commercial use needs written permission**. Software is
under the [PolyForm Noncommercial License 1.0.0](LICENSE-CODE.md), and the hardware
design and documentation are under
[CC BY-NC-SA 4.0](LICENSE-HARDWARE-DOCS.txt). See [LICENSE](LICENSE) for the split, what
is allowed without asking, and how to request a commercial license.
