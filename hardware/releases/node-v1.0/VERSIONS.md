# CHESSBIT HARDWARE VERSIONING

Owner: the hardware design session. This file defines how chessbit board
revisions are named, frozen and tied to physical boards, and records every
revision that exists.

`DECISIONS.md` records *why* a design is the way it is (binding decisions
D1-D10, risks R1-R10). This file records *what* exists, *when* it was frozen
and *which physical boards came from it*. A new board version always gets
both: an addendum in `DECISIONS.md` and a row here.

---

## 1. Why this exists

This repository is **not a git repository**. Nothing but this file and the
frozen release directories connects a PCB you are holding to the source that
produced it. Three failure modes made that a problem worth solving:

- The gerbers uploaded to JLCPCB in August 2026 went stale mid-order when the
  GND zone connection changed (see `DECISIONS.md` D7). The order was saved
  only because someone remembered.
- Gerber zips were named by board size (`sensor-node-24mm-gerbers.zip`), not
  by revision, so two different designs could and did share a filename.
- The silkscreen says `chessbit node v1` with no minor revision, so two
  physically different boards are indistinguishable in the hand.

The rule that follows from this: **a board revision that has been sent to a
fab is immutable, and its complete source is copied into its release
directory.** Not referenced -- copied.

---

## 2. Version numbers

Every board carries `chessbit <family> v<MAJOR>.<MINOR>` on F.Silkscreen.
No board goes to a fab without that string legible on the finished copper.

Families: `node` (per-square module, primary), `strip` (8-square rank board,
alternative).

**MAJOR** increments when boards are no longer interchangeable:

- the inter-node pinout or pin count changes
- the connector type changes
- the board outline changes
- the netlist changes (a part added, removed, or rewired)
- a component package changes

Two different MAJOR versions must not be mixed in one chain unless an
explicit compatibility note in this file says they may, and says how.

**MINOR** increments for revisions that are safe against an existing build:

- silkscreen, fiducials, text, logo
- zone connection / thermal relief / paste aperture changes
- footprint swaps that preserve the netlist and the outline
- DRC fixes that move copper but not parts

The same MAJOR with different MINOR can always be mixed freely in one chain,
uses the same cables, and needs no firmware change.

**MINOR resets to 0 on a MAJOR bump.** Versions are never reused or
rewritten, including versions that were never ordered -- if v2.0 is
abandoned, the next one is v2.1 or v3.0, never v2.0 again.

---

## 3. Working copy vs. frozen release

```
hardware/
  kicad/sensor-node/        <- WORKING COPY: the next, unfrozen revision
  kicad/sensor-strip/
  generator/                <- the scripts that produce the working copy
  releases/
    node-v1.0/              <- FROZEN. Never edited again.
      MANIFEST.md
      sensor-node.kicad_pcb       (the actual source, copied)
      sensor-node.kicad_sch
      generate_node_pcb.py        (the generator, copied)
      generate_node_sch.py
      gerbers/ + <zip>
      bom.csv, cpl.csv
      render-top.png, render-bottom.png
      drc.rpt
```

The working copy is always the newest revision and is always allowed to
change. A release directory is written once by `make freeze` and then is
read-only: the freeze refuses to overwrite an existing release.

`MANIFEST.md` carries the SHA-256 of every copied file, the exact generator
command line, the `kicad-cli` version, the board outline size, the net and
pad counts, and the DRC verdict. That is what lets you take a board out of a
drawer and prove which source made it.

---

## 4. Freezing a revision

A revision is frozen at the moment it is sent to a fab, not before and not
after:

```bash
make freeze FAMILY=node VERSION=2.0
```

The freeze is a gate, and it fails rather than warns. It refuses to run if
DRC is not clean, if the release directory already exists, or if the version
string on F.Silkscreen does not match the version being frozen.

After the freeze, record the order in section 6 and add a dated addendum to
`DECISIONS.md`.

---

## 5. Board revisions

