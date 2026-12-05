# CHESSBIT DECISION RECORD — Sensor Strip v1

> Addendum 2 (user requirement, 2026-07-23): the PRIMARY topology is now the
> per-square "chessbit node" module (24x24 mm, one per square, chained with
> SOLDERED wires -- no connectors), per the project's founding concept: one
> module design retrofits any board size. This supersedes D6's strip-primary
> choice; the strip remains the documented alternative for volume builds and
> is protocol-compatible (mixed chains work). The crimp-reliability concern
> behind D8 is moot for soldered chains; a per-row "sub-master" collector was
> evaluated and rejected (saves ~$4/board -- the 74HC165 is $0.06 -- while
> adding a second module type and star wiring).

> Addendum (implementation): the final strip layout is 26 mm wide (not the 22 mm assumed below), i.e. a 50 mm-pitch strip is 400×26 mm (~15:1); R6 aspect-ratio risk is correspondingly milder.

> Addendum 3 (node v2, 2026-12-05): v2 is recommended for new node builds.
> The 20 × 20 mm outline leaves wiring clearance near a 24 mm square pitch.
> The two seven-pad solder rows add 5 V and LED data, and local decoupling
> moves next to the ICs. Mounting holes were removed because the build uses
> foam tape. The optional WS2812B 5050 is soldered by hand after hot air.
> For a sensor-only build, leave the LED unpopulated, bridge `JP1` to pass
> LED data through, and use five conductors on the same board.
>
> The deciding feature is the D0 marker. v2 ties D0 to 3V3 so a live node
> can be counted whether its square is occupied or empty. On v1, an occupied
> square and a dead node both read `0x00`. v2 has passed design verification
> and has yet to be fabricated. v1 remains a choice for builders with boards
> in hand or who want the proven build (150 fabricated, 32 assembled and
> reading correctly). **Never mix v1 and v2 nodes in one chain.** A
> straight-across hop connects v2's 5 V to v1's GND. See [VERSIONS.md](VERSIONS.md)
> for the full revision record and the open system-level checks.

Date: 2026-07-23. Basis: 5 specialist reports, cross-checked. Conflicts found and resolved: 3 (magnet size, connector pin count, prior-art sensor variant).

## Cross-check results

**A. Sensor Bop vs magnet field at real distance.** Real gap = wood (4–12 mm) + felt (0.5–1.5 mm) + foam tape (1 mm) + SOT-23 package/die height (~1.2 mm) ≈ wood + 2–3 mm. Sensor and magnet reports' field models agree to <2% (6.7 vs 6.8 mT for 6x3 N42 @12 mm; 11.3 vs 11.4 mT for 8x3), so the physics is trustworthy. Against DRV5032FA worst-case Bop ±4.8 mT, with 8x3 N42: **z=8 mm (6 mm wood): 29.5 mT = 6.1x margin; z=12 mm (10 mm wood): 11.4 mT = 2.4x margin; z=14–15 mm (12 mm wood): 6.5–8 mT = 1.35–1.65x — below the 2x design floor.** The sensor report's primary magnet (6x3 N42) gives only 1.4x at z=12 — REJECTED in favor of the magnet report's 8x3. Crosstalk with 8x3 stays ≥1.9x below the 1.5 mT min-Bop unit on ≥45 mm squares. CONSISTENT with the resolutions in D2/D3 below.

**B. Output type vs pull-up plan.** DRV5032FA is push-pull CMOS; the chain report's 10 kΩ pull-ups apply only to open-drain sensors and it explicitly exempts DRV5032. CONSISTENT — pull-ups deleted from BOM (D4). Output is active-low on field (this is the switch behavior, not open-drain wiring), so firmware inversion is still required.

