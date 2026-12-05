#!/usr/bin/env python3
"""Generate the chessbit node v2 schematic for KiCad 9.

Run with KiCad's bundled Python, as for the PCB generator. The schematic
uses the board generator's package-specific LED footprints and pin numbers.
"""

import argparse
import json
from pathlib import Path
import re
import uuid

from generate_node_v2_pcb import Gen, HC165, KICAD_FP, SENSOR_PINOUTS


SYMBOLS = Path(KICAD_FP).with_name("symbols")
DEFAULT_OUT = "../kicad/sensor-node-v2/sensor-node-v2.kicad_sch"
CAP_FOOTPRINT = "Capacitor_SMD:C_0603_1608Metric"
HALL = "chessbit:DRV5032FA"
RGB = "chessbit:Addressable_RGB_LED"
REGISTER = "74xx:74HC165"
JUMPER_OPEN = "Jumper:SolderJumper_2_Open"
JUMPER_BRIDGED = "Jumper:SolderJumper_2_Bridged"


def u():
    return str(uuid.uuid4())


def quote(text):
    return json.dumps(text, ensure_ascii=False)


def xy(point):
    return " ".join(f"{coordinate:.2f}" for coordinate in point)


def field(name, value, point, *, justify="", hide=False):
    alignment = f" (justify {justify})" if justify else ""
    visibility = " (hide yes)" if hide else ""
    return (f"(property {quote(name)} {quote(value)} (at {xy(point)} 0)"
            f" (effects (font (size 1.27 1.27)){alignment}{visibility}))")


def library_symbol(lib_id):
    library, name = lib_id.split(":")
    text = (SYMBOLS / f"{library}.kicad_sym").read_text(encoding="utf-8")

    def extract(symbol_name):
        # Match the outer indentation so child units stay in the block.
        match = re.search(rf'^\t\(symbol "{re.escape(symbol_name)}"\n.*?^\t\)',
                          text, re.MULTILINE | re.DOTALL)
        if match is None:
            raise ValueError(f"{symbol_name} missing from {library}.kicad_sym")
        return match.group().lstrip()

    symbol = extract(name)
    if lib_id == REGISTER:
        # As in v1, embed the LS165 graphics and pins to make the HC165
        # definition self-contained while retaining the HC165 properties.
        parent = extract("74LS165")
        units = re.findall(r'^\t\t\(symbol "74LS165_.*?^\t\t\)',
                           parent, re.MULTILINE | re.DOTALL)
        if len(units) != 2 or '(extends "74LS165")' not in symbol:
            raise ValueError("Unexpected 74HC165 symbol inheritance in KiCad library")
        symbol = symbol.replace('\n\t\t(extends "74LS165")', "", 1)
        symbol = symbol[:-1].rstrip() + "\n" + "\n".join(
            unit.replace('"74LS165_', '"74HC165_', 1) for unit in units
        ) + "\n\t)"
    return symbol.replace(f'(symbol "{name}"', f'(symbol "{lib_id}"', 1)


def boxed_symbol(lib_id, ref_prefix, value, width, height, pins, datasheet=""):
    name = lib_id.split(":")[1]
    pin_blocks = []
    for kind, label, number, x, y, angle in pins:
        pin_blocks.append(f"""			(pin {kind} line
				(at {x} {y} {angle}) (length 2.54)
				(name {quote(label)} (effects (font (size 1.27 1.27))))
				(number {quote(number)} (effects (font (size 1.27 1.27))))
			)""")
    return f"""(symbol {quote(lib_id)}
		(pin_names (offset 0.762))
		(exclude_from_sim no) (in_bom yes) (on_board yes)
		{field("Reference", ref_prefix, (0, height + 2.54))}
		{field("Value", value, (0, -height - 2.54))}
		{field("Footprint", "", (0, 0), hide=True)}
		{field("Datasheet", datasheet, (0, 0), hide=True)}
		(symbol "{name}_0_1"
			(rectangle (start {-width} {height}) (end {width} {-height})
				(stroke (width 0.254) (type default)) (fill (type background)))
		)
		(symbol "{name}_1_1"
{chr(10).join(pin_blocks)}
		)
		(embedded_fonts no)
	)"""


