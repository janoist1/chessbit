# Bill of materials and sourcing

The primary chessbit build is the per-square **node module**: under every square sits a 24×24 mm "chessbit node" PCB, and the modules are chained together with soldered wires — there are no connectors. The 8-square **sensor strip** remains a documented alternative for larger production runs; the two are protocol-compatible (from the chain's point of view a strip is just one byte with all 8 bits used), so at the hardware level a mixed chain can even be built. The machine-readable source is [`hardware/bom.csv`](../hardware/bom.csv) — its `Build` column says whether an item is needed for the `node` build, the `strip` build, or both (`both`). The rationale for the decisions is in the [decision log](../hardware/DECISIONS.md), and the installation procedure is in the [assembly guide](05-assembly.md).

## BOM — node build (primary)

Unit prices at 100-piece LCSC quantities, snapshot of 2026-07-23 (see the [ordering tips](#ordering-tips-pitfalls)). Quantities are for a full 8×8 board = 64 modules.

| Ref | Qty/module | Qty/board | Part | Package | Type (MPN) | LCSC | Unit price (USD) | Note |
|---|---|---|---|---|---|---|---|---|
| U1 | 1 | 64 | Hall switch, omnipolar, push-pull | SOT-23 | DRV5032FADBZR | C140921 | 0.18 | Active-low output on a magnetic field; order ~70 pcs to cover spares |
| U2 | 1 | 64 | 8-bit PISO shift register | SOIC-16 | 74HC165D,653 (Nexperia) | C5613 | 0.06 | Only the D7 input is used; D0–D6 and CE are tied to GND on the PCB; JLCPCB "basic" part, no reel fee |
| C1–C2 | 2 | 128 | 100 nF X7R 16 V | 0603 | CL10B104KB8NNNC | C1591 | 0.004 | Decoupling at the sensor and register VCC pins |
| C3 | 1 | 64 | 1 µF X5R 10 V | 0603 | CL10A105KP8NNNC | C15849 | 0.006 | Per-module bulk capacitor for the sensor's sampling current spikes |
| R1 | 1 | 64 | 100 kΩ 1% | 0603 | 0603WAF1003T5E | C25803 | 0.002 | Pull-down resistor on the DS (DATA_IN) line — this way the last module needs no termination |
| J1–J2 | 2 | – | 5-position solder pad row, 2.54 mm | THT | – | – | 0 | Bare pads for the soldered wires; optionally a 1×5 pin header can be soldered into the same pads |
| H1–H2 | 2 | 128 | M2 mounting hole | 2.2 mm PTH | – | – | 0 | **NYLON screw** or foam tape — a steel screw next to the sensor distorts the field |
| PCB | 1 | 64 | chessbit node v1, 2-layer FR4, 1.6 mm, HASL | 24×24 mm | – | – | ~0.10 | JLCPCB, ~70 pcs panelized; a single PCB design for every board size |
| Wire | – | ~12 m | Hookup wire AWG 24–26, in 5 colors | – | – | – | ~5.00 (total) | 63 links × 5 conductors × ~square-pitch length + slack; on long runs twist CLK together with a spare GND conductor |

There is **no** pull-up resistor on the sensor outputs: the push-pull CMOS output of the DRV5032FA drives the D7 input of the 74HC165 directly (point D4 of the decision log). The node PCB does not even have a pull-up option — for an open-collector sensor, use the strip variant (see [alternatives](#alternatives)).

## BOM — strip build (alternative)

For larger production runs or to minimize assembly work: one 8-square strip per row, with pre-assembled cable links. Quantities are for an 8×8 board = 8 strips.

| Ref | Qty/strip | Qty/board | Part | Package | Type (MPN) | LCSC | Unit price (USD) | Note |
|---|---|---|---|---|---|---|---|---|
| U1–U8 | 8 | 64 | Hall switch, omnipolar, push-pull | SOT-23 | DRV5032FADBZR | C140921 | 0.18 | Same sensor as in the node build |
| U9 | 1 | 8 | 8-bit PISO shift register | SOIC-16 | 74HC165D,653 (Nexperia) | C5613 | 0.06 | CE is tied to GND on the PCB |
| C1–C9 | 9 | 72 | 100 nF X7R 16 V | 0603 | CL10B104KB8NNNC | C1591 | 0.004 | Decoupling at every sensor and register VCC pin |
| C10 | 1 | 8 | 10 µF X5R 10 V | 0805 | CL21A106KPFNNNE | C15850 | 0.02 | Per-strip bulk capacitor for the sensors' uncoordinated sampling current spikes |
| R1 | 1 | 8 | 100 kΩ 1% | 0603 | 0603WAF1003T5E | C25803 | 0.002 | Pull-down resistor on the chain's DATA_IN line — the last strip needs no termination jumper |
| J1–J2 | 2 | 16 | JST XH 6P, side entry | XH 2.5 mm | S6B-XH-A(LF)(SN) | C160404 | 0.10 | **You need the 6-pin S6B, not the 5-pin S5B (C263757)!** |
| PCB | 1 | 8 | chessbit strip v1, 2-layer FR4, 1.6 mm, HASL | 40–57 mm pitch | – | – | ~1.40 | A separate Gerber set per square pitch; we order 10 pcs (JLCPCB), 8 are needed |
| Cable | 7 | 8 | JST XH 6P, double-ended, straight 1:1, pre-assembled, 10–15 cm | XH 2.54 | – | – | 0.50 | Links between strips; +1 longer one (30–50 cm) between the ESP32 and strip 1 |

## Common items (both builds)

| Ref | Qty/board | Part | Type | Unit price (USD) | Note |
|---|---|---|---|---|---|
| MCU | 1 | ESP32 DevKitC (WROOM-32) | devkit | 4.00 | MicroPython ≥ 1.22; 47–100 Ω series resistor on the CLK and LOAD lines at the ESP32 end |
| Magnet | 32 + 8 spare | NdFeB disc 8×3 mm, N42/N45, axial | S-08-03-N (supermagnete) | ~0.40 | HU: MagnetPlanet.hu / Neomagnet.hu ~91–119 HUF each; 6×3 N42 for squares ≤45 mm; 10×3 N42 or a milled pocket for pieces with a base >10 mm — see [assembly](05-assembly.md#thick-board-rule) |
| Carrier | 1 | MDF/plywood, 4–6 mm | – | TODO | Cut to size for the cavity under the board; modules/strips fixed at the exact square pitch, 1 mm foam tape to the underside of the board |

## Cost estimate — node build, full 8×8 board

| Item | Quantity | Cost (USD) |
|---|---|---|
| Module parts (sensor, register, capacitors, resistor) | for 64 modules, ordered for ~70 sets | ~18 |
| PCB fabrication (chessbit node v1, 24×24 mm, JLCPCB panelized) | ~70 pcs | ~7 |
| Hookup wire AWG 24–26, 5 colors | ~12 m | ~5 |
| ESP32 DevKitC | 1 | ~4 |
| Magnets | 32 + 8 spare = 40 | ~16 |
| Carrier panel (MDF 4–6 mm) | 1 | TODO |
| **Total (excluding shipping)** | | **~50 USD ≈ 17–18 thousand HUF** |

The HUF value is an approximation at about 350 HUF/USD. The total above comes from the 100-piece LCSC list prices; including shipping, minimum order quantities, and a reject reserve, it is worth budgeting **~0.55 USD of parts cost per module** (~35 USD for 64 modules) — with this conservative margin the whole board comes to **~67 USD ≈ 23–24 thousand HUF**. Buying the magnets from a Hungarian shop makes that item cheaper: 40 pcs × 91–119 HUF ≈ 3,600–4,800 HUF.

For comparison, the strip alternative: ~14 USD of strip parts + ~14 USD of PCBs (10 pcs) + ~4.5 USD of cable + the common items ≈ **~52 USD**. The two builds are therefore of the same order of cost — the node build pays for its single PCB design that fits every board size and its soldered (more reliable in the long run) connections with more manual work. We examined and rejected the idea of a per-row "sub-master" collector module: it would save only ~4 USD per board (a 74HC165 costs 0.06 USD) while introducing a second module type and star-point cabling.

## Sourcing

- **LCSC + JLCPCB** — all electronic components and the PCB in one order. From the second board onward, JLCPCB Economic PCBA is also worth it for the SMT side (decision D7); backup manufacturer: PCBWay.
- **Magnets, Hungarian sources:** [MagnetPlanet.hu](https://magnetplanet.hu), [Neomagnet.hu](https://neomagnet.hu), [Borsmagnet.hu](https://borsmagnet.hu) — 8×3 mm N42 discs at about 91–119 HUF each.
- **Magnets, foreign source:** [supermagnete.de](https://www.supermagnete.de) S-08-03-N (N45 — where available, the N45 is the one to buy).
- **ESP32 DevKitC:** any distributor (~4 USD); the DevKitC variant with the WROOM-32 module.

## Ordering tips (pitfalls)

1. **DRV5032 variant suffix.** The full order number is **DRV5032FADBZR** — the "FA" is what matters: omnipolar, push-pull, SOT-23. The **DU** variant recommended in earlier projects is unipolar in SOT-23 (it switches on the south pole only), which would bring back the magnet-polarity discipline that killed the A3144 builds; and the faster **DG** exists only in an X2SON package. Order FA only.
2. **S6B vs. S5B connector trap — now affects only the strip alternative.** The node module has no connector: the wires go directly onto the solder pad rows. If you do build a strip, though: you need the **6-pin**, side-entry **S6B**-XH-A(LF)(SN). The code C263757 is the **5-pin S5B** — do not order that one. When ordering, check the LCSC code (C160404) and the manufacturer part number together.
3. **Re-check LCSC codes and prices (risk R9).** Every LCSC code, price, and stock figure listed here is a snapshot of 2026-07-23. Before ordering, check code by code that the code still denotes the same part and that the price/stock is right. Treat the magnet grade (N42/N45) with some reserve as well: cheap shops tend to overstate it.
4. **PCB parameters.** *Node:* 24×24 mm, 2-layer FR4, 1.6 mm, HASL, ~70 pcs panelized (~0.10 USD each); with a small, compact board there is no warp or aspect-ratio risk, and the DRC-checked Gerbers are ready: [`hardware/kicad/sensor-node/sensor-node-24mm-gerbers.zip`](../hardware/kicad/sensor-node/sensor-node-24mm-gerbers.zip). *Strip:* 2-layer FR4, **1.6 mm** (not thinner — because of the warp of the long strip), HASL, 10 pcs per pitch variant; at the 57 mm pitch the ~460 mm long strip has an aspect ratio of ~18:1 (460×26 mm), so JLCPCB's engineering review may reject the order (risk R6) — the pre-priced fallback plan is the 230 mm half-strip.
5. **Wire and cable.** *Node:* AWG 24–26 hookup wire in **5 separate colors** (one color per signal — soldering debug depends on it), about 12 m in total for an 8×8 board. *Strip:* straight, 1:1 wired (same-direction), pre-assembled 6P XH cables are needed everywhere — the J1 and J2 pinouts are identical, so no crossover is required.

## Alternatives

- **TO-92 for hand builds:** DRV5032FA**LPG** (LCSC C3716252) — the through-hole sibling of the SOT-23 variant, approved only for a hand-built prototype and for the [1-square bench rig](05-assembly.md#bench-rig-single-square-test-before-the-full-build).
- **AH1803 (runner-up sensor):** relevant only if the DRV5032FA becomes unobtainable. Its datasheet (DS31193) was not verified at selection time (R9) — it must be reviewed before switching. For an open-collector (open-drain) sensor only the strip variant can be used: the `--pullups` switch of the strip generator adds per-square 100 k pull-up resistors to the board (see [`hardware/generator/generate_strip_pcb.py`](../hardware/generator/generate_strip_pcb.py)); the node PCB ([`generate_node_pcb.py`](../hardware/generator/generate_node_pcb.py)) has no pull-up option.
