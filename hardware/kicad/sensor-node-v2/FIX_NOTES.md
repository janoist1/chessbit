# Manufacturing review fixes

## Board and stencil

- Both v2 generators tie U2 pin 11 (D0) to 3V3. D1–D6 remain grounded, D7 still carries the Hall output, and R1 still pulls the last node's serial input low. The PCB routes D0 to U2's supply via B.Cu, between CLK and DATA_OUT and around the CE ground stitch.
- All LED variants omit D1's four F.Paste openings. The copper and mask lands are available for the post-reflow hand-soldering step. The default 5050 stencil has 29 paste apertures per site with C4 fitted.
- On the 5050 variants, align the LED chamfer with the clipped silkscreen corner at pad 3 (GND, upper left viewed from the component side). The VDD text is by pad 1 at the lower right. This follows the Worldsemi WS2812B-V5/W V6.1 mechanical and pin drawings on page 2. CTRL and NEXT are printed on the component side above the corresponding pad rows. [Worldsemi drawing](https://www.world-semi.com/web/userfiles/productfile/WS2812B_V5WDatasheet_V6.1_EN.pdf#page=2)

## Firmware and bench

Set `NODE_HW_REV` in `firmware/config.py`. The host bench reads the repository copy. Deploy the same setting and the updated firmware library to the ESP32 for its standalone firmware and jig scripts.

| Setting | Empty | Magnet | Dead or missing | Stuck high |
|---|---|---|---|---|
| `1` (default) | `0x80` | `0x00` | `0x00` can also mean no reply | `0xFF` in node diagnostics |
| `2` (D0 marker) | `0x81` | `0x01` | `0x00` or another byte missing D0 | `0xFF` |

V1 bench commands keep the configured `NODES_WIRED = 32`. V2 measures responding nodes from D0, excludes `0xFF`, and keeps each reading at its original byte position. Firmware emits a `chain` event when the live or fault counts change. An unknown reading holds the square's last debounced state and restarts its debounce timer. At startup, a square with no reading starts empty in the occupancy state, with the missing reply included in the diagnostic count. Strip mode uses its existing eight-sensor byte format.

## Limits

- Select one revision for the whole chain. An open DATA joint or a dead node at the end can hide other nodes. The v2 count measures visible replies, so compare it with the physical build count during bring-up.
- D0 establishes that the register returned the marker. Confirm the Hall sensor separately with a magnet. A corrupted byte can still carry bit 0 high.
- The 5050 chamfer uses the KiCad footprint's clipped silkscreen outline. Recheck that corner and the exact LED lot's terminal positions if the package or footprint library changes. The alternate packages retain their existing pin-1 guides.
- Regenerate the v2 board, schematic and fabrication plots from the edited generators for release. Existing checked-in artwork predates these fixes.

## Verification

`./check.sh` printed `GATE: PASS` for all six LED and diode configurations, with 50 firmware unit tests. The exported 5050 paste Gerber has 29 flashes. Separate all-severity DRC runs reported only library footprint differences for D1, J1 and J2, where the generators customize paste, copper or silkscreen. I inspected the chamfer, VDD and direction labels on the exported front artwork for both 5050 variants. Physical bench validation remains pending.
