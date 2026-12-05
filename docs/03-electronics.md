# Electronics and wiring

The primary build uses one chessbit node per square, with soldered wires between neighbors. **Use node v2 for new builds** for its live-node marker. Use node v1 if you already have boards or want the design proven in fabrication and bring-up. The 8-square [strip build](#alternative-strip-build-chessbit-strip-v1) remains an alternative. See the [architecture](01-architecture.md) and [revision record](../hardware/VERSIONS.md).

## Module circuit

Both revisions share the sensing circuit. The [BOM](02-components.md) lists the parts for each revision.

| Ref | Qty | Part | Notes |
|---|---|---|---|
| U1 | 1 | DRV5032FADBZR Hall switch (SOT-23, LCSC C140921) | at the exact center of the PCB, active-low and push-pull |
| U2 | 1 | 74HC165D,653 (SOIC-16, LCSC C5613) | D7 reads the sensor. D0 is grounded on v1 and tied to 3V3 on v2. D1–D6 and CE are grounded on both. |
| C1–C2 | 2 | 100 nF X7R (0603, C1591) | decoupling at the VCC pins of the sensor and the register |
| C3 | 1 | 1 µF X5R (0603) | per-module bulk capacitor for the sensor's asynchronous sampling pulses |
| R1 | 1 | 100 kΩ (0603, C25803) | pull-down on the chain's DATA_IN (DS) input — present on every module |
| J1–J2 | 2 | Solder pad rows, 2.54 mm pitch | Five positions on v1, seven on v2 |

Key points:

- **100k pull-down on DATA_IN on every module:** the last module's NEXT row simply stays unconnected, no termination is needed.
- **There is NO pull-up resistor on the sensor output** (the DRV5032FA is push-pull CMOS). The module has no pull-up variant; for an open-drain sensor (e.g. AH1815), use the strip variant's `--pullups` switch — see [`hardware/generator/generate_strip_pcb.py`](../hardware/generator/generate_strip_pcb.py).
- v2 adds a separate 5 V LED rail, an optional WS2812B 5050 (D1), its 100 nF decoupling capacitor (C4), and the `JP1` bypass. v1 carries only the 3V3 sensing supply.

```mermaid
flowchart LR
    JL["J1 CTRL<br>DATA toward the ESP32"]
    JR["J2 NEXT<br>DATA from the next node"]
    S["U1 DRV5032FA<br>(at the center of the PCB)"]
    U2["U2 74HC165<br>D0: GND on v1, 3V3 on v2"]
    R1["R1 100k pull-down"]
    S -->|"D7"| U2
    U2 -->|"Q7"| JL
    JR -->|"DS"| U2
    R1 --- JR
    JL ---|"3V3 · GND · CLK · LOAD bus passes through"| JR
```

## Pad row pinout

> **Never mix v1 and v2 nodes in one chain.** A straight-across connection joins v1's GND to v2's 5 V at pad 2. Check the revision printed on every PCB before soldering.

Both edge rows on a node use the same pad order, numbered from top to bottom as viewed from the component side. The silkscreen identifies the CTRL and NEXT rows.

| Pad | Node v1 | Node v2 |
|---|---|---|
| 1 | 3V3 | 3V3 |
| 2 | GND | 5V |
| 3 | CLK | LEDDATA (marked `LED`) |
| 4 | LOAD | GND |
| 5 | DATA | CLK |
| 6 | — | DATA |
| 7 | — | LOAD |

- **CTRL (J1)** faces the ESP32. DATA is the 74HC165 Q7 output. On v2, LEDDATA is the LED data input.
- **NEXT (J2)** faces the next node. DATA is the 74HC165 DS input with a 100 kΩ pull-down. On v2, LEDDATA is the LED data output.
- **Sensor-only v2** uses pads 1, 4, 5, 6, and 7. Leave D1 unpopulated, bridge `JP1` so LED data passes through, and leave pads 2 (5V) and 3 (LEDDATA) unwired. Use the same v2 PCB for either build.

## 74HC165 pinout (SOIC-16) on the module

| Pin | Signal | Function | Connection on the module |
|---|---|---|---|
| 1 | /PL | parallel load (latch) | LOAD bus (v1 pad 4, v2 pad 7) |
| 2 | CP | clock | CLK bus (v1 pad 3, v2 pad 5) |
| 3–5 | D4–D6 | parallel input | **tied to GND on the PCB** |
| 6 | D7 | parallel input (first bit shifted out) | U1 sensor output |
| 7 | /Q7 | inverted serial output | not connected |
| 8 | GND | ground | GND |
| 9 | Q7 | serial output | CTRL DATA (v1 pad 5, v2 pad 6) |
| 10 | DS | serial input | NEXT DATA (v1 pad 5, v2 pad 6) with 100 kΩ pull-down |
| 11 | D0 | parallel input (last bit shifted out) | GND on v1, 3V3 marker on v2 |
| 12–14 | D1–D3 | parallel input | **tied to GND on the PCB** |
| 15 | /CE | clock enable | **hard-tied to GND** |
| 16 | VCC | supply | 3V3 + 100 nF decoupling |

## Chaining the modules (soldered serpentine chain)

Join adjacent nodes with AWG 24–26 soldered wire about one square pitch long plus slack. Use one color per signal. Each hop within a rank uses five conductors on v1 or sensor-only v2, and seven on v2 with LEDs. At an LED rank boundary, carry the sensing signals, common ground, and LED data onward and feed 5 V separately to the next rank. See [power](#power).

The chain traverses the board in a serpentine: the even rows are wired in reverse square order, so the row-change link is also only ~1 square long.

```mermaid
flowchart TB
    E["ESP32 DevKitC"]
    R1["Module row 1: 1 → 2 → … → 8"]
    R2["Module row 2: 16 ← 15 ← … ← 9 (reversed)"]
    R3["Module row 3: 17 → 18 → … → 24"]
    RX["… serpentine continues …"]
    L["last (64th) module:<br>NEXT row unconnected<br>(the 100k pull-down terminates it)"]
    E -->|"Sensing connection<br>100 Ω in series on CLK and LOAD at ESP32"| R1
    R1 --> R2
    R2 --> R3
    R3 -.-> RX
    RX -.-> L
```

Rules:

- The ESP32's sensing wires go to the **CTRL** pad row of node 1. Use the GPIO table below for the chosen revision.
- Connect each **NEXT** row to the following node's **CTRL** row, matching pad numbers for the conductors in use. Keep the 5 V feeds separate by rank on a v2 LED build.
- The **last module's NEXT row stays unconnected** — the 100k pull-down on the module terminates DS.
- The 3V3, GND, CLK, and LOAD lines pass through every node. Sensing DATA steps toward the ESP32, from Q7 to the preceding node's DS and from node 1's Q7 to the ESP32's MISO. LED data on v2 steps in the other direction.

Because every module is identical, a board of **any rows × columns size** (6×6, 8×8, 10×10) can be built without new hardware — in the firmware, the `NODE_ROWS` / `NODE_COLS` / `NODE_SERPENTINE` / `NODES_FROM_RANK8` / `NODE_FIRST_IS_FILE_H` switches describe the layout ([`firmware/config.py`](../firmware/config.py), mapping: `build_node_map` in [`firmware/lib/board_state.py`](../firmware/lib/board_state.py)). A per-row collector-module (sub-master) variant was examined and rejected: it would save only ~4 USD per board (a 74HC165 costs 0.06 USD), at the price of a second module type and star-point cabling.

### Readout protocol

Both revisions shift **one byte per node**, with sensor bit 7 first. On v1, `0x80` means empty and `0x00` means occupied or dead, so an arbitrary frame cannot reveal the chain length. On v2, the high D0 marker gives `0x81` for empty and `0x01` for occupied. A dead, unpowered, or unclocked node yields `0x00`. Set `NODE_HW_REV` to `1` for v1 (the default) or `2` for v2. A 64-node scan takes about 0.5 ms at 1 MHz in SPI mode 2. See the [firmware configuration and byte format](06-firmware.md#node-byte-format-and-chain-length).

## ESP32 DevKitC wiring

Fit **two mandatory 100 Ω series resistors at the ESP32 end**, one on CLK and one on LOAD. They apply to both node revisions. The table uses the `esp32-devkitc` profile. Select the profile for your controller in [firmware/config.py](../firmware/config.py), which ships with `ttgo-t7-v14` selected.

| ESP32 DevKitC pin | Signal | Node v1 CTRL pad | Node v2 CTRL pad | Strip cable pin | Notes |
|---|---|---|---|---|---|
| GPIO18 | CLK (SCK) | 3 | 5 | 3 | **100 Ω series resistor** at the ESP32 |
| GPIO19 | MISO ← DATA | 5 | 6 | 6 | 74HC165 Q7 from the first node or strip |
| GPIO5 | LOAD (/PL) | 4 | 7 | 5 | **100 Ω series resistor** at the ESP32. A ~1–2 µs LOW pulse latches. |
| GPIO23 | MOSI | — | — | — | Assign for hardware SPI, leave unwired to the chain |
| 3V3 | supply | 1 | 1 | 1 | from the DevKitC's 3.3 V regulator |
| GND | ground | 2 | 4 | 2 and 4 | common return |

## Power

The DevKitC's USB supply powers the 3V3 sensing chain on both revisions. On v1 this is the only rail. Leave 5V and LEDDATA unwired on sensor-only v2:

- **64 DRV5032FA:** 64 × 1.6 µA ≈ **0.1 mA** on average. When sampling, each sensor draws ~2.7 mA for ~40 µs; the pulses of the 64 sensors are unsynchronized, and the per-module 1 µF bulk capacitor plus the 100 nF decoupling capacitors absorb them.
- **64 74HC165:** static CMOS consumption, on the order of µA — negligible.
- **ESP32 DevKitC:** by far the dominant consumer (on the order of a few tens of mA, with peaks of several hundred mA during Wi-Fi transmission). The 500 mA USB budget is still ample, and the chain's load disappears in the rounding error.

For **v2 with LEDs**, plan the separate 5 V supply and the closed-cavity thermal budget before powering a full board:

- **Protected feed per rank.** Feed each rank's 5 V segment separately and keep the 5 V conductor open between ranks. Keep GND common. Injecting at eight points on a continuous 5 V bus still allows the full load to flow through one section. Use a 5 V-powered 74HCT buffer at the master for LEDDATA and define powered-off behavior for CLK, LOAD, MISO, and LEDDATA.
- **Hardware thermal cutoff.** At full white, 64 LEDs can consume 19.2 W inside the closed cavity. Qualify the temperature in the actual enclosure and provide a hardware cutoff on the LED rail. A WS2812 holds its last frame if the controller crashes. See the [pre-manufacture review](../hardware/VERSIONS.md#pre-manufacture-review-2026-12-05).

## Signal integrity

- **SPI mode 2 (polarity=1, phase=0), 1 MHz, MSB-first.** Mode 2 samples the preloaded Q7 bit before the first shift edge — there is no start/sample race condition. At 1 MHz there is ~3.5× margin over the ~140 ns worst-case (wire + tpd) delay of the ~4 m chain.
- **Practical ceiling on the ~4 m total-length soldered chain: 1 MHz nominal; if it is unstable, drop back to 250–500 kHz** (`SPI_BAUD` in [`firmware/config.py`](../firmware/config.py)). **Never above 4 MHz** — moreover, the 74HC165's 3.3 V timing data is only interpolated (the datasheets characterize 2/4.5/6 V), so the clock cannot be raised "based on measurement" either.
- **Documented fallback mode:** if bit rotation shows up in the image (the mode is master-dependent, see R4 in [01-architecture.md](01-architecture.md)), switch to mode 0 (polarity=0, phase=0), at 2 MHz at most — `SPI_POLARITY` / `SPI_PHASE` in [`firmware/config.py`](../firmware/config.py).
- **On long runs, twist CLK with a spare GND conductor** to keep a return path close to the clock.
- **Keep the 100 Ω source resistors on CLK and LOAD.** They damp reflections that otherwise double-clock the chain and shift the byte alignment. Lowering the clock rate alone cannot rule out ringing, which follows the output edge rate.
- Check at bring-up: the `raw` console command (see [`firmware/main.py`](../firmware/main.py)) can request a raw occupancy image to verify the mapping and the bit order.

## Alternative: strip build (chessbit strip v1)

For a larger run, one 8-square strip per row can be used instead of per-square modules: 8× DRV5032FA + 1× 74HC165 + 9× 100 nF + 10 µF + 100k DS pull-down on one long PCB, with a 6-pin JST XH connector at each end (J1 "CTRL", J2 "NEXT"). Less soldering and cabling, at the price of needing a separate Gerber set per square pitch (details: [04-pcb.md](04-pcb.md)). In the firmware it goes with `CHAIN_MODE = "strip"` and the `NUM_STRIPS` / `STRIPS_FROM_RANK8` / `BIT0_IS_FILE_H` / `SERPENTINE` switches.

Key points (the principles shared with the module — CE tied to GND, DS pull-down, no pull-up — apply here too):

- **The sensor → D input wiring is crossing-free:** S1…S4 (the half nearer J1) go to inputs D7…D4, and S5…S8 to D3…D0. The first bit shifted out (D7) is therefore the sensor at the J1/"CTRL" end — in the firmware this is `BIT0_IS_FILE_H = True` if the strips are installed with J1 toward the a-file.
- **The chain consists of pre-crimped cables:** ESP32 → strip 1 J1; each strip's J2 to the next strip's J1; the last strip's J2 is left free. Cable lengths: 10–15 cm between strips, 30–50 cm for the ESP32 → strip 1 run.
- Both connectors have the same pinout, so **every cable is the same straight, 1:1-wired, pre-crimped 6P XH cable** — there is no crossed variant:

| Pin | Signal | Notes |
|---|---|---|
| 1 | 3V3 | power bus runs through every strip |
| 2 | GND | |
| 3 | CLK | 74HC165 CP; **pin 4's GND runs next to it** (signal integrity) |
| 4 | GND | shield return next to CLK |
| 5 | LOAD | 74HC165 /PL, HIGH at idle |
| 6 | DATA | on J1 DATA_OUT (Q7, toward the ESP32), on J2 DATA_IN (DS, from the next strip) |

## What NOT to do

- **Mount v2 with foam tape.** For v1, use foam tape or nylon screws in the M2 holes. Steel near the sensor distorts the magnetic field.
- **Do not connect the last module's NEXT row to anything** — the 100k pull-down on the module terminates DS, done. (Same for strips: the last strip's J2 stays empty, no jumper is needed.)
- **Do not toggle /CE (pin 15)** — it is hard-tied to GND on the PCB and stays that way; gating it is only a source of clock glitches.
- **Keep the D inputs at their designed levels.** D1–D6 are grounded on both revisions. D0 is grounded on v1 and tied to 3V3 on v2. A floating CMOS input picks up noise.
- **Do not put pull-ups on the sensor outputs** — the DRV5032FA is push-pull, a pull-up would only waste current and space.
- **Do not raise the SPI clock** above 1 MHz "because it works anyway" — on the long soldered chain there is more room to go down (250–500 kHz), and 4 MHz is a hard ceiling (the 3.3 V register data is interpolated).
- **Keep 5 V on the dedicated v2 LED rail.** The sensing chain and ESP32 GPIOs use 3.3 V.
- **Do not power-gate the sensors** — at 1.6 µA there is nothing to save, while the settling time is a documented failure mode (see [01-architecture.md](01-architecture.md)).
- For the strip build, additionally: **do not order the 5-pin S5B-XH-A (C263757)** instead of the 6-pin S6B-XH-A; **do not use a crossed or reversed cable** (only straight 1:1, same-direction, pre-crimped 6P XH); **do not leave the connector pins longer than 1 mm** — every extra mm of air gap halves the magnetic margin (R2).

## Related documents

- [01-architecture.md](01-architecture.md) — system architecture, rationale for the decisions, risks (R1–R10)
- [04-pcb.md](04-pcb.md) — PCB generation, DRC, Gerber, ordering, assembly
- [`hardware/DECISIONS.md`](../hardware/DECISIONS.md) — decision log
- [`hardware/bom.csv`](../hardware/bom.csv) — full bill of materials (node/strip/shared rows)
- [`hardware/generator/generate_node_pcb.py`](../hardware/generator/generate_node_pcb.py) — module PCB generator (circuit, pad rows, protocol in the docstring)
- [`hardware/generator/generate_strip_pcb.py`](../hardware/generator/generate_strip_pcb.py) — strip PCB generator (alternative build)
- [`firmware/config.py`](../firmware/config.py) — pinout, mode and SPI settings