class Schematic:
    def __init__(self, path):
        self.path = path
        self.root_uuid = u()
        self.lib_symbols = []
        self.body = []

    def wire(self, *points):
        for start, end in zip(points, points[1:]):
            self.body.append(f"""	(wire
		(pts (xy {xy(start)}) (xy {xy(end)}))
		(stroke (width 0) (type default)) (uuid "{u()}")
	)""")

    def glabel(self, net, point, angle):
        justify = "left" if angle in (0, 90) else "right"
        self.body.append(f"""	(global_label {quote(net)}
		(shape passive) (at {xy(point)} {angle}) (fields_autoplaced yes)
		(effects (font (size 1.27 1.27)) (justify {justify}))
		(uuid "{u()}")
		{field("Intersheetrefs", "${INTERSHEET_REFS}", point, hide=True)}
	)""")

    def stub(self, pin, net, dx=-5.08):
        label = (pin[0] + dx, pin[1])
        self.wire(pin, label)
        self.glabel(net, label, 180 if dx < 0 else 0)

    def junction(self, point):
        self.body.append(f'\t(junction (at {xy(point)}) (diameter 0)'
                         f' (color 0 0 0 0) (uuid "{u()}"))')

    def no_connect(self, point):
        self.body.append(f'\t(no_connect (at {xy(point)}) (uuid "{u()}"))')

    def note(self, text, point, size=1.27):
        self.body.append(f"""	(text {quote(text)} (at {xy(point)} 0)
		(effects (font (size {size} {size})) (justify left)) (uuid "{u()}")
	)""")

    def symbol(self, lib_id, ref, value, point, pins, footprint="", *,
               angle=0, ref_at=None, val_at=None, center=False,
               hide_ref=False, datasheet=""):
        x, y = point
        ref_at = ref_at or (x + 2.54, y - 2.54)
        val_at = val_at or (x + 2.54, y)
        justify = "" if center else "left"
        pin_lines = "\n".join(f'\t\t(pin "{pin}" (uuid "{u()}"))' for pin in pins)
        self.body.append(f"""	(symbol
		(lib_id {quote(lib_id)}) (at {xy(point)} {angle}) (unit 1)
		(exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no)
		(uuid "{u()}")
		{field("Reference", ref, ref_at, justify=justify, hide=hide_ref)}
		{field("Value", value, val_at, justify=justify)}
		{field("Footprint", footprint, point, hide=True)}
		{field("Datasheet", datasheet, point, hide=True)}
{pin_lines}
		(instances
			(project {quote(self.path.stem)}
				(path "/{self.root_uuid}" (reference {quote(ref)}) (unit 1))
			)
		)
	)""")

    def power_flag(self, ref, point):
        x, y = point
        self.symbol("power:PWR_FLAG", ref, "PWR_FLAG", point, ("1",),
                    val_at=(x, y - 3.81), center=True, hide_ref=True)

    def save(self):
        lib_block = "\n\t\t".join(self.lib_symbols)
        doc = f"""(kicad_sch
	(version 20250114)
	(generator "generate_node_v2_sch")
	(generator_version "9.0")
	(uuid "{self.root_uuid}")
	(paper "A4")
	(title_block
		(title "chessbit sensor node v2")
		(rev "v2.0")
		(company "chessbit")
	)
	(lib_symbols
		{lib_block}
	)
{chr(10).join(self.body)}
	(sheet_instances (path "/" (page "1")))
	(embedded_fonts no)
)
"""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(doc, encoding="utf-8")


