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
| node v2.0 | not frozen | **20 x 20 mm** | 2x 1x7 THT pads @ 2.54 mm: `3V3 5V LEDDATA GND CLK DATA LOAD` | **PCB routed and DRC-clean**; schematic not yet written | Optionally-populated addressable RGB LED (5050), a 5V rail, decoupling against both ICs, legible silkscreen. Generator: `hardware/generator/generate_node_v2_pcb.py`, `--size`, `--led` and `--diode-link` parametric. |

**Routing status (2026-12-05): clean.** Zero error-severity DRC violations and
zero unconnected pads across all six generated configurations -- outlines 20
and 24 mm, LED packages 2020, 3535 and 5050 -- with the invariants intact:
sensor at the exact board centre, ten nets, square outline, SOIC-16 retained,
through-hole-only thermal relief, pad row order unchanged. At *all* severity
levels only two items remain, both `lib_footprint_mismatch`, which is the
intended consequence of resizing the wire pads into ovals and is not a defect.
Routing notes, including the tight spots to re-check if a footprint changes,
are in `hardware/kicad/sensor-node-v2/ROUTING_NOTES.md`.

The routing itself was delegated to Codex against a machine gate
(`check.sh`: generate, DRC, invariant check, six configurations) with the
invariants written out so they could not be traded away for a passing score.
Worth recording because it nearly went wrong in a quiet way: the gate script
reported `GATE: FAIL` on a board that was in fact clean, because `grep -c`
exits non-zero when it counts zero and the fallback branch corrupted the
count. Codex found this, documented it, and did **not** edit the gate to make
itself pass -- which it had been told not to touch. A gate that can fail
closed on a correct result is the more dangerous bug of the two, since it
invites exactly that kind of "fix".

**Schematic done (2026-12-05).** `hardware/generator/generate_node_v2_sch.py`
emits a `.kicad_sch` whose netlist matches the board pad by pad. ERC is clean
at error severity and `tools/check_netlist.py` reports **10 nets, 48 pads
match exactly** (11 nets, 52 pads with `--diode-link`). Notes on how ERC was
satisfied -- the wire pads are passive, so the off-board-driven rails need
power flags -- are in `hardware/kicad/sensor-node-v2/SCH_NOTES.md`.

v2.0 is now wired into the project's own gates: `make pcb-node-v2` builds
both files, and `make drc`, `make erc` and `make netcheck` each cover it
alongside v1.0 and the strip. All three pass for all three boards.

**3535 pin map corrected, and the LED placement is now orientation-agnostic.**
The 3535 map originally put VDD on pad 1. KiCad 9's own SK6812MINI *symbol*
puts DOUT there, and the 2020 map -- the only datasheet-derived one of the
three -- has the same DOUT-first order, so the symbol is the better bet and
the map was changed to match. That moved which physical pad carries which
net, and the LED approach routing had been hand-fitted to the old geometry,
so `--led 3535` went from clean to 9 violations, all inside the LED block.

The repair generalised the problem away rather than patching the one case:
**the generator now tries D1 at each quarter-turn and picks the rotation
whose pad coordinates line up with the existing approach routes**, and raises
an error if none fits. The 3535 selects 270 degrees; 2020 and 5050 select
their previous orientation, and their track and via geometry is byte-identical
to before. The old 3535 map was re-tested too and selects 180 degrees, so a
future map change no longer forces a re-route by hand. The pin-1 silkscreen
marker follows the rotated pad.

Worth recording because of how it was caught: only by running **every**
configuration through the gates after the change, not just the default. Had
only the 5050 been checked -- the package actually chosen, and clean
throughout -- the 3535 would have stayed silently broken until someone
selected it months later.

Current state, all six configurations (three LED packages x with and without
`--diode-link`): DRC clean, ERC clean, netlist matches pad for pad.

### Pre-manufacture review, 2026-12-05