**C. Sample rate vs scan/debounce.** FA free-runs at 13.3–37 Hz (75 ms worst); scan loop at 50 Hz + 125 ms timestamp debounce gives ~200 ms worst-case detection — fine for OTB including blitz. Scanning faster than ~50–100 Hz gains nothing (sensor sample period is the floor). CONSISTENT. Prior art's "80 Hz preferred" is overruled: no 80 Hz omnipolar SOT-23 variant exists (DG is unipolar X2SON).

**D. Connector/fab vs electrical.** CONFLICT: fab report chose 5-pin JST XH; chain report's signal-integrity plan requires a GND conductor adjacent to SCK (6-wire hop: 3V3, GND, SCK, GND, PL, DATA). Resolved in favor of the electrical plan: 6-pin XH (D8). Everything else (strip-to-strip Q7→DS hops, multi-drop CP/PL, carrier-sheet ground plane pressure-fit) is consistent.

**E. Prior-art contradictions.** (1) Prior art recommends DRV5032**DU** — wrong: DU in SOT-23 is unipolar south-only, reimposing the magnet-polarity discipline that killed A3144 builds; FA omnipolar stands. (2) Prior art's 12x1 mm steel flux-spreader disc conflicts with the magnet report's "no ferrous material in the sensor plane" rule and is unverified for retrofit (disc sits between magnet and sensor, may shunt flux away) — demoted to experiment, not baseline. (3) Prior art's lateral-offset warning (field drops several-fold at 10–15 mm off-center) is real and NOT captured in the on-axis margin numbers — carried as risk R1. (4) Prior art validates the core architecture: always-powered digital sensors + 74HC165 chain sidesteps the two worst documented failure modes (power-gating settle time, matrix ghosting).

## Final decisions (binding)

1. **Sensor: TI DRV5032FADBZR (SOT-23, LCSC C140921), one per square.** Omnipolar (magnet polarity never matters at assembly), push-pull (zero pull-ups), 1.65–5.5 V, Bop ±4.8 mT max, 1.6 µA avg; ~$0.18@100, JLCPCB-assembleable. TO-92 sibling DRV5032FALPG (C3716252) approved for hand-built prototypes only.

2. **Magnet: 8x3 mm axial NdFeB disc, N42 minimum (buy N45 where stocked, e.g. supermagnete S-08-03-N), one per piece, pole face down, epoxied in an 8.5x3.5 mm recess under the felt, all same pole down.** 2.4x margin over worst-case Bop at 10 mm wood and 74x own/neighbor ratio at 40 mm lateral; same-pole convention costs nothing and preserves a polarity-coding upgrade path. Exception: 6x3 N42 on boards with ≤45 mm squares (crosstalk margin); see D3 for >10 mm wood.

3. **Thick-board rule: wood >10 mm requires either 3–4 mm routed pockets under each square center or 10x3 mm N42 magnets (needs ≥45 mm squares).** 8x3 at z=15 mm is only 6.5 mT = 1.35x — below the 2x design floor (own field ≥9.6 mT, neighbor <1.5 mT).

4. **Pull-ups: NONE on sensor outputs.** Push-pull CMOS drives 74HC165 D-inputs directly; a pull-up would fight nothing but waste board area — do not even place DNP footprints per square. Decoupling instead: 100 nF X7R at every sensor VCC and every 74HC165 VCC pin, 10 µF bulk per strip (70 unsynchronized 2.7 mA/40 µs sample pulses).

5. **SPI: ESP32 hardware SPI, mode 2 (polarity=1, phase=0), 1 MHz, MSB-first; PL idle HIGH, pulsed low ~1–2 µs to latch; CE hard-grounded on every chip; 100 Ω series resistors on CP and PL at the ESP32 end.** Mode 2 samples the pre-loaded bit before the first shift edge with no launch/sample race; 1 MHz gives 3.5x margin over the ~140 ns worst-case cable+tpd lag on a 4 m chain (hard ceiling 4 MHz — never approach it). Mode 0 at ≤2 MHz is the documented fallback if a bit-rotation is observed. RS is 100 Ω, not the 47 Ω lower end of the simulated range: `make sim-si` shows 100 Ω is the only value with zero overshoot at the far end of the 4 m chain (3.30 V vs 3.86 V), and its 72 ns far-end rise is still only 14 % of the 500 ns half-period. 47 Ω would only buy headroom for a clock rate this design forbids anyway.