def add_logic(sch):
    sch.note("Hall sensor and shift register", (25.4, 20.32), size=1.8)
    sensor = SENSOR_PINOUTS["drv5032-sot23"]
    datasheet = "https://www.ti.com/lit/ds/symlink/drv5032.pdf"
    sch.lib_symbols.append(boxed_symbol(HALL, "U", "DRV5032FA", 6.35, 3.81, (
        ("power_in", "VCC", sensor["vcc"], -8.89, 1.27, 0),
        ("output", "OUT", sensor["out"], 8.89, 0, 180),
        ("power_in", "GND", sensor["gnd"], -8.89, -1.27, 0),
    ), datasheet))
    sch.symbol(HALL, "U1", "DRV5032FA", (48.26, 68.58), sensor.values(),
               "Package_TO_SOT_SMD:SOT-23", ref_at=(41.91, 59.69),
               val_at=(41.91, 62.23), datasheet=datasheet)
    sch.stub((39.37, 67.31), "3V3")
    sch.stub((39.37, 69.85), "GND")
    sch.symbol(REGISTER, "U2", "74HC165", (109.22, 63.5), HC165.values(),
               "Package_SO:SOIC-16_3.9x9.9mm_P1.27mm",
               ref_at=(111.76, 39.37), val_at=(111.76, 41.91),
               datasheet="https://assets.nexperia.com/documents/data-sheet/74HC_HCT165.pdf")
    # Show the push-pull Hall output driving D7 directly.
    sensor_tap = (71.12, 68.58)
    sch.wire((57.15, 68.58), sensor_tap, (96.52, 68.58))
    sch.wire(sensor_tap, (71.12, 63.5))
    sch.glabel("S", (71.12, 63.5), 90)
    sch.junction(sensor_tap)

    for y, net in ((48.26, "DATA_IN"), (73.66, "LOAD"),
                   (78.74, "CLK"), (81.28, "GND")):
        sch.stub((96.52, y), net)
    sch.stub((121.92, 48.26), "DATA_OUT", dx=5.08)
    sch.no_connect((121.92, 50.8))  # The inverted serial output has no PCB net.
    sch.wire((109.22, 40.64), (109.22, 34.29))
    sch.stub((109.22, 34.29), "3V3")
    sch.wire((109.22, 88.9), (109.22, 93.98))
    sch.stub((109.22, 93.98), "GND", dx=5.08)

    # D0 loads the live-node marker. D1–D6 always load zeros.
    sch.stub((96.52, 50.8), "3V3")
    ground_taps = [(91.44, 53.34 + index * 2.54) for index in range(6)]
    sch.wire(*ground_taps)
    for x, y in ground_taps:
        sch.wire((x, y), (96.52, y))
    sch.stub(ground_taps[-1], "GND")
    for tap in ground_taps[1:]:
        sch.junction(tap)

    # R1 makes the final node's undriven serial input shift in zeros.
    sch.symbol("Device:R", "R1", "100k", (48.26, 44.45), ("1", "2"),
               "Resistor_SMD:R_0603_1608Metric")
    sch.wire((48.26, 40.64), (48.26, 38.1))
    sch.stub((48.26, 38.1), "DATA_IN")
    sch.wire((48.26, 48.26), (48.26, 50.8))
    sch.stub((48.26, 50.8), "GND")


def add_logic_supply(sch):
    sch.note("Logic supply", (25.4, 107.95), size=1.8)
    caps = [(43.18, "100n"), (68.58, "100n"), (93.98, "1u")]
    for index, (x, value) in enumerate(caps, start=1):
        sch.symbol("Device:C", f"C{index}", value, (x, 130.81), ("1", "2"),
                   CAP_FOOTPRINT)
        sch.wire((x, 123.19), (x, 127))
        sch.wire((x, 134.62), (x, 138.43))
    # The wire pads are passive, so the shared rails need explicit drivers for ERC.
    for y, net, flag in ((123.19, "3V3", "#FLG01"), (138.43, "GND", "#FLG02")):
        taps = [(x, y) for x, _ in caps]
        end = (121.92, y)
        sch.stub(taps[0], net)
        sch.wire(*taps, end)
        for tap in taps:
            sch.junction(tap)
        sch.power_flag(flag, end)


def add_led(sch, led, diode_link):
    sch.note("Addressable LED", (160.02, 20.32), size=1.8)
    library, footprint, pins, _ = Gen.LEDS[led]
    value = "SK6812MINI" if led == "3535" else "WS2812B"
    supply = "5V_LED" if diode_link else "5V"
    # Draw the same functional symbol for every package, numbering each
    # terminal from the board table so the visible pinout matches the pads.
    sch.lib_symbols.append(boxed_symbol(RGB, "D", value, 7.62, 6.35, (
        ("input", "DIN", pins["din"], -10.16, 0, 0),
        ("output", "DOUT", pins["dout"], 10.16, 0, 180),
        ("power_in", "VDD", pins["vdd"], 0, 8.89, 270),
        ("power_in", "GND", pins["gnd"], 0, -8.89, 90),
    )))
    sch.symbol(RGB, "D1", value, (190.5, 55.88), pins.values(),
               f"{library}:{footprint}", ref_at=(201.93, 49.53),
               val_at=(201.93, 52.07))
    sch.stub((180.34, 55.88), "LED_IN")
    sch.stub((200.66, 55.88), "LED_OUT", dx=5.08)

    sch.symbol("Device:C", "C4", "100n", (247.65, 55.88), ("1", "2"),
               CAP_FOOTPRINT)
    sch.wire((190.5, 46.99), (190.5, 43.18))
    sch.stub((190.5, 43.18), supply)
    if diode_link:
        sch.wire((190.5, 43.18), (247.65, 43.18))
    else:
        tap = (222.25, 43.18)
        sch.wire((190.5, 43.18), tap, (247.65, 43.18))
        sch.power_flag("#FLG03", tap)
        sch.junction(tap)
    sch.wire((247.65, 43.18), (247.65, 52.07))
    sch.wire((190.5, 64.77), (190.5, 68.58), (247.65, 68.58), (247.65, 59.69))
    sch.stub((190.5, 68.58), "GND")
    sch.junction((190.5, 43.18))
    sch.junction((190.5, 68.58))

    sch.symbol(JUMPER_OPEN, "JP1", "LEDBYP", (190.5, 83.82), ("1", "2"),
               "Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm",
               ref_at=(190.5, 77.47), val_at=(190.5, 80.01), center=True)
    sch.stub((186.69, 83.82), "LED_IN")
    sch.stub((194.31, 83.82), "LED_OUT", dx=5.08)
    sch.note("Bridge JP1 when D1 is unpopulated", (225.0, 83.82))