| Version | Date frozen | Outline | Connector / pinout | Status | Notes |
|---|---|---|---|---|---|
| node v1.0 | 2026-11-28 (retroactive) | 24 x 24 mm | 2x 1x5 THT pads @ 2.54 mm: `3V3 GND CLK LOAD DATA`, hand-soldered wires | **in use** | The design physically built and brought up. Frozen retroactively from the working copy -- see the warning in its MANIFEST. |
| node v2.0 | not frozen | 20 x 20 mm (target, pending JLCPCB V-cut rules) | 2x 1x7 THT pads @ 2.54 mm: `3V3 GND CLK LOAD DATA LEDDATA 5V` -- **no connector**, soldered wires as in v1.0 | **in design** | Adds an optionally-populated addressable RGB LED (package still open -- see below), a 5V rail, series-R pads on CLK/LOAD at the node end, a hand-written node-number field, a smaller outline and a legible silkscreen. Architecture not yet approved by the user. |

**Open question on v2.0, blocking the layout:** the LED package. The
WS2812B-2020-V6 (LCSC C52917434) is the only 2020-size part in spec at 3.3 V
and is in stock, but a 2.0 x 2.0 mm 4-pad part self-aligns poorly, and
addressable LED packages are the classic hot-air casualty -- a step beyond
the SOT-23 and 0603 parts placed successfully so far. Since the LED runs on
the 5 V rail anyway, nothing forces the 2020 package, and a larger one
(SK6812MINI 3.5 x 3.5 mm, or a 5050 WS2812B) trades board area for a part
that survives hand assembly and is brighter under a translucent board.
Decide this before placement, not after.
| strip v1.0 | not frozen | 400 x 26 mm @ 50 mm pitch | 2x JST XH 6-pin, `3V3 GND CLK GND LOAD DATA` | **alternative, never built** | One gerber set per square pitch; pitch is part of the build, not the version. |

### node v1.0 <-> v2.0 chain compatibility

v2.0 keeps v1.0's five pad positions **in the same order** and appends the
two new conductors at the far end:

```
position:  1     2     3     4     5     6        7
node v1.0  3V3   GND   CLK   LOAD  DATA   -        -
node v2.0  3V3   GND   CLK   LOAD  DATA   LEDDATA  5V
```

Consequence, and the reason the order was chosen: a v1.0 five-wire hop plugs
onto a v2.0 board's first five positions unchanged, so **the 150 v1.0 panels
already manufactured stay usable** and v1.0 and v2.0 nodes may be mixed in
one chain. A v1.0 node in the chain breaks only the LED chain downstream of
itself, not the sensing. This is the single documented exception to the
"do not mix MAJOR versions" rule in section 2.

The sensing protocol is unchanged across both: one byte per node, bit 7 is
the sensor. No firmware change is needed for sensing.

---

## 6. Fabrication and build records

Rows in this section belong to the **manufacturing / assembly session**, not
to the design session. Design owns sections 1-5; manufacturing owns this
one. Add a row per order and keep `Version` pointing at a frozen release.

### Order [redacted -- see hardware/ORDERS.local.md] -- JLCPCB, 2026-08-17/18

Verified against the JLCPCB correspondence in the user's mailbox by the
procurement session on 2026-11-28. Every field below is from a primary
source; nothing here is inferred.

| | |
|---|---|
| Release | node v1.0 (correspondence **asserted**, see below) |
| PCB order | `[redacted -- see hardware/ORDERS.local.md]` |
| Stencil order | `[redacted -- see hardware/ORDERS.local.md]` (a separate order number) |
| Order review | `[redacted -- see hardware/ORDERS.local.md]`, completed |
| Uploaded gerbers | `sensor-node-24mm-gerbers_Y3` |
| Quantity | **150 boards = 10 panels x 15**, bare PCB, no SMT, not depanelized |
| Panel | 5x3 V-cut array, 120 x 82 mm, 5 mm rail top and bottom |
| Stencil | Custom Size 120 x 82 mm -- cut to the **panel**, not to one board -- frameless, top only, 0.12 mm, no fiducials, $7.16, quantity-independent |
| Invoiced | **[redacted]** = goods 23.33 (incl. $1.04 Confirm Production File) + EuroPacket 16.53 + 10.76 Hungarian VAT at 27%, prepaid via IOSS, nothing due on delivery |
| Shipped | 2026-08-20, EuroPacket, 7-9 working days, tracking `[redacted -- see hardware/ORDERS.local.md]` |
| Build state | 32 assembled and reading correctly; remainder uncounted, at least ~110 |

