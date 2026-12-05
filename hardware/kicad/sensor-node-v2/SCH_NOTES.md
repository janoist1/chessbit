# Chessbit node v2 schematic

Run the generator with KiCad's bundled Python, which the PCB module uses to
import `pcbnew`.

```sh
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 \
  generate_node_v2_sch.py --led 5050 --out out/node-v2.kicad_sch
```

The LED options are `2020`, `3535`, and `5050` (the default). Add
`--diode-link` to place D2 and JP2 and put D1 and C4 on `5V_LED`. Use the same
options when generating the PCB.

## ERC

- The wire pads are passive. `PWR_FLAG` drives `3V3`, `5V`, and `GND` for
  ERC. With the diode link, another flag marks `5V_LED` as driven through
  D2 or JP2, both of which have passive pins.
- `CLK`, `LOAD`, `DATA_IN`, and `LED_IN` reach ordinary input pins and
  need no power flags. U2 pin 7, the unused inverted output, has an explicit
  no-connect marker.
- U1 and D1 are custom symbols embedded in the sheet. Full-severity ERC
  reports a library warning for each when the local KiCad configuration
  lacks a `chessbit` symbol library. The gate runs ERC at error severity.

## Board details

- The board places JP1 on an **open** solder-jumper footprint. The schematic
  shows it open. Bridge it for assemblies that omit D1. With the diode link,
  JP2 starts bridged and can be opened to feed the LED through D2.
- D1 takes its footprint and pin numbers directly from the PCB generator's
  `Gen.LEDS` table. The board assigns `3535` pad 1 to VDD. KiCad 9's stock
  `SK6812MINI` symbol assigns pad 1 to DOUT. The PCB generator marks both
  `3535` and `5050` as unverified against the specific purchased LED.
  Compare that part's datasheet to the board before release.

## Generator dependencies

The generator embeds standard symbols from the installed KiCad 9 libraries.
It relies on their file indentation and pin geometry. It flattens
`74HC165` using the `74LS165` symbol's graphics and pins, following the v1
generator. Re-run the gate after changing the KiCad libraries or PCB pad
assignments.

## Verification

`./check.sh` printed `GATE: PASS` on KiCad 9.0.6. Supplemental checks
covered all six combinations of LED package and diode link. Each passed
error-severity ERC and PCB DRC. Every footprint ID and pad matched, including
the unconnected U2 pin 7.
