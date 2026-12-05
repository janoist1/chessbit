# Chessbit transmission-line explainer

## Verdict

The model reproduces a plausible false-clock mechanism and the benefit of source damping. It does **not** reproduce the recorded 24-node failure, which started at byte 15 and cleared by byte 19. The Hungarian explainer shows both the measured frame and the calculated frame, and states where they disagree.

| 24-node case | Frame in controller read order |
|---|---|
| Measured 2026-11-09, no series resistors | `80 ×14 · C0 · 40 · 40 · 00 · 80 ×6` |
| Model, no series resistor, 1 MHz | `80 ×3 · 88 ×2 · 00 ×19` |
| Measured, 100 Ω each on CLK and LOAD, 100 kHz–2 MHz | `80 ×24` |
| Model, 100 Ω at the CLK driver, checked at 100 kHz, 1 MHz and 2 MHz | `80 ×24` |

At 1 MHz with the far end open and 0 Ω added at the ESP32, the first modelled rise crosses 2.31 V upwards twice at physical node 15, at 13.64 and 69.68 ns. The model also produces extra edges at other taps. A physical tap number and a received byte position refer to different things once the stream slips.

| Clock | Open end, no added series resistance, node 15 | Open end, 100 Ω at source, node 15 |
|---|---|---|
| 100 kHz | 13.64 ns, 69.69 ns | 23.09 ns |
| 1 MHz | 13.64 ns, 69.68 ns | 23.09 ns |
| 2 MHz | 13.69 ns, 69.67 ns | 23.09 ns |

Times are relative to the beginning of the first 5 ns rising source ramp. The extra crossing survives a twentyfold clock-rate change. Changing the period can change residual ringing at the next edge and the exact frame. It leaves the launched edge rate unchanged.

## What the explainer implements

- Eight guided presets follow the order in `SPEC.md`. The user can vary ground position, driver resistance, clock, edge duration, node count, length, and far-end RC termination. Step 7 also lets the user insert 100 Ω at each bus hop and see the resulting slow transitions and missed clocks.
- The Canvas plots show the wave travelling in both directions, a scope at any tap with both 74HC limits and markers for counted rises, and a cross-section of the seven-conductor ribbon. The calculated frame shows each received byte and the corresponding physical tap's first-rising-half edge count. The measured frame highlights its four changed bytes and the first recovered byte.
- All interface text is Hungarian. The HTML, CSS and JavaScript are inline. The page uses system fonts, has light and dark palettes, and stacks the panels on narrow screens.

## Model and assumptions