The board, the schematic, the decision record and this file were put through
an adversarial review aimed at what DRC, ERC and the netlist check cannot
see, and a separate signal-integrity study of the full 64-node chain using a
solver already cross-checked against ngspice. Both reports are in
`hardware/kicad/sensor-node-v2/`. Verdict: **do not manufacture a full run as
it stands.**

**Signal integrity: no design change required.** At 64 nodes over 4 m with
the 100 ohm source resistors, every tap crosses the guaranteed 74HC165 input
thresholds exactly once per edge; worst-case margins +0.53 V high, +0.20 V
low. But the part's *actual* switching level is unspecified, and there is
ringing inside that undefined band -- node 2 crosses 1.45 V fifteen times on
the first rise at 2 MHz with 5 pF taps, reproduced identically in both
solvers. Consequence: bring up at **1 MHz**, qualify 2 MHz separately, and
keep 4 MHz out of the released operating range. The ribbon order, the
resistor value and the absence of far-end termination all stand.

**Three fixes applied to the board, all verified:**

1. **A marker bit.** U2 pin 11 (D0) now ties to 3V3 instead of GND, so every
   byte from a powered, clocked node has bit 0 set: `0x81` empty, `0x01`
   magnet, `0x00` dead. This kills the oldest ambiguity in the project --
   `config.py` carried a comment stating that chain length was unmeasurable
   *in principle* because a magnet and a dead node both read `0x00`. It is
   now measurable. `NODE_HW_REV` in `config.py` selects the behaviour and
   **defaults to 1**, so the existing 32-node v1 bench is untouched; the
   firmware suite covers both modes and grew from 47 to 50 tests.
2. **No paste under D1.** The LED is hand-soldered after the hot-air pass, so
   printing paste on its lands would have melted four uneven humps for the
   part to rock on. Its apertures are gone from F.Paste; the default 5050
   stencil has 29 per site.
3. **Unambiguous LED orientation, and CTRL/NEXT restored.** The pin-1 bar was
   actively dangerous: the Worldsemi WS2812B-V5/W package chamfer is at pad 3,
   the opposite corner, so aligning the package mark to the board mark would
   have fitted the LED rotated 180 degrees and swapped VDD with GND. The
   silkscreen now clips the corner where the package mark belongs and labels
   VDD explicitly. The direction labels lost in the v2 rewrite are back --
   without them the two identical pad rows were indistinguishable once a
   board was turned over.

**Three blockers remain, none of them a board change:**

- **Thermal.** 64 LEDs at full white is 19.2 W into a closed cavity. A
  parallel-path estimate gives 41-114 K rise, against a 65 C part limit. The
  LED rail needs a *hardware* cutoff, not a firmware brightness cap -- a
  WS2812 holds its last frame if the controller crashes, so stopping the data
  does not remove the load. Start any instrumented test near 10% of the
  full-white budget.
- **Rank feed and power-off isolation.** Eight injection taps on a continuous
  5 V ribbon are still one bus; a single end feed would put 3.84 A through a
  28 AWG conductor. Each rank needs its own protected feed, and the master
  needs defined powered-off behaviour on CLK, LOAD, MISO and LED data.
- **Magnetic margin at the small board's pitch.** D2 and D3 were derived for
  40-57 mm squares. At ~24 mm the eight neighbouring magnets sum to roughly
  -1.8 mT at an empty square, which reaches the 1.5 mT operate threshold --
  false positives. This is a system-level gap, not a board defect, and only a
  3x3 magnetic fixture at the real pitch, gap and materials settles it.

**Still open before this revision can be frozen:**

- **The 3535 and 5050 pin maps remain unverified against a real part.** The
  generator prints a warning on every run and will keep doing so. 5050 is the
  chosen package, so this one matters: confirm it against the datasheet of
  the LED actually bought before ordering boards. A pin-1 marker is on the
  silkscreen so a mis-rotation is catchable at assembly rather than after.
- Manufacturability review of the finished board, and a new stencil, since
  the outline changed from 24 to 20 mm and the LED adds apertures.

