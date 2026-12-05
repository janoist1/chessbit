# Chessbit node v2 signal-integrity verification

**Verdict.** At 1 and 2 MHz, the nominal 64-node model with the existing 100 Ω source resistors reaches both logic levels with ample time. It also produces repeat crossings at voltages where a 74HC165 can switch. The model therefore leaves a credible phantom-clock and inter-node hold-time risk at both rates. Keep 100 Ω for the first 64-node build and qualify that build before production. Treat 4 MHz as unqualified.

## 1. CLK at 64 nodes, 4 m, and 100 Ω

The model uses a 3.3 V source with 30 Ω output resistance, plus the 100 Ω external resistor, and 5 ns linear edges. At one ribbon pitch from GND the bare pair is about 187 Ω. With 64 discrete 3.5–5 pF taps, the distributed equivalent is 112–99 Ω and the one-way flight estimate is 39–44 ns. Cable and taps total about 351–447 pF. Node 1 is the first board from the controller.

Times below start at the corresponding source ramp. The voltage margins are the minimum distances to the project’s 2.31 V high and 0.66 V low limits from 100 ns after launch until the next source edge. These are engineering screening levels at 3.3 V. The actual CP switching voltage is unspecified, and the two levels do not imply hysteresis. [Nexperia 74HC165 datasheet, Tables 5–7](https://assets.nexperia.com/documents/data-sheet/74HC_HCT165.pdf)

| CLK at 2 MHz, open end | Last upward 2.31 V | Last downward 0.66 V | Late high / low margin |
| --- | ---: | ---: | ---: |
| Node 1, 3.5 pF/tap | 80.9 ns | 81.7 ns | +0.84 / +0.51 V |
| Node 64, 3.5 pF/tap | 43.3 ns | 44.0 ns | +0.74 / +0.41 V |
| Node 1, 5 pF/tap | 91.5 ns | 92.4 ns | +0.69 / +0.35 V |
| Node 64, 5 pF/tap | 48.6 ns | 49.5 ns | +0.54 / +0.21 V |
| Minimum margin anywhere, 5 pF/tap (node 45) | | | **+0.53 / +0.20 V** |

**Node 1 is worst for timing.** It reaches 0.66 V in about 2.8 ns on a rising edge but stays around 1.4–1.5 V until the open-end reflection returns. Its 10–90% rise is 81–92 ns. Node 64 receives the incident and open-end reflected wave together and crosses the high limit earlier. Nominal unclamped CLK extrema over the taps at 1–2 MHz are about −0.01 to 3.31 V.

**Crossing count.** At 1 and 2 MHz all 64 taps cross 0.66 V, 1.65 V and 2.31 V once in the intended direction on each source edge in the nominal models. The same is true at 2.475 V in a separate high-limit sensitivity check. The count inside that band depends on the switching level. On the first rise at 2 MHz and 5 pF/tap, node 2 crosses **1.45 V 15 times** in both Node and ngspice (eight up, seven down). At 3.5 pF/tap, node 24 crosses **1.50 V three times** (two up, one down) in both solvers. The largest in-band reversal at 100 Ω is about 0.10–0.13 V, around nodes 46–56 depending on load and edge. Crossing counts describe the voltage waveform. Which excursions actually clock the register depends on its switching level and response to short pulses.

I reran [the legacy ngspice study](signal_integrity.py). Its far-end peaks at 0, 47 and 100 Ω were 5.49, 3.86 and 3.30 V with two, one and one upward 2.31 V crossings. The legacy circuit uses different line constants, uniformly smeared capacitance and a 3 ns edge. For this report, I drove the [explainer’s stepping kernel](signal-integrity-explainer.html) under Node 23.11 and built a matching all-tap ladder in ngspice 44.2. The nominal ladder has six symmetric LC cells per tap interval (384 cells), 0.5 Ω/m loop loss and discrete loads. Refining to 768 and 1,152 cells changed the latest nominal logic-valid times by less than 0.01 ns. Both solvers agreed on those times within 0.02 ns and reproduced the in-band reversals. The original fixed-2.31 V digital model yields all 64 bytes equal to `80` at 1 and 2 MHz with a fixed 20 ns CP-to-Q7 delay. The 24-node bench result supports source damping. The documented model and bench error patterns without damping differ. [Model formulation and validation limits](EXPLAINER_MODEL.md)

I also used the [PCB routes](sensor-node-v2.kicad_pcb) in a separate ngspice sensitivity run. Each node has 16.3 mm of CLK/LOAD through trace and an 8.05 mm CLK or 4.06 mm LOAD tap route, excluding via height. With assumed 85 Ω PCB traces at 6 ns/m and 5 pF pins, 4 m of ribbon **plus** all board traces pushed the latest CLK crossings to 108 ns high and 109 ns low. With 4 m **including** the through traces (2.96 m of ribbon), CLK reached high by 92.5 ns, but the far tap crossed 0.66 V nine times during a falling half-cycle and finally cleared it by 132.4 ns. Both cases retained one 2.31 V crossing per edge. The PCB impedance and actual assembled cable length are unmeasured.

## 2. Source resistance and clock-rate margin

**Use 100 Ω added at the ESP32 for CLK.** The broad sweep covered 0–1,500 Ω at 1, 2 and 4 MHz. The fine sweep covered 50–120 Ω in 1 Ω steps, four uniform tap loads from 3.5 to 5 pF, and 1 and 2 MHz. With a fixed 30 Ω GPIO and 5 ns edges, the contiguous range around 100 Ω that passed the nominal screen was **61–108 Ω added**. The screen required one crossing at each logic limit, unclamped peaks within −0.5 to 3.8 V, and local valid-high and valid-low pulse widths of at least 120 ns. The voltage guard screens for possible clamp conduction. The pulse-width guard is a conservative reference from the Nexperia 2 V, +125 °C table. Adding a one-crossing check at 1.65 V narrowed the common interval to **93–108 Ω**. Every value in that interval still showed in-band reversals. The sweep found no source resistor that established a threshold-independent production window. [Nexperia 74HC165 datasheet, Tables 4 and 7](https://assets.nexperia.com/documents/data-sheet/74HC_HCT165.pdf)

| Added CLK resistance | Observation from the ribbon-only sweep |
| ---: | --- |
| 0 Ω | Up to ~5.85 V and repeated crossings of 2.31 V. |
| 47 Ω | Up to ~4.08 V. Lower damping buys only ~1–2 ns at the slow tap. |
| 68 Ω | Peak ≤3.67 V, but up to 25 total crossings at 1.65 V in a half-cycle across the tested loads and rates. |
| 100 Ω | Best existing build choice. Worst reversal ~0.13 V, rail excursions ~7 mV, and ~92 ns to the last logic-limit crossing. |
| 120 Ω | Additional 0.66 V crossings with 5 pF/tap. The last crossing can take ~131 ns. |
| 220 Ω | At 2 MHz with 5 pF/tap, the last logic-limit crossing takes ~181 ns and leaves 69 ns before the next source edge. |
| 330 Ω / 680 Ω | With 5 pF/tap, some taps fail to reach 0.66 V within the low half-period at 2 MHz / 1 MHz, respectively. |

At 100 Ω and 5 pF/tap, the nominal worst case is as follows. The last column subtracts the latest local logic-limit crossing from the source half-period. The local pulse widths run from entry into a valid logic level until exit from that same level on the next edge.

| SPI rate | Source half-period | Shortest valid local high / low pulse | Time left before next source edge |
| ---: | ---: | ---: | ---: |
| 1 MHz | 500 ns | 413 / 411 ns | **408 ns** |
| 2 MHz | 250 ns | 162 / 160 ns | **158 ns** |
| 4 MHz | 125 ns | 37 / 35 ns | **33 ns** |

At 4 MHz the nominal 5 pF case also shows multiple crossings at 1.65 V. With 100 Ω fixed, one-factor sensitivity checks at 2 MHz used 3–10 ns ramps, 20–45 Ω GPIO resistance, 3.6–5 m lengths, and up to 6.5 pF effective tap load. They retained one 2.31 V crossing per edge on CLK but produced extra mid-band or 0.66 V crossings. Slowing SPI increases the time budget and leaves the launched edge essentially the same.

## 3. LOAD and the effect of a second pulse

**Keep 100 Ω added at the source for LOAD.** At three pitches from GND, its bare-pair estimate is 261 Ω and its loaded estimate is 123–140 Ω. With 100 Ω and 3.5–5 pF/tap, node 1 is latest to reach the logic limits again, at 90–103 ns high and 91–104 ns low. At node 64 the corresponding ranges are 48–54 ns and 48–55 ns. The nominal 2 MHz-equivalent bus test crosses each outer limit once per edge at every tap. At 5 pF, node 8 crosses 1.65 V on the release at 11.91 ns up, 12.17 ns down and 93.43 ns up. Without the resistor, nominal unclamped peaks reach about 6.2 V and both logic limits are recrossed. The longer PCB sensitivity case increases the latest valid LOAD crossing to about 120 ns.

PL is active low and loads the parallel inputs asynchronously. Two valid low pulses with stable parallel inputs while shifting is idle load the same bits twice. A split low pulse can leave a low interval shorter than the part’s minimum. A low excursion after shifting starts can reload the register or inhibit the intended shift. Recovery from LOAD to the first rising CP edge and delivery of the first Q7 bit to the ESP32 also matter. For initial qualification, use a **500 ns minimum low pulse and a 500 ns minimum delay after release before the first SPI falling edge**, with CLK idle high. Even allowing 120 ns for the modeled line, that leaves 380 ns for the local low interval or release-to-sample interval, respectively. Check the actual firmware and the selected 74HC165’s PL timing. [Nexperia 74HC165 datasheet, function table and Figs. 6 and 9](https://assets.nexperia.com/documents/data-sheet/74HC_HCT165.pdf)

## 4. DATA over one hop

At two pitches from GND the bare-pair estimate is 234 Ω. The 60 mm ribbon flight time is 0.35 ns. With 5 pF at DS and an assumed 30 Ω, 5 ns Q7 driver, the receiver reached both logic levels within **4.0 ns**. Across the 3.5–10 pF, 30–150 Ω, 3–20 ns source scenarios it took **under 18 ns** and crossed each logic limit once per edge. ngspice with the ~22 mm combined board routing and the 100 kΩ DATA_IN pull-down gave 3.4 ns high and 3.8 ns low in the 5 ns case, and up to 17.2 ns with the slower source. The hop alone leaves at least **482 ns at 1 MHz** and **232 ns at 2 MHz** of a half-period under these assumptions.

Those wire margins do not close register timing. Q7 sends bits towards the controller. With a common switching threshold, adjacent CLK skew is about 0.9 ns at 2.31 V or up to 1.4 ns at 1.65 V. With different thresholds on either side of the plateau, skew can be much larger even when each receiver crosses its own threshold just once. For example, at 5 pF node 1 crosses 1.60 V at 88.8 ns and node 2 crosses 1.40 V at 6.1 ns. That would give node 2 an 83 ns head start driving node 1's DS. The threshold pair is a sensitivity example. The chosen part's minimum CP-to-Q7 delay and DS hold requirement govern this case. Nexperia lists a 5 ns DS hold requirement at its tabulated supply points and provides no minimum CP-to-Q7 delay in that table. [Nexperia 74HC165 datasheet, Tables 6–7](https://assets.nexperia.com/documents/data-sheet/74HC_HCT165.pdf)

For the master capture, allowing 91.5 ns for CP at node 1, the explainer’s 20 ns Q7 delay, and 18 ns for a similar return hop leaves roughly **370 ns at 1 MHz**, **120 ns at 2 MHz** and **−5 ns at 4 MHz** before an ideal falling-edge sample. This is illustrative. The actual return lead, GPIO routing, sampling phase, and Q7 delay over voltage and temperature set the hardware margin. [Espressif SPI master timing guidance](https://docs.espressif.com/projects/esp-idf/en/v6.0/esp32/api-reference/peripherals/spi_master.html)

## 5. LEDDATA over one hop

**The 60 mm inter-LED ribbon contributes little pulse-width error under the simulated drive conditions.** At 800 kHz the bit period is 1,250 ns. The Worldsemi datasheet referenced by the PCB gives nominal high pulses of 400 ns and 800 ns, each with a ±150 ns tolerance, and a DIN capacitance of 15 pF. With 5 V drive, 15–20 pF loads, and the same illustrative resistance and edge range as the DATA tests, crossing delays were under 18 ns and the hop changed the high pulse width by under **1 ns** relative to the source ramp measured at the same logic level. Adding the ~26 mm board routing in ngspice gave about 4.1 ns to DIN on either edge in the 30 Ω, 5 ns case. Moving LEDDATA from one to three pitches from GND changed that delay by **0.17 ns** and the channel-induced pulse-width change by **0.02 ns** in that case. The pixels regenerate the signal. The datasheet's DIN-to-DOUT delay can be up to 300 ns per device under its specified test load. That is propagation latency through the chain. [Worldsemi WS2812B datasheet referenced by the PCB](https://cdn-shop.adafruit.com/datasheets/WS2812B.pdf)

The fast-drive, unclamped ngspice examples peaked at 5.97 V at one pitch and 6.38 V at three pitches. Those are model voltages with no protection diodes. The actual DOUT impedance, edge shape and clamp current determine whether there is an overshoot problem. Keep LEDDATA adjacent to GND. Also verify the actual LED revision and first-pixel driver. The PCB-linked LED requires 3.5 V high at 5.0 V, so a direct 3.3 V drive is **0.20 V short even at its nominal rail**. A later WS2812B-V5/W spec gives 0.63 × VDD (3.15 V at 5.0 V) and different pulse timing. [PCB-linked Worldsemi WS2812B](https://cdn-shop.adafruit.com/datasheets/WS2812B.pdf), [Worldsemi WS2812B-V5/W](https://www.world-semi.com/web/userfiles/productfile/WS2812B_V5WDatasheet_V6.1_EN.pdf)

## 6. Far-end RC termination

**Leave the far end open.** With 100 Ω at the source, I swept 100, 110 and 120 Ω at the far end in series with 100, 220, 470 or 1,000 pF to GND. I also checked 140 Ω on LOAD. The series capacitor blocks DC but initially loads the line and delays reaching the final logic level.

At 2 MHz and 5 pF/tap, open-ended CLK has 158 ns of source half-period left after the last valid-level crossing. **110 Ω + 470 pF** reduces that to **33 ns** (latest high 144 ns, low 217 ns), increases the in-band reversal from ~0.13 to ~0.24 V and introduces additional logic-limit crossings. ngspice confirmed the delayed transitions. Even **120 Ω + 100 pF** reduces the reserve to **131 ns**, leaves ~0.13 V of reversal and introduces 0.66 V recrossings. On LOAD at 3.5 pF/tap, **140 Ω + 100 pF** lowers the peak from 3.58 to 3.35 V but cuts timing reserve from 159 to 137 ns and increases the reversal from ~0.16 to ~0.17 V.

## 7. Conductor order

**Keep `3V3  5V  LEDDATA  GND  CLK  DATA  LOAD`.** One pitch is the smallest available spacing and is already used by both CLK and LEDDATA. In the pair model, moving CLK from one to two pitches raises bare impedance from 187 to 234 Ω and increases the latest logic-valid time by 6–7 ns. At 3.5 pF/tap it also introduces 1.65 V recrossings with 100 Ω.

Swapping DATA and LOAD keeps CLK and LEDDATA in place. It moves LOAD from three to two pitches and improves its worst logic-valid time by **3–4 ns**, with the unclamped peak falling from 3.58 to 3.46 V at 3.5 pF/tap. A full-pitch improvement beyond that, achieved by swapping LOAD and LEDDATA in the original order, saves **9–11 ns** on LOAD and gives LEDDATA the larger overshoot reported above. The LOAD firmware guard already absorbs those delays. These are one-pair comparisons. The seven-conductor crosstalk and power-return paths need measurement to rank any rewiring on the actual harness.

## Changes required

- **Production qualification is required on a fully populated 64-node, 4 m assembly.** Use 1 MHz for bring-up with both 100 Ω source resistors. Qualify 2 MHz separately and keep 4 MHz out of the released operating range unless it passes its own timing and functional checks. The simulations establish no need to change the ribbon order, fit a far-end RC, or replace the source resistors before testing.
- **Verify the firmware’s LOAD guard.** If the existing timing is shorter, use the 500 ns low and 500 ns post-release settings for qualification, or establish equivalent measured margin with the actual part and SPI configuration.
- **If the ESP32 directly drives a 5 V, 0.7 × VDD first pixel, add a 5 V AHCT buffer at the controller on LEDDATA**, for example an SN74AHCT1G125 with its active-low enable tied low. Its guaranteed high-input requirement is 2.0 V at a 4.5–5.5 V supply. Set the transmitted pulse and reset times against the purchased LED revision. [TI SN74AHCT1G125 datasheet](https://www.ti.com/lit/ds/symlink/sn74ahct1g125.pdf)

## Residual risk

- **Phantom shifts and same-edge hold.** Probe CLK at the actual CP pins using short local ground connections and low-capacitance probes. Include nodes 1–2, a mid-chain node, nodes 45–56 and node 64. Observe Q7/DS alongside CP, particularly across nodes 1–2. Compare the 512-bit result against nonrepeating known patterns at 1 and 2 MHz, with LEDs idle and updating, at the expected supply, temperature and assembly extremes. The fixed-threshold model and the earlier 24-node read cannot settle this.
- **LOAD and SPI sampling.** Check PL at nodes 1 and 64 during the real frame start and readout. Verify the low pulse, recovery to the first local rising CP and Q7 validity at the first ESP32 sampling edge. Check the actual controller return lead and timing configuration.
- **Ribbon coupling, clamps and power distribution.** Neither solver includes the full ribbon coupling matrix, local supply and ground shifts, assembly-dependent parasitics or clamp current. Check local 3V3, 5V and GND while driving the maximum intended LED load. As an illustration, 4 m of 0.32 mm copper is about 0.86 Ω per conductor. With single-ended power feed and 20 mA uniformly drawn by each of 64 LEDs, the cable alone gives about **0.56 V far-end ground rise** and **1.1 V far-end drop in the local 5 V supply**. The actual feed topology, brightness and current determine those shifts. Check first- and last-pixel DIN pulse widths and levels with the production LED revision.