6. **Strip topology: one full-length 8-square strip per row (no half-strips), 1x Nexperia 74HC165D,653 (LCSC C5613) per strip, 8 strips chained Q7→DS, first DS and all unused D-inputs grounded, last Q7 → MISO.** JLCPCB quotes show zero cost advantage to half-strips ($13.90/10 full vs $14.20/20 half) while halves double connectors and cable joints. One KiCad layout parameterized per square pitch (40/45/50/55/57 mm); gerber variant per board size.

7. **Fab: JLCPCB, 2-layer FR4, 1.6 mm (not thinner), HASL, qty 10 per pitch variant, balanced copper pours both layers; JLCPCB Economic PCBA for the SMT side from board #2 onward; PCBWay backup only.** 1.6 mm + carrier-sheet mounting neutralizes the IPC-allowed 3.45 mm bow on a 460 mm strip.

   **Correction (2026-07-29, verified in the JLCPCB parts library during a live quote):** C5613 is **Extended**, not Basic as recorded above — as are C140921 (DRV5032FA) and C1591 (100 nF). Only C15849 (1 µF) and C25803 (100 k) are Basic. Three extended types cost $6.14 in extended-parts fees per order, independent of quantity. Second correction: **"Panel by JLCPCB" disqualifies Economic PCBA** ("The PCB specs you chose are not supported for Economic PCBA"); Economic requires Single PCB delivery. This forces a choice, because panelizing is what makes the bare board cheap — at 75 pcs the bare PCB is $10.00 panelized (5 panels of a 5x3 V-cut array, 120x82 mm) versus $35.10 as single boards, the gap being almost entirely the $16.80 per-piece electrical test that panels avoid. So the real options are panel + Standard PCBA, or single + Economic PCBA; which wins depends on the assembly quote.

   **Build decision (2026-08-16, binding): no factory assembly — the nodes are hand-assembled.** PCBWay's turnkey quote for 75 pcs came to $224.99, of which the assembly alone was **$152.15** (62% of the total, $2.03 per board for 6 placements) and was never itemized despite three requests. Bare panels plus a stencil cost ~$65 all-in, so the assembly buys back roughly $170 for about 8 hours of work — and the chain already commits ~630 hand-soldered wire joints, next to which 450 stencil-printed placements are the smaller half of the job. JLCPCB Economic PCBA (~$115 extrapolated) was noted as the middle option and declined. Three consequences, all now in effect: **(a)** the boards must ship **as panels, NOT depanelized** — free depaneling is now a liability, because the panel is what holds 15 boards flat during paste printing and reflow; **(b)** a **stencil for the panel array** (frameless, 0.1–0.12 mm, fiducials) is part of the order, not the single 24×24 mm board; **(c)** order **100 pcs, not 75** — the first panel is a learning panel and 64 must survive. Verified while preparing this: the F.Paste apertures are exactly 1:1 with the pads (SOIC 1.95×0.6, 0603 0.9×0.95, SOT-23 1.475×0.6) and the THT rows carry no paste, so the existing gerbers are stencil-ready.

   **Layout consequence (2026-08-16): GND zones changed from `ZONE_CONNECTION_FULL` to `ZONE_CONNECTION_THT_THERMAL`.** Solid copper on the J1/J2 wire pads is what turns a hand-soldered wire joint into a cold one, and there are 128 of them per board set. Thermal relief on *all* pads was tried first and fails DRC — U2's cramped GND pads resolve only one spoke against the 2-spoke minimum (`starved_thermal`) — so relief is applied to the through-hole pads only; the SMD pads reflow on a hotplate that heats the whole panel anyway. DRC clean, netlist unchanged (7 nets, 36 pads), gerbers regenerated. **The gerbers uploaded to JLCPCB before this date are stale** — dimensionally identical (same outline, layer count, holes, clearances), so quotes still hold, but the final revision must be uploaded at order time.