def add_diode_link(sch):
    sch.note("LED supply link", (160.02, 96.52), size=1.8)
    # Rotate both symbols to put pad 2 (5V, diode anode) on the left.
    sch.symbol("Device:D", "D2", "1N4148", (208.28, 111.76), ("1", "2"),
               "Diode_SMD:D_SOD-123", angle=180, ref_at=(208.28, 105.41),
               val_at=(208.28, 107.95), center=True)
    sch.symbol(JUMPER_BRIDGED, "JP2", "5VLNK", (208.28, 124.46), ("1", "2"),
               "Jumper:SolderJumper-2_P1.3mm_Bridged_RoundedPad1.0x1.5mm",
               angle=180, ref_at=(208.28, 118.11),
               val_at=(208.28, 120.65), center=True)
    for x, pin_x, net, flag, dx in (
            (190.5, 204.47, "5V", "#FLG03", -5.08),
            (228.6, 212.09, "5V_LED", "#FLG04", 5.08)):
        tap = (x, 111.76)
        sch.wire((pin_x, 111.76), tap, (x, 124.46), (pin_x, 124.46))
        sch.stub(tap, net, dx=dx)
        sch.junction(tap)
        # On the LED side, both the diode and the jumper have passive pins.
        sch.power_flag(flag, tap)
    sch.note("Open JP2 to power D1 through D2", (188, 132.08))


def add_connectors(sch):
    sch.note("Wire pads", (25.4, 151.13), size=1.8)
    footprint = "Connector_PinHeader_2.54mm:PinHeader_1x07_P2.54mm_Vertical"
    for ref, value, x, led, data in (
            ("J1", "CTRL", 55.88, "LED_IN", "DATA_OUT"),
            ("J2", "NEXT", 109.22, "LED_OUT", "DATA_IN")):
        sch.symbol("Connector_Generic:Conn_01x07", ref, value, (x, 166.37),
                   range(1, 8), footprint, ref_at=(x + 2.54, 158.75),
                   val_at=(x + 2.54, 161.29))
        for i, net in enumerate(("3V3", "5V", led, "GND", "CLK", data, "LOAD")):
            sch.stub((x - 5.08, 158.75 + i * 2.54), net)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--led", choices=Gen.LEDS, default="5050")
    parser.add_argument("--diode-link", action="store_true",
                        help="add the diode and bridged jumper in the LED supply")
    parser.add_argument("--out", type=Path, default=Path(DEFAULT_OUT))
    args = parser.parse_args()

    sch = Schematic(args.out)
    lib_ids = ["Device:C", "Device:R", "Connector_Generic:Conn_01x07",
               "power:PWR_FLAG", REGISTER, JUMPER_OPEN]
    if args.diode_link:
        lib_ids += ["Device:D", JUMPER_BRIDGED]
    sch.lib_symbols.extend(library_symbol(lib_id) for lib_id in lib_ids)
    add_logic(sch)
    add_logic_supply(sch)
    add_led(sch, args.led, args.diode_link)
    if args.diode_link:
        add_diode_link(sch)
    add_connectors(sch)
    sch.save()
    print("wrote", args.out)


if __name__ == "__main__":
    main()