- **Geometry.** For round conductors of diameter d at centre spacing s, the model uses `L′ = (μ/π) acosh(s/d)`, `C′ = πε/acosh(s/d)`, and `Z₀ = √(L′/C′)`. The 28 AWG copper diameter is 0.32 mm and the ribbon pitch is 2.54 mm. CLK stays at position 5 and moving GND swaps it with the conductor at the selected position. The nonmagnetic, homogeneous model uses an effective relative permittivity of about 3.15, inferred from the existing study's L′C′ product to preserve its unloaded wave speed. This is a material assumption. It gives L′ = 1.10 µH/m, C′ = 31.69 pF/m, and Z₀ = 187 Ω at one pitch. Tripling the spacing gives 1.55 µH/m, 22.65 pF/m, and 261 Ω. The exact inductance ratio is 1.40 for these dimensions. The 1.5–2× figure in the spec is an approximate rule of thumb. The shaded ribbon span illustrates the loop geometry and the inductance grows logarithmically with spacing.
- **Line and driver.** A lossy LC ladder steps series link currents and shunt voltages on a staggered time grid, with centred local updates for resistors and the RC branch. Series loop loss is 0.5 Ω/m, as in the study. The grid has at least two cells per tap interval and spacing no larger than 11 mm. The default has 144 sections and a 50.5 ps step, below the bare line Courant limit. A 3.3 V Thevenin source has 30 Ω output resistance plus the selected series resistance. The default rise and fall are 5 ns linear 0–100% ramps per the spec. The study's separate comparison uses its 3 ns ramp.
- **Loads and boundaries.** The line has discrete 3.5 pF CP loads, one per tap, at equal intervals starting one interval from the source. The far tap sits at the wire end, which is open beyond it by default. The 24-node measurement has no stated wire length. The default estimates 1.50 m from the 4 m, 64-node chain by preserving length per node. The display estimates loaded impedance and delay by making a separate, uniformly distributed capacitance approximation. At 1.50 m the loaded impedance is about 112 Ω and the one-way estimate is 14.8 ns. An optional 470 pF capacitor in series with a resistor equal to the loaded estimate shunts the far end to GND. The RC choice is illustrative. The capacitor blocks DC and the branch presents approximately its resistor value to a fast edge. The wave plot reconstructs local directional voltages as `(V ± Z₀I)/2` inside the bare two-wire sections. At a settled DC voltage these components are equal. Their changing profiles show the wave motion.
- **Source damping.** The simplified source reflection coefficient `Γ = (Rsource − Z₀)/(Rsource + Z₀)`, using total source resistance and the loaded estimate, moves from about −0.58 at 30 Ω to +0.07 at 130 Ω. The resistor dissipates energy when the reflected current returns. The open end still reflects. With 100 Ω at every hop the 64-node bus gains 63 series resistors or 6.3 kΩ. Their interaction with the distributed capacitance prevents regular clocking at the far tap in the guided 1 MHz case.
- **Digital readout.** The model starts with idle-high SPI mode 2, all registers loaded with `80` and the last DS held low. The ESP32 samples on each falling source edge. Each local rising 2.31 V crossing shifts its register. A crossing back down through the same level allows another shift. The 0.66 V line is monitored as the guaranteed logic-low limit. The high and low limits come from `signal_integrity.py`. They bound the unspecified switching region and are distinct from a Schmitt-trigger threshold pair. The Q7 outputs update after an assumed fixed 20 ns CP-to-Q7 delay. Each register takes its input from its next neighbour's Q7 as seen at that instant. The model packs the sampled bits MSB first. A byte such as `C0` can arise from misalignment in this model, independent of the bench dictionary's floating-input interpretation.
- **Frame calculation.** The solver integrates the first clock periods in sequence from a settled idle state. It skips tails once all voltages and impedance-scaled currents are within 50 µV of equilibrium. A repeated event schedule with matching period-boundary state can be replayed for the rest of the frame. If convergence is unconfirmed after 20 periods, the remaining frame repeats the last period as an estimate and the UI flags that case. The first rising-half scope trace and its edge list always come from explicit integration.

## Limits

The study and the explainer both approximate the return path as a two-wire pair. The actual ribbon, insulation, connectors, board transitions, and adjacent LEDDATA can change capacitance and coupling. The model omits input protection clamps, frequency-dependent loss, ground and supply shifts, near-end LOAD timing, and variation between modules. It uses a single CP switching voltage and a fixed logic propagation delay with no setup or hold model. Voltage peaks above 3.3 V and the inferred digital sequence are therefore model outputs, with limited value as predictions of what any physical register saw. The input state and the physical length of the failed 24-node chain are additional uncertainties.

At the default operating point, refinement from 144 to 288 and 576 sections retained the calculated byte pattern. The second model crossing at node 15 moved from 69.68 to 69.66 ns. A preliminary 72-section grid gave different bytes even though it also showed a double crossing. This is evidence for the analog mechanism, with the detailed chain sequence more sensitive to modelling and resolution.

## ngspice cross-check

`signal_integrity.py` ran successfully with ngspice 44.2 already on PATH. The comparison below configures the JavaScript stepping kernel with the study's 4 m, 64-load, 40-section ladder, fixed 0.70 µH/m and 50 pF/m, uniform shunt capacitance including the taps, and 3 ns edge. It uses the study's 500 ns analysis window and starts from zero volts for its first rising edge. This checks the solver with matched circuits. The explainer's geometry-derived line and discrete tap placement differ from that circuit.

| Added driver R | 10–90% far-end rise, ngspice / JS | Peak far-end voltage, ngspice / JS | Upward crossings of 2.31 V, ngspice / JS |
|---:|---:|---:|---:|
| 0 Ω | 3.1 / 3.12 ns | 5.49 / 5.485 V | 2 / 2 |
| 47 Ω | 3.7 / 3.66 ns | 3.86 / 3.860 V | 1 / 1 |
| 100 Ω | 71.8 / 71.81 ns | 3.30 / 3.303 V | 1 / 1 |

Node v23.11.0 exercised the numerical core and checked the UI event handlers and Canvas drawing calls with mocked surfaces. Static checks covered HTML element references, script syntax, and the absence of external resources. A real browser was never launched, so visual layout at 1200 px and 400 px remains unverified in a browser.
