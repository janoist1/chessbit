# Electronics and wiring

This document describes the circuit of the per-square "chessbit node v1" sensor module, the soldered chaining of the modules, and the ESP32 DevKitC wiring, together with the power and signal integrity rules. The primary build is **one small PCB of its own under every square** (the module), with soldered wires between neighbors — there are no connectors. The earlier 8-square strip build remains a supported alternative for larger runs, see [below](#alternative-strip-build-chessbit-strip-v1). The system-level overview is in [01-architecture.md](01-architecture.md), and the rationale for the decisions is in [`hardware/DECISIONS.md`](../hardware/DECISIONS.md).

## Module circuit (chessbit node v1)

Contents of one module (full list with LCSC numbers: [`hardware/bom.csv`](../hardware/bom.csv)):

| Ref | Qty | Part | Notes |
|---|---|---|---|
| U1 | 1 | DRV5032FADBZR Hall switch (SOT-23, LCSC C140921) | at the exact center of the PCB, marked by a silkscreen crosshair; active-low, push-pull |
| U2 | 1 | 74HC165D,653 (SOIC-16, LCSC C5613) | PISO shift register; **only the D7 input is used**, D0–D6 and CE are tied to GND on the PCB |
| C1–C2 | 2 | 100 nF X7R (0603, C1591) | decoupling at the VCC pins of the sensor and the register |
| C3 | 1 | 1 µF X5R (0603, C15849) | per-module bulk capacitor for the sensor's asynchronous sampling pulses |
| R1 | 1 | 100 kΩ (0603, C25803) | pull-down on the chain's DATA_IN (DS) input — present on every module |
| J1–J2 | 2 | 5-position pad row, 2.54 mm pitch | bare pads for the soldered wires; a 1×5 pin header can optionally be fitted in the same place |
| H1–H2 | 2 | M2 mounting hole (2.2 mm, grounded) | **nylon screw or adhesive** — a steel screw near the sensor distorts the magnetic field |

Component cost ~0.55 USD/module; for an 8×8 board, 64 modules ≈ 35 USD + ~12 m of wire ([`hardware/bom.csv`](../hardware/bom.csv)).

Key points:

- **Sensor → D7:** the sensor output goes to the register's D7 input — this is the first bit shifted out, so the top bit (bit 7) of each module's byte carries the square state, and the rest read 0.
- **D0–D6 and CE (pin 15) are hard-tied to GND on the PCB** — there is no floating input, and CE is never toggled.
- **100k pull-down on DATA_IN on every module:** the last module's NEXT row simply stays unconnected, no termination is needed.
- **There is NO pull-up resistor on the sensor output** (the DRV5032FA is push-pull CMOS). The module has no pull-up variant; for an open-drain sensor (e.g. AH1815), use the strip variant's `--pullups` switch — see [`hardware/generator/generate_strip_pcb.py`](../hardware/generator/generate_strip_pcb.py).
- GND pour on both layers; the 3V3/CLK/LOAD buses run straight through between the two pad rows on the B.Cu layer (the detailed geometry is documented in the docstring of [`hardware/generator/generate_node_pcb.py`](../hardware/generator/generate_node_pcb.py)).

```mermaid
flowchart LR
    JL["J1 “CTRL” pad row<br>(toward the master)<br>5: DATA_OUT"]
    JR["J2 “NEXT” pad row<br>(toward the next module)<br>5: DATA_IN"]
    S["U1 DRV5032FA<br>(at the center of the PCB)"]
    U2["U2 74HC165<br>CE, D0–D6 = GND"]
    R1["R1 100k pull-down"]
    S -->|"D7"| U2
    U2 -->|"Q7"| JL
    JR -->|"DS"| U2
    R1 --- JR
    JL ---|"3V3 · GND · CLK · LOAD bus passes through"| JR
```

## Pad row pinout

The same 5-pad, 2.54 mm pitch row sits on both edges, in the same order from top to bottom (the silkscreen labels every pad; the rows are distinguished by the `<CTRL` and `NEXT>` labels):

| Pad | Signal | Left row "CTRL" (toward the master) | Right row "NEXT" (toward the next module) |
|---|---|---|---|
| 1 | 3V3 | power bus, passes through the module | power bus |
| 2 | GND | | |
| 3 | CLK | 74HC165 CP, pass-through bus | pass-through bus |
| 4 | LOAD | 74HC165 /PL, pass-through bus | pass-through bus |
| 5 | DATA | **DATA_OUT** — the Q7 output toward the master | **DATA_IN** — the DS input from the next module (+ 100k pull-down) |

Between adjacent modules the five pads must be jumpered 1:1 (left module's NEXT row → right module's CTRL row, pad 1 → pad 1, … pad 5 → pad 5).

## 74HC165 pinout (SOIC-16) on the module

| Pin | Signal | Function | Connection on the module |
|---|---|---|---|
| 1 | /PL | parallel load (latch) | LOAD bus (pad 4) |
| 2 | CP | clock | CLK bus (pad 3) |
| 3–5 | D4–D6 | parallel input | **tied to GND on the PCB** |
| 6 | D7 | parallel input (first bit shifted out) | U1 sensor output — the only data input used |
| 7 | /Q7 | inverted serial output | not connected |
| 8 | GND | ground | GND |
| 9 | Q7 | serial output | CTRL row pad 5 (DATA_OUT) |
| 10 | DS | serial input | NEXT row pad 5 (DATA_IN) + 100k pull-down |
| 11–14 | D0–D3 | parallel input | **tied to GND on the PCB** |
| 15 | /CE | clock enable | **hard-tied to GND** |
| 16 | VCC | supply | 3V3 + 100 nF decoupling |

## Chaining the modules (soldered serpentine chain)

There is no connector between the modules: every pair of neighbors is joined by **5 soldered jumper wires** (AWG 24–26), about one square pitch long plus a little slack. On an 8×8 board this is 63 links × 5 conductors ≈ 12 m of wire; using five colors is strongly recommended so the pad order (3V3/GND/CLK/LOAD/DATA) can be checked at a glance. Anyone who wants a detachable chain can solder a 1×5 pin header into the same pads.

The chain traverses the board in a serpentine: the even rows are wired in reverse square order, so the row-change link is also only ~1 square long.

```mermaid
flowchart TB
    E["ESP32 DevKitC"]
    R1["Module row 1: 1 → 2 → … → 8"]
    R2["Module row 2: 16 ← 15 ← … ← 9 (reversed)"]
    R3["Module row 3: 17 → 18 → … → 24"]
    RX["… serpentine continues …"]
    L["last (64th) module:<br>NEXT row unconnected<br>(the 100k pull-down terminates it)"]
    E -->|"5 conductors: 3V3 GND CLK LOAD DATA<br>CLK+LOAD series 47–100 Ω at the ESP32"| R1
    R1 --> R2
    R2 --> R3
    R3 -.-> RX
    RX -.-> L
```

Rules:

- The ESP32's five wires **always go to the left ("CTRL")** pad row of module 1.
- Each module's **NEXT** row goes to the **next module's CTRL** row, jumpered 1:1.
- The **last module's NEXT row stays unconnected** — the 100k pull-down on the module terminates DS.
- The 3V3/GND/CLK/LOAD lines run along the whole chain as a multi-drop bus; only DATA steps from module to module: each module's DS input comes from the Q7 output of the module after it, and module 1's Q7 goes to the ESP32's MISO.

Because every module is identical, a board of **any rows × columns size** (6×6, 8×8, 10×10) can be built without new hardware — in the firmware, the `NODE_ROWS` / `NODE_COLS` / `NODE_SERPENTINE` / `NODES_FROM_RANK8` / `NODE_FIRST_IS_FILE_H` switches describe the layout ([`firmware/config.py`](../firmware/config.py), mapping: `build_node_map` in [`firmware/lib/board_state.py`](../firmware/lib/board_state.py)). A per-row collector-module (sub-master) variant was examined and rejected: it would save only ~4 USD per board (a 74HC165 costs 0.06 USD), at the price of a second module type and star-point cabling.

### Readout protocol

The master shifts out **one byte per module**; in each byte, bit 7 (the first bit shifted out, the register's D7 input) is the sensor and the other bits are 0. 64 modules = 64 bytes, which on 1 MHz SPI (mode 2) takes **~0.5 ms per scan**. The modules are protocol-compatible with the strips — a strip is just a byte in which all 8 bits are used — so a mixed (module + strip) chain can be built.

## ESP32 DevKitC wiring

The firmware uses the classic ESP32's VSPI (`SPI(2)` in [`firmware/lib/boardlink.py`](../firmware/lib/boardlink.py)); the pins are configurable in [`firmware/config.py`](../firmware/config.py). The wiring is the same for both builds:

| ESP32 pin | Signal | Direction | Module pad | Strip cable pin | Notes |
|---|---|---|---|---|---|
| GPIO18 | CLK (SCK) | out | 3 | 3 | **47–100 Ω series resistor** at the ESP32 end of the wire |
| GPIO19 | MISO ← DATA | in | 5 | 6 | from module 1's CTRL row (74HC165 Q7) |
| GPIO5 | LOAD (/PL) | out | 4 | 5 | **47–100 Ω series resistor**; HIGH at idle, a ~1–2 µs LOW pulse latches |
| GPIO23 | MOSI | – | – | – | not used by the chain, but must be assigned for HW SPI |
| 3V3 | supply | out | 1 | 1 | from the DevKitC's 3.3 V regulator |
| GND | ground | – | 2 | 2 and 4 | |

## Power

Everything runs from the DevKitC's USB port; no external supply is needed:

- **64 DRV5032FA:** 64 × 1.6 µA ≈ **0.1 mA** on average. When sampling, each sensor draws ~2.7 mA for ~40 µs; the pulses of the 64 sensors are unsynchronized, and the per-module 1 µF bulk capacitor plus the 100 nF decoupling capacitors absorb them.
- **64 74HC165:** static CMOS consumption, on the order of µA — negligible.
- **ESP32 DevKitC:** by far the dominant consumer (on the order of a few tens of mA, with peaks of several hundred mA during Wi-Fi transmission). The 500 mA USB budget is still ample, and the chain's load disappears in the rounding error.

## Signal integrity

- **SPI mode 2 (polarity=1, phase=0), 1 MHz, MSB-first.** Mode 2 samples the preloaded Q7 bit before the first shift edge — there is no start/sample race condition. At 1 MHz there is ~3.5× margin over the ~140 ns worst-case (wire + tpd) delay of the ~4 m chain.
- **Practical ceiling on the ~4 m total-length soldered chain: 1 MHz nominal; if it is unstable, drop back to 250–500 kHz** (`SPI_BAUD` in [`firmware/config.py`](../firmware/config.py)). **Never above 4 MHz** — moreover, the 74HC165's 3.3 V timing data is only interpolated (the datasheets characterize 2/4.5/6 V), so the clock cannot be raised "based on measurement" either.
- **Documented fallback mode:** if bit rotation shows up in the image (the mode is master-dependent, see R4 in [01-architecture.md](01-architecture.md)), switch to mode 0 (polarity=0, phase=0), at 2 MHz at most — `SPI_POLARITY` / `SPI_PHASE` in [`firmware/config.py`](../firmware/config.py).
- **On long runs, twist CLK together with a spare GND conductor** — this is the soldered-chain equivalent of the strip cable's GND pin next to CLK, and the main protection against double-clocking.
- **47–100 Ω series resistor on the CLK and LOAD lines** at the ESP32 end of the wire: edge softening and reflection damping.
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

- **Do not use a steel screw to fix the module** — use a nylon screw in the mounting holes, or fix it with adhesive/foam tape; steel next to the sensor distorts the magnetic field.
- **Do not connect the last module's NEXT row to anything** — the 100k pull-down on the module terminates DS, done. (Same for strips: the last strip's J2 stays empty, no jumper is needed.)
- **Do not toggle /CE (pin 15)** — it is hard-tied to GND on the PCB and stays that way; gating it is only a source of clock glitches.
- **Do not leave an input floating:** every unused D input must be tied to ground — on the module D0–D6 are grounded at the factory, do not change that; a floating CMOS input oscillates and picks up noise.
- **Do not put pull-ups on the sensor outputs** — the DRV5032FA is push-pull, a pull-up would only waste current and space.
- **Do not raise the SPI clock** above 1 MHz "because it works anyway" — on the long soldered chain there is more room to go down (250–500 kHz), and 4 MHz is a hard ceiling (the 3.3 V register data is interpolated).
- **Do not connect 5 V to the chain** — the bus is 3V3, and the ESP32's GPIOs are not 5 V tolerant.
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