**Outline 20 x 20 mm, and the reason is clearance, not cosmetics.** The size
reduction was the user's request and was treated as optional until a practical
consequence surfaced: their squares are about 24 mm with grid between them, so
a 24 mm board under a 24 mm square leaves adjacent nodes touching edge to
edge, with **no gap for the seven-wire bundles to pass** and no tolerance for
aligning a board on its square's centre. A 20 mm board leaves roughly 2 mm
clear all round, which is what the wiring needs. That is why 20 mm is now the
specification rather than an aspiration.

Two things are paid for it:

- **The 8th conductor (a second GND) is gone.** Eight positions at 2.54 mm
  span 19.5 mm, which does not fit a 20 mm edge once the V-cut copper keepout
  is honoured; seven span 16.9 mm and fit comfortably. The loss is small and
  was examined rather than assumed: GND already sits at position 2, directly
  beside CLK at position 3, so the return-path-next-to-the-clock requirement
  -- the durable argument for the second ground -- is satisfied without it.
  The 8th GND would only have helped the LED's return current, which per-rank
  5 V injection and the local 100 nF already handle. Note the distinction
  that made this decidable: cross-section problems are fixed by widening (on
  the board GND is a solid pour on both layers, and nothing on the board is
  cross-section limited), while return-path problems are fixed by proximity,
  and proximity was already there.
- **The strain-relief holes are gone.** They were specified against a real
  failure -- the only hardware fault in 32 assembled v1.0 nodes was an
  intermittent contact at a hand-soldered joint -- but at 20 mm every
  candidate position is taken by a B.Cu bus, the LED data verticals or the
  DATA_OUT run along the bottom. A bead of hot-melt over the wire bundle
  addresses the same mechanism at no board cost. If the outline ever grows to
  21 mm they go back at (c +/- 5.7, S - 1.2).

The panel array therefore changes from v1.0's proven 5x3. A 120 x 82 mm panel
takes 6 x 3 = 18 boards at 20 mm against 15 at 24 mm. No V-cut surcharge
applies, since that threshold is a board side under 15 mm. A new stencil is
needed in any case, because the LED adds apertures.

**Retracted: the four-edge connector scheme.** For about a day this revision
was specified with pad rows on all four edges, a one-IN-three-OUT net
assignment and a board-rotation table, to solve a real constraint -- at the
serpentine's row-end turns the next node is in the adjacent row, and a
connector pointing along the row axis would send the cable into the board
frame where there is no room to fold it. That constraint is real but it is a
property of CONNECTORS, not of this board: a connector body fixes the cable's
exit direction, while a soldered wire has none and can be bent at the pad in
any direction, including flat across the board's own face. Once the user chose
soldered wires, two opposite rows covered every node in the serpentine again,
exactly as v1.0 does. Dropped with it: the rotation table, the commoned OUT
stubs, and four-way symmetric routing of five pass-through nets on two layers
in a 24 mm square. The A/B solder option the user asked for is therefore
unnecessary -- the flexibility they wanted lives in the wire.

**Mounting holes removed.** v1.0 carried two M2 mounting holes whose pads
overlapped the board name on the silkscreen -- the defect that started this
revision. They are gone rather than moved, because they were never used:
decision D9 allows nylon screws *or* 1 mm foam tape, the BOM warns that steel
near the sensor distorts the field, and the actual build mounts the nodes with
foam tape on a carrier sheet. **Foam tape is therefore now the only supported
mounting method for v2.0** -- a real consequence, not a detail. Four 1.2 mm
unplated strain-relief holes take their place, for tying the wire bundle down:
the only hardware fault found in 32 assembled v1.0 nodes was an intermittent
contact at a hand-soldered joint, and strain on the joint is the mechanism.