**Quote vs. invoice -- do not "fix" one into the other.** Project memory
carries "~$28-30 all-in"; that is a *pre-order quote tier*, not this invoice.
The quotes were 75 boards $28.43, 100 boards $30.53, 150 boards $35.37
(engineering 4.00 + surface finish 1.50 + board 9.40 + stencil 7.16 = 22.06
goods, + 13.31 Global Standard Direct Line). The paid [redacted] differs because
the shipping actually chosen was EuroPacket at $16.53, not Direct Line at
$13.31, and because VAT was added. Both figures are true; one is a quote and
one is the invoice.

**Still asserted, not proven:** nothing on disk shows that the files frozen
as node v1.0 are byte-identical to the zip uploaded as
`sensor-node-24mm-gerbers_Y3`. The order identity is now verified; the
*source* correspondence is not. v1.0 is the last revision allowed to have
this gap -- every later one is frozen before fabrication.

**Closed record conflicts**, kept for the audit trail: the order number in
project memory (`[redacted -- see hardware/ORDERS.local.md]`) was correct and the manufacturing session's
record simply lacked it. "150 bare panels" was the mis-record -- the shipping
mail lists 10 pcs of the gerber line plus 1 stencil, and the LCSC parts order
of 160 + 160 "for 150 boards" independently confirms 150 boards. An earlier
claim of "Global Standard Direct Line, 12-16 working days" was also wrong:
that was the quoted option, not what shipped.

---

## 6a. Manufacturing constraints that bind the design

Supplied by the manufacturing session; a design change that violates one of
these is not a design change but a new order.

- **New outline => new stencil, always.** The stencil is cut to the panel
  (120x82 mm), not to a single board, so any change to the board outline or
  to the panel array scraps the existing stencil.
- **Paste invariant: F.Paste apertures 1:1 with pads, and no apertures on
  through-hole pads.** Widening the THT row from 1x5 to 1x7 therefore costs
  the stencil nothing. Keep THT pads out of F.Paste.
- **Assembly is hot air only, by deliberate choice** (Rosfix 858D, Sn63Pb37
  paste, no hotplate, no reflow oven). The finest parts successfully placed
  so far are SOT-23 and 0603. Anything finer, and any part that absorbs the
  air stream, is a new process risk and needs a keepout generous enough that
  a dead one can be replaced without disturbing U1 or U2.
- **JLCPCB: square boards are always V-cut, and bare-PCB orders have no
  depanelization service** -- the panel arrives whole. Whether a 20 x 20 mm
  board satisfies JLCPCB's V-cut and minimum-dimension rules is an open
  question that must be answered before v2.0 is frozen.
- **The 5 V rail must not be daisy-chained for LED current.** 64 WS2812 at
  full white is ~3.8 A; a 2.54 mm THT row with ribbon is ~28 AWG, roughly
  1 A per conductor. 5 V has to be injected per rank or per 8 nodes from a
  separate supply, never fed from node 1.
- **Any connector with a PA66 housing (JST) must be soldered with an iron
  after the hot-air step** -- PA66 melts at 255-265 C and the gun blows 300+ C
  for tens of seconds.
- **Keep R1, the 100 k pull-down on DS.** The firmware depends on the far end
  of the chain reading zeros.
- **Two requests from chain bring-up, both adopted in v2.0:** series-resistor
  pads on CLK and LOAD at the node end (an unresolved far-end ringing fault
  on node 32 must be fixable without a respin), and a silkscreened blank
  field per board for a hand-written node number -- half of one debugging
  session went on "which node is this".

---

## 7. Firmware coupling

The sensing protocol is version-independent, so firmware needs no board
version for sensing. The LED does: `firmware/config.py` gains `NODE_HW_REV`
when node v2.0 is frozen, so the firmware knows whether an LED chain exists
and how many nodes carry one.
