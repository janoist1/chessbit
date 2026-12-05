# PCB: sensor node and sensor strip

The primary build uses soldered per-square nodes. **Choose v2 for new builds** because its marker bit distinguishes live nodes from dead ones. v2 is verified and has never been fabricated. v1 remains useful if you already have boards or want the design proven in fabrication and bring-up (150 made, 32 assembled and reading correctly). Node spacing is set during installation. The alternative 8-square strip needs a separate Gerber set per square pitch.

See the [revision record](../hardware/VERSIONS.md), [BOM](02-components.md), and [wiring pinouts](03-electronics.md#pad-row-pinout).

## Node v2 (recommended for new builds)

Run `make pcb-node-v2` from the repository root. It runs the [v2 PCB generator](../hardware/generator/generate_node_v2_pcb.py) and [v2 schematic generator](../hardware/generator/generate_node_v2_sch.py). The default output is a **20 × 20 mm** PCB with an optional WS2812B 5050, in [hardware/kicad/sensor-node-v2/](../hardware/kicad/sensor-node-v2/). Use the same board for sensor-only builds. Leave D1 unpopulated, bridge `JP1` to pass LED data through, and wire five conductors per hop.

Run `make all` for DRC, ERC, and the pad-level netlist comparison. Export the PCB Gerbers (including `F.Paste`) and drill files from `sensor-node-v2.kicad_pcb` with KiCad. The `make gerbers` target packages v1 and the strip.

### Node panels and stencils

| Revision | Outline | V-cut panel array |
|---|---|---|
| v1 | 24 × 24 mm | Proven 5 × 3 array, 15 nodes on a 120 × 82 mm panel with 5 mm rails |
| v2 | 20 × 20 mm | Plan a 6 × 3 array, 18 nodes. Confirm the panel dimensions and rails with the fabricator. |

The smaller v2 outline changes the array and requires a new panel stencil. Order bare panels for hand assembly and match the stencil to the final panel. **The v2 stencil must have no apertures under D1, the LED.** Verify the exported `F.Paste` layer and the stencil preview. Hand-solder the LED after the paste-and-hot-air step. See the [revision record](../hardware/VERSIONS.md#pre-manufacture-review-2026-12-05) and [assembly steps](05-assembly.md#populating-the-node-pcbs).

Build a pilot panel before ordering a full v2 run. Near a 24 mm square pitch, validate [magnetic margin](05-assembly.md#bench-rig-single-square-test-before-the-full-build). For LED builds, qualify the [protected rank feeds and closed-cavity thermal budget](03-electronics.md#power).

## Node v1 (fabricated and brought up)

### Design

A 24 × 24 mm, 2-layer square; the authoritative source for the geometry is the docstring of the [generator](../hardware/generator/generate_node_pcb.py). Components per module:

- 1× DRV5032FA Hall switch (SOT-23, LCSC C140921) — **at the exact center of the PCB**, the magnet's target point is marked by a silkscreen crosshair
- 1× 74HC165 (SOIC-16, Nexperia 74HC165D-653, LCSC C5613) — only the D7 input is used, D0–D6 and CE are tied to GND on the PCB
- 2× 100n decoupling capacitors + 1× 1u bulk capacitor (0603)
- 1× 100k pull-down resistor on the DATA_IN (DS) line — the NEXT row of the last module can simply be left unconnected
- 2× rows of 5 pads on the left (CTRL) and right (NEXT) edges, on a 2.54 mm pitch (x = 2 mm and x = width − 2 mm respectively). See the [revision-specific pinouts](03-electronics.md#pad-row-pinout).
- 2× grounded M2 mounting holes (2.2 mm) — **nylon screws only** (steel next to the sensor distorts the field)

The 3V3/CLK/LOAD buses run straight on B.Cu between the pad pairs (they fit under the SMD-only sensor), with a GND pour on both layers. The silkscreen labels every pad, and the rows are distinguished by the `<CTRL` / `NEXT>` labels.

Rendered image of the top side: ![chessbit node v1 top view](../hardware/kicad/sensor-node/render-top.png)

The schematic: [hardware/kicad/sensor-node/sensor-node.kicad_sch](../hardware/kicad/sensor-node/sensor-node.kicad_sch).

### The parametric generator

From the repository root, run `make pcb-node` to regenerate the v1 PCB with [hardware/generator/generate_node_pcb.py](../hardware/generator/generate_node_pcb.py). To run the script directly, use KiCad 9's bundled Python from the `hardware/generator/` directory:

```sh
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 \
    generate_node_pcb.py --size 24 --out ../kicad/sensor-node/sensor-node.kicad_pcb
```

Options:

| Option | Default | Meaning |
|---|---|---|
| `--size` | `24` | edge of the square in mm; **minimum 24 mm** (the components do not fit below that) |
| `--sensor` | `drv5032-sot23` | push-pull sensor only; for an open-drain sensor use the `--pullups` switch of the strip variant |
| `--sensor-value` | `DRV5032FA` | value label of the sensor |
| `--out` | `../kicad/sensor-node/sensor-node.kicad_pcb` | output file |

The generator output is DRC-clean for board sizes of 24–30 mm (verified with kicad-cli 9.0.6). `--size` changes the PCB outline. Set the square pitch on the carrier during installation.

### Running DRC

After generation, from the `hardware/kicad/sensor-node/` directory:

```sh
/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli pcb drc \
    --format json --output drc.json \
    --severity-error --exit-code-violations \
    sensor-node.kicad_pcb
```

The command exits with an error code if there is a rule violation; details are in `drc.json`. In the reference output both the `violations` and the `unconnected_items` lists are empty.

### Gerber export and JLCPCB order

```mermaid
flowchart LR
    G[generate_node_pcb.py] --> P[sensor-node.kicad_pcb]
    P --> D[kicad-cli pcb drc]
    D --> E[kicad-cli pcb export gerbers + drill]
    E --> Z[gerber .zip]
    Z --> J[JLCPCB order]
```

Export from the `hardware/kicad/sensor-node/` directory:

```sh
/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli pcb export gerbers \
    --output gerbers/ sensor-node.kicad_pcb
/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli pcb export drill \
    --output gerbers/ sensor-node.kicad_pcb
cd gerbers && zip ../sensor-node-24mm-gerbers.zip *
```

The finished package is in the repo: [hardware/kicad/sensor-node/sensor-node-24mm-gerbers.zip](../hardware/kicad/sensor-node/sensor-node-24mm-gerbers.zip).

Ordering step by step:

1. [jlcpcb.com](https://jlcpcb.com) → *Order Now*, upload the zip (`sensor-node-24mm-gerbers.zip`).
2. Check the automatically detected size (24 × 24 mm) and layer count (2).
3. Use **2 layers, 1.6 mm thickness, and HASL finish**. Order the 5 × 3 array as bare panels for use with a panel stencil. D7 specifies at least 100 nodes for a full 8×8 build, including a learning panel and spares. See the [decision record](../hardware/DECISIONS.md).

### Hand assembly

Suggested order — the most delicate part first, while the PCB is still empty:

1. **U2, the 74HC165 (SOIC-16):** tin one corner pad, position the IC with tweezers, solder the corner pin, check, then the remaining pins. Use plenty of flux; remove solder bridges between pins with desoldering braid. Mind the pin 1 marking.
2. **U1, the sensor (SOT-23):** the same "tin one pad → position → remaining pins" method. **The sensor must sit exactly at the center of the crosshair** — any lateral offset of the package directly eats into the magnetic margin. The SOT-23 is not rotationally symmetric; check the orientation against the silkscreen.
3. **0603 passives:** C1–C2 (100n), C3 (1u), R1 (100k).
4. Solder the chain wires to the pad rows during installation. **Never mix v1 and v2 nodes in one chain.** A straight-across hop connects v2's 5 V to v1's GND. See [05-assembly.md](05-assembly.md#wiring-the-soldered-chain).

Quick check after assembly: measure 3V3–GND for a short with a multimeter, then bring up the chain with the firmware's `raw` command ([06-firmware.md](06-firmware.md)) — as you move a magnet over the squares, the `#` marks must follow.

## Alternative: chessbit strip v1 (strip build)

The "chessbit strip v1" is an 8-square Hall-sensor strip, one per row: one DRV5032FA per square senses the piece's magnet, and a 74HC165 shift register serializes the 8 outputs. For a large production run it means less assembly and cabling, but the strip length depends on the square size, so **a separate Gerber set is made for every square size**. The schematic: [hardware/kicad/sensor-strip/sensor-strip.kicad_sch](../hardware/kicad/sensor-strip/sensor-strip.kicad_sch) (ERC-checked, netlist matching the PCB at pad level).

### Design

A strip is 26 mm wide, with a length of square size × number of squares (400 × 26 mm at a 50 mm square). Components per strip:

- 8× DRV5032FA Hall switch (SOT-23, LCSC C140921) — omnipolar, push-pull, one per square center
- 1× 74HC165 (SOIC-16, Nexperia 74HC165D-653, LCSC C5613) — CE (pin 15) is tied to GND on the PCB
- 9× 100n decoupling capacitors (at the VCC pin of each sensor and of the register) + 1× 10u bulk capacitor
- 1× 100k pull-down resistor on the chain's DATA_IN line — because of this, the J2 connector of the last strip can simply be left empty, no termination jumper is needed
- 2× 6-pin, side-entry JST-XH (S6B-XH-A) at the two ends of the strip
- 2× grounded mounting holes (M2.5, 2.7 mm)

Rendered image of the top side: ![chessbit strip v1 top view](../hardware/kicad/sensor-strip/render-top.png)

#### Layout bands

The generator arranges the circuit into horizontal bands at fixed y coordinates (y measured from the top edge, in mm; the docstring of the [generator](../hardware/generator/generate_strip_pcb.py) is the authoritative source):

| y (mm) | Band |
|---|---|
| 5.0 | sensor row — **this falls on the centerline of the squares**, the magnet aims here |
| 9.8 | decoupling capacitors / optional pull-up resistors |
| 11.0 | 3V3 bus (B.Cu, running the full length) |
| 13.1–16.9 | sensor output channels (B.Cu, at the y height of the register pins) |
| 19.6 | GND stitching via row |
| 20.5 / 21.5 | CLK / LOAD bus (B.Cu, running the full length) |
| 22.4 / 23.2 | DATA_OUT / DATA_IN runs (F.Cu) |

There is a poured GND plane on both layers (with solid pad connection), with stitching vias at every IC and between every pair of squares. On the silkscreen, a short vertical line per square marks the magnet's target line.

#### Sensor-to-register wiring

The wiring is crossing-free by construction: S1..S4 (the half toward J1) go to the D7..D4 inputs, S5..S8 go to the D3..D0 inputs. Since D7 is the first to be shifted out of the register, the first shifted-out bit is the sensor at the J1/CTRL end. In the firmware this corresponds to the `BIT0_IS_FILE_H = True` setting if the strips are mounted with the J1 connector on the a-file side (see [06-firmware.md](06-firmware.md)).

#### Connectors

Two identical 6-pin, side-entry JST-XH connectors sit at the two ends of the strip, **on the underside of the PCB** (the sensors are on the top side, facing the bottom of the board). The pinout is in the same position on both connectors, so the same straight, 1:1-wired, pre-crimped 6P XH cable fits everywhere:

| Pin | J1 "CTRL" (toward the ESP32) | J2 "NEXT" (toward the next strip) |
|---|---|---|
| 1 | 3V3 | 3V3 |
| 2 | GND | GND |
| 3 | CLK | CLK |
| 4 | GND | GND |
| 5 | LOAD | LOAD |
| 6 | DATA_OUT | DATA_IN |

The GND pin next to CLK is intentional: in the cable the ground conductor runs next to the clock (signal integrity, [DECISIONS.md](../hardware/DECISIONS.md) D8). The chain: ESP32 → strip1.J1, strip1.J2 → strip2.J1, … the J2 of the last strip is left empty.

**Pin trimming (R2 risk):** after soldering, the THT pins of the connectors must be trimmed back to ≤ 1 mm on the top side. Every extra millimeter between the sensor and the magnet directly eats into the magnetic margin — a pin stub is exactly such a hidden height increase.

### The parametric generator

The strip is generated by the [hardware/generator/generate_strip_pcb.py](../hardware/generator/generate_strip_pcb.py) script under KiCad 9, for any square size — run it from the `hardware/generator/` directory:

```sh
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 \
    generate_strip_pcb.py --pitch 50 --out ../kicad/sensor-strip/sensor-strip.kicad_pcb
```

Options:

| Option | Default | Meaning |
|---|---|---|
| `--pitch` | `50` | square size in mm; **minimum 36 mm** (the cell's components do not fit below that) |
| `--squares` | `8` | number of squares; **must be even** (the register sits at the middle of the strip) |
| `--sensor` | `drv5032-sot23` | sensor pinout; alternative: `ah1815-sot23` |
| `--sensor-value` | `DRV5032FA` | value label of the sensor |
| `--pullups` | off | per-square 100k pull-up resistors (see below) |
| `--out` | `../kicad/sensor-strip/sensor-strip.kicad_pcb` | output file |

The generator is verified (DRC-clean) for square sizes of 40–57 mm; we make one Gerber variant per board size.

#### When is the pull-up variant needed?

Only if an open-drain output sensor is used (e.g. AH1815) — in that case the `--pullups` switch places a 100k pull-up resistor on the output of each square. The default DRV5032FA has a **push-pull CMOS** output and drives the D inputs of the 74HC165 directly: no pull-up is needed, not even as a DNP footprint ([DECISIONS.md](../hardware/DECISIONS.md) D4).

### Running DRC

After generation, from the `hardware/kicad/sensor-strip/` directory:

```sh
/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli pcb drc \
    --format json --output drc.json \
    --severity-error --exit-code-violations \
    sensor-strip.kicad_pcb
```

The command exits with an error code if there is a rule violation; details are in `drc.json`. In the reference output both the `violations` and the `unconnected_items` lists are empty.

### Gerber export and JLCPCB order

Export from the `hardware/kicad/sensor-strip/` directory:

```sh
/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli pcb export gerbers \
    --output gerbers/ sensor-strip.kicad_pcb
/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli pcb export drill \
    --output gerbers/ sensor-strip.kicad_pcb
cd gerbers && zip ../sensor-strip-pitch50-gerbers.zip *
```

Ordering step by step:

1. [jlcpcb.com](https://jlcpcb.com) → *Order Now*, upload the zip (e.g. `sensor-strip-pitch50-gerbers.zip`).
2. Check the automatically detected size (400 × 26 mm at a 50 mm square) and layer count (2).
3. Settings: **2 layers, 1.6 mm thickness (no thinner!), HASL finish, 10 pieces** — the rest can stay at default. The 1.6 mm thickness together with carrier-panel mounting cancels out the permitted bow of the long board.
4. Expected price: **~14 USD / 10 pcs** (400 × 26 mm variant) + shipping. From the second board on, JLCPCB Economic PCBA is an option for the SMT side ([DECISIONS.md](../hardware/DECISIONS.md) D7).
5. **R6 risk:** because of the extreme aspect ratio of the narrow ~400 mm board, after the instant quote the order may go to a manual engineering review (manual audit) and may even be rejected. The pre-priced fallback is the 230 mm half-strip (4-square) variant.

### Hand assembly

It is worth assembling the first prototype strips by hand (the production run already with PCBA). Suggested order — the most delicate part first, while the PCB is still empty:

1. **U9, the 74HC165 (SOIC-16):** tin one corner pad, position the IC with tweezers, solder the corner pin, check, then the remaining pins. Use plenty of flux; remove solder bridges between pins with desoldering braid. Mind the pin 1 marking.
2. **U1–U8, the sensors (SOT-23):** the same "tin one pad → position → remaining pins" method, pad by pad. The SOT-23 is not rotationally symmetric and hard to get wrong, but still check the orientation against the silkscreen.
3. **0603 passives** (C1–C9 100n, R1 100k), then the **0805 C10** (10u).
4. **J1/J2 JST-XH** last, onto the **underside** of the PCB, with the side entry facing outward. After soldering, trim the pins back to ≤ 1 mm (R2, see above).

Quick check after assembly: measure 3V3–GND for a short with a multimeter, then bring up the chain with the firmware's `raw` command ([06-firmware.md](06-firmware.md)) — as you move a magnet over the squares, the `#` marks must follow.