8. **Connector: JST XH 2.5 mm, 6-pin side-entry — S6B-XH-A(LF)(SN) — one per strip end, bottom side, pins trimmed ≤1 mm; pinout 3V3 / GND / SCK / GND / PL / DATA (DATA_IN upstream, DATA_OUT downstream, same position → identical straight pre-crimped 6P cables everywhere).** Overrides the fab report's 5-pin pick: the chain report's ground-adjacent-to-clock requirement is the multi-drop double-clocking mitigation and costs one pin. Look up the S6B LCSC code at order time (the C263757 in the fab report is the 5-pin S5B — do not order it).

9. **Mounting: 4–6 mm MDF/plywood carrier sheet, all strip mounting holes drilled from one CAD template at exact row pitch, strips attached sensors-up with M2 screws or 1 mm foam tape, carrier pressed to board underside with 1 mm foam tape (or screwed to frame).** Locks square-to-sensor registration mechanically and pulls strips flat, and every extra mm of air gap directly eats magnetic margin (see A).

10. **Firmware: 50 Hz chain scan (64 µs SPI + latch), timestamp-based 125 ms debounce, final-state legal-move matching (LiBoard algorithm: position + occupancy bitboard + recently-lifted set), promotion defaults to queen with app override.** Final-state matching makes capture ordering and castling sequence irrelevant — the documented failure of OPENCHESSBOARD's two-event algorithm; timestamps (not loop counts) absorb MicroPython GC jitter.

## Unresolved risks (document these)

- **R1 — Lateral placement tolerance (top risk):** all margin numbers are on-axis; field drops several-fold 10–15 mm off-center, and 57 mm squares invite off-center placement. Bench-test the worst case (thickest wood, piece at square corner) on a 1-square jig before ordering 8 strips. The prior-art steel-disc flux spreader is an unverified experiment for retrofits (may shunt flux away from the sensor).
- **R2 — Stack-height creep:** every mm added by felt pads, pin stubs, or lazy carrier pressure halves margin every 2–3 mm; enforce trimmed pins ≤1 mm and re-measure the real stack per board model.
- **R3 — Bop spread:** units range 1.5–4.8 mT; a board can pass with typical parts and still have sporadic dead squares (weak-field) or sticky squares (40 mm-pitch crosstalk vs 0.5 mT min Brp). Design rules in D2/D3 handle it; do not relax them from bench results on a handful of sensors.
- **R4 — SPI mode is master-dependent:** verify once with a grounded test input; if the image is bit-rotated, switch mode 2↔0.
- **R5 — 74HC165 3.3 V numbers are interpolated** (datasheets characterize 2/4.5/6 V only); safe at 1 MHz, do not raise the clock on faith.
- **R6 — JLCPCB manual audit:** 460x22 mm is ~21:1 aspect ratio; instant quote accepted it but engineering review may bounce; 230 mm half-strip is the pre-quoted fallback.
- **R7 — Hidden steel:** staples/screws in the board and steel weights in piece bases distort or shunt flux — inspect one sacrificial piece and sweep the board before committing.
- **R8 — Firmware edge cases from prior art:** stale lifted-set phantom captures, slid pieces triggering intermediate squares, slow castling producing up to 4 stable intermediate states, power-loss game recovery.
- **R9 — Procurement snapshots (2026-07-23):** LCSC stock/prices, JLCPCB quotes, and magnet grades (cheap suppliers overstate) must be re-verified at order time; AH1803 runner-up datasheet (DS31193) was never fetched — irrelevant unless the primary becomes unavailable.
- **R10 — Under-board clearance:** side-entry XH stack needs ~9–10 mm depth at the borders; if absent, fall back to JST PH 2.0 mm (6-pin) and accept thinner wire.
