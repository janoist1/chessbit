# Assembly and calibration

Choose v2 for new builds because its marker bit identifies live nodes during bring-up, even in a sensor-only build. Choose v1 if you already have boards or want the design proven in fabrication and bring-up. This guide covers both node revisions and the [strip alternative](#alternative-strip-build). See the [BOM](02-components.md), [decision log](../hardware/DECISIONS.md), and [revision record](../hardware/VERSIONS.md).

## Bench rig: single-square test BEFORE the full build

**This is the most important risk-reduction step of the project (R1).** All the magnetic margin in the design is calculated for the center (axis) of the square; 10–15 mm to the side of the center, the field drops to a fraction. The 57 mm squares strongly tempt you to set a piece down off-center, exactly where the margin is smallest.

Connect one node to the ESP32 using the five sensing signals for its revision. Set `NODE_ROWS = 1`, `NODE_COLS = 1`, `NODES_FROM_RANK8 = False`, `NODE_FIRST_IS_FILE_H = False`, and the matching `NODE_HW_REV` in `firmware/config.py`, then watch a1 with the monitor's `raw` command. If you have no node PCB, use a DRV5032FALPG (TO-92) and a 100 nF decoupling capacitor on a breadboard, with an LED or multimeter on its output. See the [wiring table](#esp32-wiring) and [sensor alternatives](02-components.md#alternatives).

Before committing to the full 64-module build:

1. Place the sensor **under the real board**, at the board's **thickest** point, with the real layer stack (wood + felt + 1 mm foam tape + housing ≈ wood + 2–3 mm air gap).
2. Test with a real piece that already has its magnet installed, and not only at the center of the square: **also place the piece in the corner of the square**.
3. If a piece at the corner fails to switch reliably, reduce the gap with a milled pocket or use a larger magnet where the square pitch permits it. See the [thick-board rule](#thick-board-rule).

**Near a 24 mm square pitch**, build a 3×3 pilot fixture at the actual pitch, gap, and materials. Check that the center square reads empty with its eight neighbors occupied, then check that it detects its own piece. Neighboring magnets can add enough field to trigger an empty square at this pitch. See the [pre-manufacture review](../hardware/VERSIONS.md#pre-manufacture-review-2026-12-05).

## Checking for hidden metal (R7)

Also before committing:

- **Board:** sweep a strong magnet across the underside of the board. Wherever it jerks or sticks, there is a staple, screw, or other steel that distorts or draws off the flux. Check the affected squares separately on the bench rig.
- **Pieces:** weighted pieces often have a steel insert in the base. Sacrifice one piece (break open its base) and see what is inside. The magnet goes in the recess *below* the insert, but the steel ring can still shunt the field, so always test a weighted piece on the bench rig.

## Installing the magnet in the pieces

One 8×3 mm NdFeB disc (N42, or N45 where available) per piece goes into the base, under the felt. 32 pieces + spares; for magnet sourcing see the [bill of materials](02-components.md#sourcing).

1. **Peel the felt** off the base, carefully so that it can be glued back.
2. **Drill the recess:** an 8.5 mm diameter, 3.5 mm deep pocket in the center of the base (0.5 mm fit clearance for the 8×3 magnet). Use a Forstner or brad-point bit, with a depth stop or a masking-tape mark. The hole must be in the **center** of the base; magnet-to-sensor alignment matters.
3. **Pole check:** every magnet must go in with the **same pole facing down**. A practical method: keep the magnet stack together and mark the same side of all the discs with a felt-tip pen, and only then separate them.
4. **Glue:** with two-part epoxy, pressing the magnet flush with the surface or slightly below it. The magnet **must not protrude**; every protruding millimeter becomes an air gap for a piece standing on the board (R2).
5. **Felt back on.** Use thin felt: layer-thickness creep (thick felt disc, protruding magnet) **halves** the magnetic margin for every 2–3 mm (R2).

**Why the same pole down, if the sensor is omnipolar?** For the DRV5032FA the polarity truly does not matter; the board would work with mixed poles as well. A uniform convention costs nothing, however, and keeps future development open: polarity-coded pieces (e.g., telling light from dark with unipolar or latch sensors) are only possible if the poles are installed with discipline now.

## Thick board rule

**Wood thicker than 10 mm** at the square center: at a total distance of 15 mm the 8×3 magnet gives only 1.35× margin, below the 2× design threshold. Two solutions (decision D3):

| Solution | Condition |
|---|---|
| 3–4 mm deep milled pocket in the underside of the board under every square center | any square size |
| 10×3 mm N42 magnet instead of 8×3 | only for squares ≥45 mm (crosstalk!) |

For squares ≤45 mm, D2 specifies 6×3 mm N42 for crosstalk margin. With thick wood, reduce the gap with a milled pocket. Near 24 mm, use the 3×3 fixture above to validate the actual magnet and gap.

## Populating the node PCBs

1. Stencil-print paste and hot-air solder the Hall switch, shift register, and passives. On v2, the stencil has no apertures under D1. See the [stencil specification](04-pcb.md#node-panels-and-stencils).
2. **v2 with LED:** after the hot-air pass, hand-solder the WS2812B 5050. Align the package chamfer with the clipped corner of the silkscreen at pad 3 (GND). Pad 1 is marked `VDD` at the opposite corner. Leave `JP1` open where an LED is fitted.
3. **Sensor-only v2:** leave D1 unpopulated and bridge `JP1` to pass LED data through. Use the same PCB and run only the five sensing conductors. v1 has neither D1 nor the LED rail.

## Carrier panel and drill template

The modules do not go directly onto the board but onto a rigid carrier panel (D9): this mechanically locks in the square-to-sensor alignment.

1. **Material:** 4–6 mm MDF or plywood, cut to the size of the cavity under the board.
2. **Template:** mark all 64 square centers from a single CAD template at the exact square pitch. If screwing down v1 nodes, mark their two M2 holes (H1–H2, 2.2 mm) from the same template, ±6.4 mm horizontally from center and 9.0 mm above center. See the [v1 PCB generator](../hardware/generator/generate_node_pcb.py).
3. **Reference lines:** mark the lines of the square grid relative to the edge of the board before fixing anything.

## Mounting the node modules

- **Sensor facing up**, with the center of the PCB aligned to the center of the square.
- **v2 has no mounting holes.** The only supported mounting method is 1 mm double-sided foam tape on the carrier.
- **v1** supports 1 mm double-sided foam tape or nylon M2 screws. Steel near the sensor distorts the magnetic field (R7).
- Trim any soldered wire ends that protrude above the board to ≤1 mm (layer-thickness creep, R2).

## Wiring: the soldered chain

> **Never mix v1 and v2 nodes in one chain.** A straight-across connection joins v2's 5 V to v1's GND. Read the revision on the silkscreen and use the [matching pad order](03-electronics.md#pad-row-pinout).

Each hop uses **five conductors on v1 or sensor-only v2** and **seven on v2 with LEDs** within each rank. Match the pad numbers from one node's NEXT row to the following node's CTRL row. In a sensor-only v2 build wire pads 1, 4, 5, 6, and 7. In a v2 LED build, keep the 5 V segments separate at rank boundaries and provide each rank with its own protected feed. See the [power wiring](03-electronics.md#power) and [revision record](../hardware/VERSIONS.md).

```mermaid
flowchart LR
    ESP32 -->|"Sensing wires<br/>100 Ω on each of CLK and LOAD at ESP32"| A["Module 1 · CTRL"]
    A2["Module 1 · NEXT"] --> B["Module 2 · CTRL"]
    B2["Module 2 · NEXT"] --> C["… · CTRL"]
    C2["… · NEXT"] --> H["Module 64 · CTRL"]
    H2["Module 64 · NEXT"] -.-> X["left open<br/>(the built-in 100k pull-down terminates DS)"]
```

Procedure:

1. **Cut the wires to length.** Allow one square pitch plus 2–3 cm of slack per conductor, and a little more for the turns between rows. Use AWG 24–26 wire and a separate color per signal.
2. **Solder in a serpentine.** Run the first row left to right, the next right to left, and repeat (`NODE_SERPENTINE = True`).
3. **Check continuity after each row with power off.** Verify that 3V3, GND, CLK, and LOAD reach every node, DATA is continuous between neighbors, and 3V3 is clear of GND. On a v2 LED build, check the LEDDATA hops, verify that 5 V is clear of 3V3 and GND, and check isolation between rank feeds with the feeds disconnected.
4. **Connect the five sensing wires from the ESP32 to node 1's CTRL row.** Both revisions require two 100 Ω series resistors, one on CLK and one on LOAD, at the **ESP32 end**. For long runs, twist CLK with a spare GND wire. On a v2 LED build, connect LEDDATA from the 5 V-powered master-side buffer to node 1's CTRL row.
5. **The NEXT row of the last (64th) module stays open.** The 100 k pull-down resistor built into the module terminates the `DS` input; no termination wire or jumper is needed.

On the full ~4 m soldered chain, run SPI at 1 MHz; if it is unstable, drop back to 250–500 kHz. Never go above 4 MHz (see [firmware](06-firmware.md)).

### ESP32 wiring

Select `BOARD = "esp32-devkitc"` in `firmware/config.py` for the GPIOs below. For other controller profiles, see [firmware/config.py](../firmware/config.py).

| ESP32 pin | Function |
|---|---|
| GPIO18 | CLK (SCK) → 74HC165 `CP` on every module |
| GPIO19 | MISO ← DATA from the CTRL row of module 1 (74HC165 `Q7`) |
| GPIO5 | LOAD (`/PL`) → every module |
| GPIO23 | MOSI; not used by the chain, but must be allocated for hardware SPI |
| 3V3, GND | sensing supply and common ground |

## First power-up and setting up the mapping

For v2 with LEDs, verify the protected 5 V feeds and the hardware thermal cutoff before powering the LEDs in a closed board. The closed-cavity thermal budget remains open. See [power](03-electronics.md#power) and the [pre-manufacture review](../hardware/VERSIONS.md#pre-manufacture-review-2026-12-05).

1. **Firmware:** install MicroPython ≥ 1.22, set `CHAIN_MODE = "node"` and select `NODE_HW_REV = 1` for v1 (the default) or `2` for v2. Set `NODE_ROWS` and `NODE_COLS` if the board differs from 8×8. Upload `main.py`, `config.py`, and `lib/` as described in the [firmware guide](06-firmware.md).
2. **Start the monitor:** `python3 tools/monitor.py /dev/tty.usbserial-0001 115200` (substitute the port as appropriate; see [`tools/monitor.py`](../tools/monitor.py)). After power-up a `{"ev": "boot", ...}` JSON line arrives; with an empty board the `board is not in the start position` warning is normal.
3. **SPI check (R4):** if the image read appears "rotated" by one bit (every square shifted by one along the chain), the documented fallback is switching SPI mode 2 → mode 0: set `SPI_POLARITY = 0` in `config.py`, and keep `SPI_BAUD` ≤ 2 MHz.
4. **Tuning the mapping:** place **a single** piece on a known square (e.g., a1) and type the `raw` command into the monitor; you get an ASCII board of the raw occupancy. Set the node flags in [`firmware/config.py`](../firmware/config.py) according to what you see:

   | Symptom in the `raw` output | Flag to set |
   |---|---|
   | Rows reversed: the piece placed on a1 shows up on rank 8 | `NODES_FROM_RANK8` |
   | Columns mirrored: shows up on h1 instead of a1 | `NODE_FIRST_IS_FILE_H` |
   | Every second row mirrored | toggle `NODE_SERPENTINE` (default `True`, serpentine wiring) |

   For a chain starting at a1 and running toward the h-file, set `NODE_SERPENTINE = True`, `NODES_FROM_RANK8 = False`, and `NODE_FIRST_IS_FILE_H = False`. The checked-in configuration starts on rank 8.
5. **Square-by-square check:** walk a magnetic piece across all 64 squares; `raw` must show occupancy on every square. For a missing ("dead") square, suspect layer thickness, hidden metal, a cold solder joint in the chain (continuity check!), or sensor unit-to-unit spread (R3: the switching threshold varies between 1.5 and 4.8 mT, so a good result measured on a few sensors does not justify relaxing the design rules).
6. **Start-position detection:** set up the full start position. With the `AUTO_NEWGAME` setting the firmware recognizes it (`newgame` event), and from then on every move produces a `move` event with `uci` + `fen` fields. Expected latency: in the worst case ~200 ms until detection (sensor sampling ~75 ms + 125 ms debounce), plus 300 ms settle time until the move is committed (`COMMIT_DELAY_MS`).
7. **Console commands** from the monitor: `fen`, `board`, `raw`, `undo`, `sync`, `reset`, `promote <qrbn>` (pawn promotion defaults to the queen).

## Alternative: strip build

A board built with 8-square strips ([components](02-components.md#bom--strip-build-alternative)) follows the same process, with the following differences:

- **Mounting:** the strip has M2.5 holes at both ends (H1–H2, 2.7 mm); use M2 screws + washers or foam tape, sensors facing up. The connectors are on the underside of the strip, with the legs trimmed to ≤1 mm (R2). The sensor row (5.0 mm from the top edge of the strip) must fall on the line of the square centers; the hole positions can be derived from the pitch parameter of the [strip generator](../hardware/generator/generate_strip_pcb.py).
- **Cabling instead of soldering:** use identical straight 1:1 pre-assembled 6P JST XH cables everywhere; the J1 "CTRL" and J2 "NEXT" pinouts are the same: 1=3V3, 2=GND, 3=CLK, 4=GND, 5=LOAD, 6=DATA (J1: DATA_OUT toward the ESP32, J2: DATA_IN from the next strip). Order: ESP32 → strip 1 J1 with the long (30–50 cm) cable, then strip n J2 → strip n+1 J1 with the short cables (7 links); J2 of strip 8 stays open (the 100 k pull-down terminates here too).
- **Space at the edges (R10):** the side-entry XH connector + cable needs about 9–10 mm of depth at the board's rim. If that much room is not available, the documented fallback is the JST PH 2.0 mm (6P) with thinner wire.
- **Firmware:** `CHAIN_MODE = "strip"` and `NUM_STRIPS` in [`config.py`](../firmware/config.py); the mapping-tuning symptoms are the same, but with the strip flags: `STRIPS_FROM_RANK8` (rows reversed), `BIT0_IS_FILE_H` (columns mirrored; with the strip v1 PCB `True` is the normal case if J1 is on the a-file side), `SERPENTINE` (every second strip mounted rotated by 180°).
