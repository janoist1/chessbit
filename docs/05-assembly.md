# Assembly and calibration

Installing the node modules under an existing wooden board, step by step: bench rig, magnets in the pieces, carrier panel with drill template, mounting the modules, the soldered wire chain, first power-up, and setting up the square mapping. Component sourcing is covered in the [bill of materials](02-components.md), the background of the decisions and the R1–R10 risks in the [decision log](../hardware/DECISIONS.md). The steps that differ for the strip build are summarized in the [subsection](#alternative-strip-build) at the end of this chapter.

## Bench rig: single-square test BEFORE the full build

**This is the most important risk-reduction step of the project (R1).** All the magnetic margin in the design is calculated for the center (axis) of the square; 10–15 mm to the side of the center, the field drops to a fraction. The 57 mm squares strongly tempt you to set a piece down off-center, exactly where the margin is smallest.

With the node build the bench rig is simpler than ever: **a single node module + ESP32**, and you are done. Connect the module's five CTRL pads to the ESP32 (see the [wiring table](#esp32-wiring) below), set `NODE_ROWS = 1` and `NODE_COLS = 1` in [`firmware/config.py`](../firmware/config.py), then watch square a1 with the monitor's `raw` command. If you do not even have a PCB at hand, the traditional route works too: a DRV5032FALPG (TO-92, hand-solderable; see [alternatives](02-components.md#alternatives)) + 100 nF decoupling on a breadboard, with an LED or a multimeter on its output.

Before committing to the full 64-module build:

1. Place the sensor **under the real board**, at the board's **thickest** point, with the real layer stack (wood + felt + 1 mm foam tape + housing ≈ wood + 2–3 mm air gap).
2. Test with a real piece that already has its magnet installed, and not only at the center of the square: **also place the piece in the corner of the square**.
3. If the piece placed in the corner does not switch reliably: you need a larger magnet (10×3 mm) or a milled pocket BEFORE committing to the full board. The 12×1 mm steel flux concentrator disc seen in older projects is an unproven experiment for a retrofit (it may even draw the field away from the sensor); do not rely on it.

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

For squares ≤45 mm, 6×3 N42 is the default anyway (crosstalk margin); there, with thick wood, only the milled pocket remains.

## Carrier panel and drill template

The modules do not go directly onto the board but onto a rigid carrier panel (D9): this mechanically locks in the square-to-sensor alignment.

1. **Material:** 4–6 mm MDF or plywood, cut to the size of the cavity under the board.
2. **Drill template for the square centers:** mark all 64 square centers and the per-module mounting holes from **a single** CAD template, exactly matching the square pitch, so that the error does not accumulate. On the node module the sensor sits at the exact center of the PCB (marked by a silkscreen crosshair); on the 24 mm panel the two M2 holes (H1–H2, 2.2 mm) are ±6.4 mm horizontally from the center and 9.0 mm above the center vertically; the exact positions can be derived from the [PCB generator](../hardware/generator/generate_node_pcb.py).
3. **Reference lines:** mark the lines of the square grid relative to the edge of the board before fixing anything.

## Mounting the node modules

- **Sensor (crosshair) facing up**, with the crosshair on the square center.
- Fix with **nylon M2 screws** or with adhesive / 1 mm double-sided foam tape. **Steel screws are FORBIDDEN** next to the sensor; they distort or draw off the magnetic field (the same principle as with hidden metal, R7).
- Wire ends soldered into the pad rows and the optional pin header legs must be trimmed to ≤1 mm (layer-thickness creep, R2).

## Wiring: the soldered chain

Every module carries two 5-pad solder rows with identical assignment (top to bottom, 2.54 mm pitch):

| Pad | Signal | Note |
|---|---|---|
| 1 | 3V3 | power, passes through every module |
| 2 | GND | ground, passes through every module |
| 3 | CLK | common clock (74HC165 `CP`) |
| 4 | LOAD | common latch (74HC165 `/PL`) |
| 5 | DATA | left "CTRL" row: `Q7` output toward the master · right "NEXT" row: `DS` input from the next module |

Between adjacent modules the five pads are connected **1:1**: the NEXT row of module n → the CTRL row of module n+1, signal to signal in the same order. There is no crossover; the DATA direction follows from the roles of the two rows.

```mermaid
flowchart LR
    ESP32 -->|"5 wires<br/>47–100 Ω on the CLK and LOAD lines"| A["Module 1 · CTRL"]
    A2["Module 1 · NEXT"] --> B["Module 2 · CTRL"]
    B2["Module 2 · NEXT"] --> C["… · CTRL"]
    C2["… · NEXT"] --> H["Module 64 · CTRL"]
    H2["Module 64 · NEXT"] -.-> X["left open<br/>(the built-in 100k pull-down terminates DS)"]
```

Procedure:

1. **Cut the wires to length:** 5 wires per link, each wire's length ≈ the square pitch + 2–3 cm allowance; a little more for the row-change (turn) links. An 8×8 board needs 63 links × 5 wires ≈ 12 m of wire (AWG 24–26). **Use a separate color per signal**; troubleshooting depends on it.
2. **Solder row by row, in a serpentine:** the modules of row 1 left to right, row 2 right to left, and so on; the chain snakes (this is the firmware default: `NODE_SERPENTINE = True`). Always from the NEXT row of module n to the CTRL row of module n+1, 5 pads 1:1.
3. **Continuity check after every row:** with a multimeter verify that 3V3, GND, CLK, and LOAD run through the whole row, that DATA is continuous between neighbors, and that there is no short between 3V3 and GND. Measured row by row, a fault narrows down to eight modules; hunting for it in the finished 64-module chain is far more painful.
4. **ESP32 → CTRL row of module 1** with five wires (a longer run is allowed). Place the 47–100 Ω series resistors in the CLK and LOAD lines at the **ESP32 end**. For long runs, twist the CLK with a spare GND wire.
5. **The NEXT row of the last (64th) module stays open.** The 100 k pull-down resistor built into the module terminates the `DS` input; no termination wire or jumper is needed.

On the full ~4 m soldered chain, run SPI at 1 MHz; if it is unstable, drop back to 250–500 kHz. Never go above 4 MHz (see [firmware](06-firmware.md)).

### ESP32 wiring

ESP32 DevKitC wiring (the defaults of [`firmware/config.py`](../firmware/config.py)):

| ESP32 pin | Function |
|---|---|
| GPIO18 | CLK (SCK) → 74HC165 `CP` on every module |
| GPIO19 | MISO ← DATA from the CTRL row of module 1 (74HC165 `Q7`) |
| GPIO5 | LOAD (`/PL`) → every module |
| GPIO23 | MOSI; not used by the chain, but must be allocated for hardware SPI |
| 3V3, GND | power for the chain |

## First power-up and setting up the mapping

1. **Firmware:** MicroPython ≥ 1.22 on the ESP32, then copy `main.py`, `config.py`, and the `lib/` directory over (e.g., `mpremote cp main.py config.py :` and `mpremote cp -r lib :`, or Thonny). On the host, the tests can be run beforehand: `cd firmware && python3 -m unittest discover -s tests` (41 tests). Keep `CHAIN_MODE = "node"` in `config.py` (this is the default); for a board that is not 8×8, set `NODE_ROWS` / `NODE_COLS`; the firmware handles any rows×columns size without new hardware.
2. **Start the monitor:** `python3 tools/monitor.py /dev/tty.usbserial-0001 115200` (substitute the port as appropriate; see [`tools/monitor.py`](../tools/monitor.py)). After power-up a `{"ev": "boot", ...}` JSON line arrives; with an empty board the `board is not in the start position` warning is normal.
3. **SPI check (R4):** if the image read appears "rotated" by one bit (every square shifted by one along the chain), the documented fallback is switching SPI mode 2 → mode 0: set `SPI_POLARITY = 0` in `config.py`, and keep `SPI_BAUD` ≤ 2 MHz.
4. **Tuning the mapping:** place **a single** piece on a known square (e.g., a1) and type the `raw` command into the monitor; you get an ASCII board of the raw occupancy. Set the node flags in [`firmware/config.py`](../firmware/config.py) according to what you see:

   | Symptom in the `raw` output | Flag to set |
   |---|---|
   | Rows reversed: the piece placed on a1 shows up on rank 8 | `NODES_FROM_RANK8` |
   | Columns mirrored: shows up on h1 instead of a1 | `NODE_FIRST_IS_FILE_H` |
   | Every second row mirrored | toggle `NODE_SERPENTINE` (default `True`, serpentine wiring) |

   The defaults (`NODE_SERPENTINE = True`, `NODES_FROM_RANK8 = False`, `NODE_FIRST_IS_FILE_H = False`) hold for the case where module 1, connected to the ESP32, sits under square a1, the chain runs along rank 1 toward the h-file, then snakes upward, reversing direction on each rank.
5. **Square-by-square check:** walk a magnetic piece across all 64 squares; `raw` must show occupancy on every square. For a missing ("dead") square, suspect layer thickness, hidden metal, a cold solder joint in the chain (continuity check!), or sensor unit-to-unit spread (R3: the switching threshold varies between 1.5 and 4.8 mT, so a good result measured on a few sensors does not justify relaxing the design rules).
6. **Start-position detection:** set up the full start position. With the `AUTO_NEWGAME` setting the firmware recognizes it (`newgame` event), and from then on every move produces a `move` event with `uci` + `fen` fields. Expected latency: in the worst case ~200 ms until detection (sensor sampling ~75 ms + 125 ms debounce), plus 300 ms settle time until the move is committed (`COMMIT_DELAY_MS`).
7. **Console commands** from the monitor: `fen`, `board`, `raw`, `undo`, `sync`, `reset`, `promote <qrbn>` (pawn promotion defaults to the queen).

## Alternative: strip build

A board built with 8-square strips ([components](02-components.md#bom--strip-build-alternative)) follows the same process, with the following differences:

- **Mounting:** the strip has M2.5 holes at both ends (H1–H2, 2.7 mm); use M2 screws + washers or foam tape, sensors facing up. The connectors are on the underside of the strip, with the legs trimmed to ≤1 mm (R2). The sensor row (5.0 mm from the top edge of the strip) must fall on the line of the square centers; the hole positions can be derived from the pitch parameter of the [strip generator](../hardware/generator/generate_strip_pcb.py).
- **Cabling instead of soldering:** use identical straight 1:1 pre-assembled 6P JST XH cables everywhere; the J1 "CTRL" and J2 "NEXT" pinouts are the same: 1=3V3, 2=GND, 3=CLK, 4=GND, 5=LOAD, 6=DATA (J1: DATA_OUT toward the ESP32, J2: DATA_IN from the next strip). Order: ESP32 → strip 1 J1 with the long (30–50 cm) cable, then strip n J2 → strip n+1 J1 with the short cables (7 links); J2 of strip 8 stays open (the 100 k pull-down terminates here too).
- **Space at the edges (R10):** the side-entry XH connector + cable needs about 9–10 mm of depth at the board's rim. If that much room is not available, the documented fallback is the JST PH 2.0 mm (6P) with thinner wire.
- **Firmware:** `CHAIN_MODE = "strip"` and `NUM_STRIPS` in [`config.py`](../firmware/config.py); the mapping-tuning symptoms are the same, but with the strip flags: `STRIPS_FROM_RANK8` (rows reversed), `BIT0_IS_FILE_H` (columns mirrored; with the strip v1 PCB `True` is the normal case if J1 is on the a-file side), `SERPENTINE` (every second strip mounted rotated by 180°).