**Pads elongated, but not to the edge.** Each pad is an oval 2.6 mm radially
by 1.7 mm along the row, so a stripped ribbon end can be laid flat and
drag-soldered in one pass instead of eight individual wire-to-pad alignments.
They stop 0.7 mm short of the outline: the V-cut keepout needs copper at least
0.4 mm clear of the cut line, which itself has a +/-0.4 mm tolerance, so pads
may not run out to the edge. Castellated half-holes were asked for and are
impossible here for a structural rather than a policy reason -- a castellation
is a plated hole that has been milled through, and V-cut scores rather than
mills, so there is nothing to open the hole.

**LED package decided: WS2812B 5050** (the classic 5.0 x 5.0 mm), chosen for
assembly survivability rather than size, because the user stated they will
pick parts without running a trial. The reasoning, in the order it mattered:
the dominant risk on this board is hand placement, not electrics, and a 5050
has 3.2 mm pad pitch against the 2020's sub-millimetre offsets; a 5050 can be
soldered and reworked **with a plain iron, pad by pad**, which a 2020 cannot,
so a bad joint is recoverable; it is the most widely stocked addressable LED
in existence, so a dead one is replaceable anywhere; and it is much the
brightest, which is the whole point given the stated purpose is a future
translucent board. The cost of being wrong is small, because the LED is
optionally populated -- if it defeats the process, leave it off and the node
still works as a sensor.

Three consequences, all binding:

- **The LED is NOT reflowed with the board.** Paste and hot-air the sensor,
  register and passives first, then solder the LED by hand afterwards. Its
  large clear lens is the classic hot-air casualty, and keeping it out of the
  stencil reflow cycle is the single biggest thing that protects it.
- **Level shifting moves to the master.** The 5050's data threshold is
  0.7 x VDD, i.e. 3.5 V on a 5 V rail, and the ESP32 drives 3.3 V, so the
  first LED in the chain cannot be driven directly. One 74HCT-family buffer
  (74HCT125 or 74HCT04) powered from 5 V, VIH 2.0 V, fixes it once at the
  ESP32 instead of 64 times on the boards. This **replaces** the per-board
  diode link, which is therefore left off by default (`--diode-link` brings
  the footprint back if a buffer cannot be sourced) -- and that in turn frees
  the most congested corner of the layout.
- **Per-rank 5 V injection is mandatory, not advisory.** 64 LEDs at roughly
  60 mA full white is about 3.8 A; no 28 AWG conductor carries that, and
  firmware must cap brightness.

Not verified, and the generator says so on every run until it is: the 5050
pin map in use is the standard WS2812B order (1=VDD, 2=DOUT, 3=GND, 4=DIN),
which is what KiCad's own footprint assumes, but it has not been checked
against the datasheet of the part actually bought. A pin-1 marker goes on the
silkscreen so a mis-rotation is catchable before soldering rather than after.

**The LED does not block the freeze.** It is optionally populated in the
strict sense: leave it off, bridge the JP1 solder jumper so LED data passes
through the node, and run five conductors per hop instead of seven. The board
is identical either way, so the package trial gates only which footprint the
LED position carries -- a one-line generator parameter, with all three
candidate packages measured. Only the 2020 pin map is datasheet-verified; the
3535 and 5050 maps are the conventional order, and the generator prints a
warning until they are checked against the part actually bought.

**Connector decision, settled by the user on 2026-11-28: there is none.** No
JST, no pin header, not even as an option. Wires are soldered directly to the
THT pad rows, prepared in advance -- cut to length, stripped and tinned --
exactly as in v1.0, only seven conductors wide instead of five. The reasoning
is twofold and both halves are confirmed by the build: a soldered joint beats
a plug (the single hardware fault in 32 assembled nodes was an intermittent
contact at a joint, and friction contacts are worse for that failure mode),
and the original difficulty was never the pads but the absence of 63
pre-prepared cables -- a cable-preparation problem, solved with ribbon, a
stripper and a solder pot, not a connector problem.

Three consequences, all of which make the board simpler rather than more
complex:

- The 2.54 mm pitch is now a free choice rather than a constraint imposed by
  a mating part, and the pad row costs ~2.5 mm of board depth instead of a
  connector's 4.5-6.6 mm. That is what makes 20 x 20 mm fit **without**
  moving the 74HC165 to TSSOP-16 -- so the hardest-to-solder part in the
  earlier plan is gone, and the BOM is unchanged.
- **Far-end termination needs no footprint.** On the last node in the chain
  the NEXT pad row is bare copper with nothing attached, so the R and C go
  straight onto those pads by hand, on that one board. It is an assembly
  note, not board area.
- Row direction is reversed relative to v1.0: position 1 (3V3) sits at the
  **bottom** of the row and position 7 (5V) at the top, so that the offset
  8th GND pad lands in free space beside 5 V rather than inside the 74HC165's
  courtyard. A v1-to-v2 hop therefore needs its five wires crossed; v2-to-v2
  hops run straight. With soldered wires this is cosmetic, but it must be
  documented or someone will wire a mixed chain mirror-imaged.

The only footprints v2.0 adds over v1.0 are the LED, its 100 nF, a solder
jumper bridging LED DIN to DOUT for the unpopulated case, and a diode
position in the LED's 5 V feed (bridged by a cuttable link, populated only on
node 1, and only if the chosen LED has a 0.7 x VDD data threshold).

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

### node v1.0 <-> v2.0 chain compatibility: THERE IS NONE

> **Correction, 2026-12-05.** This section previously claimed that v2.0 kept
> v1.0's first five pad positions, so the two could share a chain on a
> straight 1:1 cable. **That claim became false** when GND was moved to sit
> between LEDDATA and CLK, and it was not updated. It was caught by review,
> not by use. Left visible rather than silently deleted, because a stale
> wiring table is the most dangerous kind of documentation error: it is
> trusted, it is acted on with a soldering iron, and it destroys hardware.

The two revisions are **electrically incompatible pin for pin**:

```
position:   1     2        3         4     5     6     7
node v1.0   3V3   GND      CLK       LOAD  DATA   -     -
node v2.0   3V3   5V       LEDDATA   GND   CLK   DATA  LOAD
```

Wiring a v1.0 node to a v2.0 node straight across would connect **v1's GND
to v2's 5 V** at position 2, which destroys parts. Position 3 then feeds v2's
LED data line into v1's clock input, and every position after that is wrong
as well.

**Rules that follow, and they are hard rules:**

- **Never mix v1.0 and v2.0 nodes in one chain on a straight cable.** Build a
  chain entirely of one revision. The 118 remaining v1.0 boards are enough
  for a complete 64-square board on their own.
- If a mixed chain is ever genuinely needed, the hop between the two
  revisions must be wired **by function, verified against both physical
  boards**, not by position, and only positions 1 (3V3), 4/2 (GND), 5/3
  (CLK), 7/4 (LOAD) and 6/5 (DATA) have a counterpart at all.
- For a **sensor-only v2.0 build** with no LED, the conductors actually
  needed are positions **1, 4, 5, 6, 7**; 2 (5V) and 3 (LEDDATA) are left
  unconnected.
- The revision is on the silkscreen of every board for exactly this reason.
  Check it before wiring, not after.

The sensing protocol itself is unchanged: one byte per node, bit 7 is the
sensor. Only the physical wire order differs.

---

## 6. Fabrication and build records

Order numbers, invoices, shipping and supplier correspondence are **not
published**. They are personal commercial records: an order number ties to
an account, and a tracking number can expose a delivery address. They live
in `hardware/ORDERS.local.md`, which is gitignored.

What belongs here publicly is the engineering content, and it is already in
section 6a: the panel geometry, the stencil specification, the V-cut and
paste rules, and the assembly constraints that bind the design. Nothing in
the private file is needed to reproduce a board.

The build state that matters technically: **150 boards of node v1.0** were
manufactured as 10 panels of a 5x3 V-cut array at 120 x 82 mm with 5 mm
rails, bare PCB, not depanelized; **32 are assembled and reading
correctly**, and at least ~110 remain unpopulated.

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
