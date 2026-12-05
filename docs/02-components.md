# Bill of materials and sourcing

The primary build uses one soldered **chessbit node** per square. Choose v2 for a new build because its marker bit identifies live nodes. Choose v1 if you already have the boards or want the design proven in fabrication and bring-up. The 8-square **sensor strip** remains an alternative for larger production runs. The `node` rows in [hardware/bom.csv](../hardware/bom.csv) describe v1. Use the shared parts and the revision-specific rows below for v2. See the [revision record](../hardware/VERSIONS.md) and [assembly guide](05-assembly.md).

## BOM — shared by node v1 and v2

Unit prices at 100-piece LCSC quantities, snapshot of 2026-07-23 (see the [ordering tips](#ordering-tips-pitfalls)). Quantities are for a full 8×8 board = 64 modules.

| Ref | Qty/module | Qty/board | Part | Package | Type (MPN) | LCSC | Unit price (USD) | Note |
|---|---|---|---|---|---|---|---|---|
| U1 | 1 | 64 | Hall switch, omnipolar, push-pull | SOT-23 | DRV5032FADBZR | C140921 | 0.18 | Active-low output on a magnetic field; order ~70 pcs to cover spares |
| U2 | 1 | 64 | 8-bit PISO shift register | SOIC-16 | 74HC165D,653 (Nexperia) | C5613 | 0.06 | D7 reads the sensor on both. D0 is grounded on v1 and tied to 3V3 as the marker on v2. D1–D6 and CE are grounded on both. |
| C1–C2 | 2 | 128 | 100 nF X7R 16 V | 0603 | CL10B104KB8NNNC | C1591 | 0.004 | Decoupling at the sensor and register VCC pins |
| C3 | 1 | 64 | 1 µF X5R 50 V | 0603 | CGA0603X5R105K500JT | C6119852 | 0.006 | Bulk decoupling. This is the v1 part in hand. CL10A105KP8NNNC (10 V, C15849) is an alternate. |
| R1 | 1 | 64 | 100 kΩ 1% | 0603 | 0603WAF1003T5E | C25803 | 0.002 | Pull-down resistor on the DS (DATA_IN) line — this way the last module needs no termination |

There is **no** pull-up resistor on the sensor outputs: the push-pull CMOS output of the DRV5032FA drives the D7 input of the 74HC165 directly (point D4 of the decision log). The node PCB does not even have a pull-up option — for an open-collector sensor, use the strip variant (see [alternatives](#alternatives)).

## BOM — revision-specific node items

| Item | v1 | v2 |
|---|---|---|
| Bare PCB | 24 × 24 mm, 2-layer FR4, 1.6 mm, HASL | 20 × 20 mm, 2-layer FR4 |
| J1–J2 solder pad rows | Two 5-position rows at 2.54 mm | Two 7-position rows at 2.54 mm |
| Mounting | Two M2 holes (2.2 mm PTH) for nylon screws, or foam tape | No mounting holes. Use 1 mm double-sided foam tape. |
| D1 addressable RGB LED | Absent | One optional WS2812B 5050 per square |
| C4 LED decoupling | Absent | One 100 nF 0603 capacitor per node on the LED rail |
| JP1 LED data bypass | Absent | Solder bridge when D1 is unpopulated |
| 5 V LED supply and data | No 5 V rail or LED data | LED builds need a separate 5 V supply with a protected feed per rank and a 5 V-powered 74HCT data buffer at the ESP32. See [electronics](03-electronics.md#power). |
| Hookup wire | Five conductors per hop | Seven conductors per hop with LEDs, five for sensor-only builds |

Use the same v2 PCB for both builds. For sensor-only assembly, leave D1 unpopulated, bridge `JP1` so LED data passes through, and omit the 5 V and LEDDATA conductors. **Never mix v1 and v2 nodes in one chain.** Check [both pinouts](03-electronics.md#pad-row-pinout) before preparing the wire bundles.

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
| MCU | 1 | ESP32 DevKitC (WROOM-32) | devkit | 4.00 | MicroPython ≥ 1.22 |
| Source resistors | 2 | 100 Ω series resistor | Match the ESP32 wiring harness | – | One each on CLK and LOAD, at the ESP32 end |
| Magnet | 32 + 8 spare | NdFeB disc 8×3 mm, N42/N45, axial | S-08-03-N (supermagnete) | ~0.40 | Use the [magnet sizing rules](05-assembly.md#thick-board-rule) and check crosstalk at the actual square pitch. |
| Carrier | 1 | MDF/plywood, 4–6 mm | – | TODO | Cut to size for the cavity under the board; modules/strips fixed at the exact square pitch, 1 mm foam tape to the underside of the board |

## Cost estimate — v1 node build, full 8×8 board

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

For v2, quote the 20 × 20 mm panel and its stencil separately. For an LED build, also budget for D1, C4, the two extra conductors per hop, the protected 5 V feeds, and the master-side buffer and thermal cutoff.

For comparison, the strip alternative: ~14 USD of strip parts + ~14 USD of PCBs (10 pcs) + ~4.5 USD of cable + the common items ≈ **~52 USD**. The two builds are therefore of the same order of cost — the node build pays for its single PCB design that fits every board size and its soldered (more reliable in the long run) connections with more manual work. We examined and rejected the idea of a per-row "sub-master" collector module: it would save only ~4 USD per board (a 74HC165 costs 0.06 USD) while introducing a second module type and star-point cabling.

## Sourcing

- **LCSC + JLCPCB** — source parts and order bare node panels for hand assembly (decision D7). PCBWay is the backup fabricator. See the [PCB guide](04-pcb.md).
- **Magnets, Hungarian sources:** [MagnetPlanet.hu](https://magnetplanet.hu), [Neomagnet.hu](https://neomagnet.hu), [Borsmagnet.hu](https://borsmagnet.hu) — 8×3 mm N42 discs at about 91–119 HUF each.
- **Magnets, foreign source:** [supermagnete.de](https://www.supermagnete.de) S-08-03-N (N45 — where available, the N45 is the one to buy).
- **ESP32 DevKitC:** any distributor (~4 USD); the DevKitC variant with the WROOM-32 module.

## Ordering tips (pitfalls)

1. **DRV5032 variant suffix.** The full order number is **DRV5032FADBZR** — the "FA" is what matters: omnipolar, push-pull, SOT-23. The **DU** variant recommended in earlier projects is unipolar in SOT-23 (it switches on the south pole only), which would bring back the magnet-polarity discipline that killed the A3144 builds; and the faster **DG** exists only in an X2SON package. Order FA only.
2. **S6B vs. S5B connector trap — now affects only the strip alternative.** The node module has no connector: the wires go directly onto the solder pad rows. If you do build a strip, though: you need the **6-pin**, side-entry **S6B**-XH-A(LF)(SN). The code C263757 is the **5-pin S5B** — do not order that one. When ordering, check the LCSC code (C160404) and the manufacturer part number together.
3. **Re-check LCSC codes and prices (risk R9).** Every LCSC code, price, and stock figure listed here is a snapshot of 2026-07-23. Before ordering, check code by code that the code still denotes the same part and that the price/stock is right. Treat the magnet grade (N42/N45) with some reserve as well: cheap shops tend to overstate it.
4. **PCB parameters.** Use the [PCB guide](04-pcb.md) to select the node generator, Gerbers, and panel stencil for your revision. The strip still needs a Gerber set per square pitch and may require a manual review of its aspect ratio (R6).
5. **Wire and cable.** For nodes, use AWG 24–26 hookup wire, one color per signal. Budget 63 hops on an 8×8 board, each about one square pitch plus slack. For strips, order straight, preassembled 6P XH cables.

## Alternatives

- **TO-92 for hand builds:** DRV5032FA**LPG** (LCSC C3716252) — the through-hole sibling of the SOT-23 variant, approved only for a hand-built prototype and for the [1-square bench rig](05-assembly.md#bench-rig-single-square-test-before-the-full-build).
- **AH1803 (runner-up sensor):** relevant only if the DRV5032FA becomes unobtainable. Its datasheet (DS31193) was not verified at selection time (R9) — it must be reviewed before switching. For an open-collector (open-drain) sensor only the strip variant can be used: the `--pullups` switch of the strip generator adds per-square 100 k pull-up resistors to the board (see [`hardware/generator/generate_strip_pcb.py`](../hardware/generator/generate_strip_pcb.py)); the node PCB ([`generate_node_pcb.py`](../hardware/generator/generate_node_pcb.py)) has no pull-up option.
