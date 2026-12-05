#!/usr/bin/env python3
"""Generate /Users/i/Dev/chessbit/hardware/kicad/sensor-strip/sensor-strip.kicad_sch."""
import re
import uuid

SCRATCH = "/private/tmp/claude-501/-Users-i-Dev-chessbit/b9b15dbb-3041-439e-a806-a0b3211a4845/scratchpad"
OUT = "/Users/i/Dev/chessbit/hardware/kicad/sensor-strip/sensor-strip.kicad_sch"
PROJECT = "sensor-strip"

ROOT_UUID = str(uuid.uuid4())


def u():
    return str(uuid.uuid4())


def load(name):
    return open(f"{SCRATCH}/sym_{name}.sexp").read()


def indent_block(text, level):
    """Re-indent an extracted symbol block (originally at 1 tab) to `level` tabs."""
    lines = text.split("\n")
    out = []
    for i, ln in enumerate(lines):
        stripped = ln.lstrip("\t")
        depth = len(ln) - len(stripped)
        # original block starts at depth 0 for first line? extracted text starts with '(symbol'
        out.append("\t" * (level + depth) + stripped)
    return "\n".join(out)


def rename_symbol(text, old, new_top):
    """Rename top-level symbol name to lib:name form; keep sub-unit names."""
    return text.replace(f'(symbol "{old}"', f'(symbol "{new_top}"', 1)


# ---------------------------------------------------------------- lib symbols
lib_syms = []

for short, lib in [("C", "Device"), ("R", "Device"),
                   ("Conn_01x06", "Connector_Generic")]:
    t = load(short)
    lib_syms.append(rename_symbol(t, short, f"{lib}:{short}"))

for short in ["+3V3", "GND", "PWR_FLAG"]:
    t = load(short.replace("+", "p"))
    lib_syms.append(rename_symbol(t, short, f"power:{short}"))

# Flattened 74HC165: 74LS165 body/pins + 74HC165 properties.
hc165 = """(symbol "74xx:74HC165"
	(exclude_from_sim no)
	(in_bom yes)
	(on_board yes)
	(property "Reference" "U"
		(at -7.62 19.05 0)
		(effects
			(font
				(size 1.27 1.27)
			)
		)
	)
	(property "Value" "74HC165"
		(at -7.62 -21.59 0)
		(effects
			(font
				(size 1.27 1.27)
			)
		)
	)
	(property "Footprint" ""
		(at 0 0 0)
		(effects
			(font
				(size 1.27 1.27)
			)
			(hide yes)
		)
	)
	(property "Datasheet" "https://assets.nexperia.com/documents/data-sheet/74HC_HCT165.pdf"
		(at 0 0 0)
		(effects
			(font
				(size 1.27 1.27)
			)
			(hide yes)
		)
	)
	(property "Description" "Shift Register, 8-bit, Parallel Load"
		(at 0 0 0)
		(effects
			(font
				(size 1.27 1.27)
			)
			(hide yes)
		)
	)
	(property "ki_keywords" "8 bit shift register parallel load cmos"
		(at 0 0 0)
		(effects
			(font
				(size 1.27 1.27)
			)
			(hide yes)
		)
	)
	(property "ki_fp_filters" "DIP?16* SO*16*3.9x9.9mm*P1.27mm* SSOP*16*5.3x6.2mm*P0.65mm* TSSOP*16*4.4x5mm*P0.65*"
		(at 0 0 0)
		(effects
			(font
				(size 1.27 1.27)
			)
			(hide yes)
		)
	)
	{UNITS}
	(embedded_fonts no)
)"""

ls = load("74LS165") if False else None
# extract units from 74LS165 block saved earlier
ls_text = open(f"{SCRATCH}/sym_74LS165.sexp").read()
units = []
for uname in ["74LS165_1_0", "74LS165_1_1"]:
    idx = ls_text.find(f'(symbol "{uname}"')
    depth = 0
    for i in range(idx, len(ls_text)):
        c = ls_text[i]
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                units.append(ls_text[idx:i + 1].replace(uname, uname.replace("74LS165", "74HC165")))
                break
hc165 = hc165.replace("{UNITS}", "\n\t".join(t.replace("\n\t\t", "\n\t").replace("\n\t\t", "\n\t") for t in [re.sub(r"\n\t\t", "\n\t", x) for x in units]))
# simpler: units were extracted with leading two tabs internally; just splice raw
hc165 = None

# Build 74HC165 manually to avoid indentation juggling: take unit blocks verbatim.
unit_blocks = "\n".join(units)
hc165 = f"""(symbol "74xx:74HC165"
		(exclude_from_sim no)
		(in_bom yes)
		(on_board yes)
		(property "Reference" "U"
			(at -7.62 19.05 0)
			(effects
				(font
					(size 1.27 1.27)
				)
			)
		)
		(property "Value" "74HC165"
			(at -7.62 -21.59 0)
			(effects
				(font
					(size 1.27 1.27)
				)
			)
		)
		(property "Footprint" ""
			(at 0 0 0)
			(effects
				(font
					(size 1.27 1.27)
				)
				(hide yes)
			)
		)
		(property "Datasheet" "https://assets.nexperia.com/documents/data-sheet/74HC_HCT165.pdf"
			(at 0 0 0)
			(effects
				(font
					(size 1.27 1.27)
				)
				(hide yes)
			)
		)
		(property "Description" "Shift Register, 8-bit, Parallel Load"
			(at 0 0 0)
			(effects
				(font
					(size 1.27 1.27)
				)
				(hide yes)
			)
		)
		(property "ki_fp_filters" "DIP?16* SO*16*3.9x9.9mm*P1.27mm* SSOP*16*5.3x6.2mm*P0.65mm* TSSOP*16*4.4x5mm*P0.65*"
			(at 0 0 0)
			(effects
				(font
					(size 1.27 1.27)
				)
				(hide yes)
			)
		)
{unit_blocks}
		(embedded_fonts no)
	)"""

drv = """(symbol "chessbit:DRV5032FA"
		(pin_names
			(offset 0.762)
		)
		(exclude_from_sim no)
		(in_bom yes)
		(on_board yes)
		(property "Reference" "U"
			(at 0 5.08 0)
			(effects
				(font
					(size 1.27 1.27)
				)
			)
		)
		(property "Value" "DRV5032FA"
			(at 0 -5.842 0)
			(effects
				(font
					(size 1.27 1.27)
				)
			)
		)
		(property "Footprint" ""
			(at 0 0 0)
			(effects
				(font
					(size 1.27 1.27)
				)
				(hide yes)
			)
		)
		(property "Datasheet" "https://www.ti.com/lit/ds/symlink/drv5032.pdf"
			(at 0 0 0)
			(effects
				(font
					(size 1.27 1.27)
				)
				(hide yes)
			)
		)
		(property "Description" "Omnipolar hall-effect switch, push-pull, SOT-23"
			(at 0 0 0)
			(effects
				(font
					(size 1.27 1.27)
				)
				(hide yes)
			)
		)
		(symbol "DRV5032FA_0_1"
			(rectangle
				(start -6.35 3.81)
				(end 6.35 -3.81)
				(stroke
					(width 0.254)
					(type default)
				)
				(fill
					(type background)
				)
			)
		)
		(symbol "DRV5032FA_1_1"
			(pin power_in line
				(at -8.89 1.27 0)
				(length 2.54)
				(name "VCC"
					(effects
						(font
							(size 1.27 1.27)
						)
					)
				)
				(number "1"
					(effects
						(font
							(size 1.27 1.27)
						)
					)
				)
			)
			(pin output line
				(at 8.89 0 180)
				(length 2.54)
				(name "OUT"
					(effects
						(font
							(size 1.27 1.27)
						)
					)
				)
				(number "2"
					(effects
						(font
							(size 1.27 1.27)
						)
					)
				)
			)
			(pin power_in line
				(at -8.89 -1.27 0)
				(length 2.54)
				(name "GND"
					(effects
						(font
							(size 1.27 1.27)
						)
					)
				)
				(number "3"
					(effects
						(font
							(size 1.27 1.27)
						)
					)
				)
			)
		)
		(embedded_fonts no)
	)"""

lib_syms.append(drv)
lib_syms.append(hc165)

# ------------------------------------------------------------------- helpers
body = []


def wire(x1, y1, x2, y2):
    body.append(f"""	(wire
		(pts
			(xy {x1} {y1}) (xy {x2} {y2})
		)
		(stroke
			(width 0)
			(type default)
		)
		(uuid "{u()}")
	)""")


def glabel(text, x, y, angle):
    just = "left" if angle in (0, 90) else "right"
    body.append(f"""	(global_label "{text}"
		(shape passive)
		(at {x} {y} {angle})
		(fields_autoplaced yes)
		(effects
			(font
				(size 1.27 1.27)
			)
			(justify {just})
		)
		(uuid "{u()}")
		(property "Intersheetrefs" "${{INTERSHEET_REFS}}"
			(at {x} {y} 0)
			(effects
				(font
					(size 1.27 1.27)
				)
				(hide yes)
			)
		)
	)""")


def no_connect(x, y):
    body.append(f"""	(no_connect
		(at {x} {y})
		(uuid "{u()}")
	)""")


def symbol(lib_id, ref, value, x, y, pins, footprint="", angle=0,
           ref_at=None, val_at=None, hide_ref=False):
    rx, ry = ref_at if ref_at else (x + 2.54, y - 2.54)
    vx, vy = val_at if val_at else (x + 2.54, y)
    hr = "\n\t\t\t\t(hide yes)" if hide_ref else ""
    pin_lines = "\n".join(
        f'\t\t(pin "{p}"\n\t\t\t(uuid "{u()}")\n\t\t)' for p in pins)
    body.append(f"""	(symbol
		(lib_id "{lib_id}")
		(at {x} {y} {angle})
		(unit 1)
		(exclude_from_sim no)
		(in_bom yes)
		(on_board yes)
		(dnp no)
		(uuid "{u()}")
		(property "Reference" "{ref}"
			(at {rx} {ry} 0)
			(effects
				(font
					(size 1.27 1.27)
				)
				(justify left){hr}
			)
		)
		(property "Value" "{value}"
			(at {vx} {vy} 0)
			(effects
				(font
					(size 1.27 1.27)
				)
				(justify left)
			)
		)
		(property "Footprint" "{footprint}"
			(at {x} {y} 0)
			(effects
				(font
					(size 1.27 1.27)
				)
				(hide yes)
			)
		)
		(property "Datasheet" ""
			(at {x} {y} 0)
			(effects
				(font
					(size 1.27 1.27)
				)
				(hide yes)
			)
		)
		(property "Description" ""
			(at {x} {y} 0)
			(effects
				(font
					(size 1.27 1.27)
				)
				(hide yes)
			)
		)
{pin_lines}
		(instances
			(project "{PROJECT}"
				(path "/{ROOT_UUID}"
					(reference "{ref}")
					(unit 1)
				)
			)
		)
	)""")


# ------------------------------------------------------------------ sensors
SOT23 = "Package_TO_SOT_SMD:SOT-23"
for k in range(1, 9):
    X, Y = 63.5, 38.1 + (k - 1) * 20.32
    symbol("chessbit:DRV5032FA", f"U{k}", "DRV5032FA", X, Y,
           ["1", "2", "3"], SOT23,
           ref_at=(X - 2.54, Y - 6.35), val_at=(X - 5.08, Y + 6.35))
    # VCC pin1 at (X-8.89, Y-1.27)
    wire(X - 13.97, Y - 1.27, X - 8.89, Y - 1.27)
    glabel("+3V3", X - 13.97, Y - 1.27, 180)
    # GND pin3 at (X-8.89, Y+1.27)
    wire(X - 13.97, Y + 1.27, X - 8.89, Y + 1.27)
    glabel("GND", X - 13.97, Y + 1.27, 180)
    # OUT pin2 at (X+8.89, Y)
    wire(X + 8.89, Y, X + 13.97, Y)
    glabel(f"S{k}", X + 13.97, Y, 0)

# --------------------------------------------------------------------- caps
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
for i in range(10):
    n = i + 1
    X, Y = 101.6, 38.1 + i * 17.78
    val = "100n" if n <= 9 else "10u"
    fp = C0603 if n <= 9 else C0805
    symbol("Device:C", f"C{n}", val, X, Y, ["1", "2"], fp,
           ref_at=(X + 2.54, Y - 2.54), val_at=(X + 2.54, Y + 1.27))
    wire(X, Y - 6.35, X, Y - 3.81)
    glabel("+3V3", X, Y - 6.35, 90)
    wire(X, Y + 3.81, X, Y + 6.35)
    glabel("GND", X, Y + 6.35, 270)

# ----------------------------------------------------------------------- R1
X, Y = 190.5, 116.84
symbol("Device:R", "R1", "100k", X, Y, ["1", "2"],
       "Resistor_SMD:R_0603_1608Metric",
       ref_at=(X + 2.54, Y - 2.54), val_at=(X + 2.54, Y + 1.27))
wire(X, Y - 6.35, X, Y - 3.81)
glabel("DATA_IN", X, Y - 6.35, 90)
wire(X, Y + 3.81, X, Y + 6.35)
glabel("GND", X, Y + 6.35, 270)

# ----------------------------------------------------------------------- U9
X, Y = 152.4, 96.52
symbol("74xx:74HC165", "U9", "74HC165", X, Y,
       [str(p) for p in range(1, 17)],
       "Package_SO:SOIC-16_3.9x9.9mm_P1.27mm",
       ref_at=(X - 7.62, Y - 21.59), val_at=(X - 7.62, Y + 24.13))
LX = X - 12.7          # 139.7 left pin x
STUB = 5.08
left_pins = [
    (Y - 15.24, "DATA_IN"),   # DS pin 10 @ 81.28
    (Y - 12.7, "S8"),         # D0 pin 11
    (Y - 10.16, "S7"),        # D1 pin 12
    (Y - 7.62, "S6"),         # D2 pin 13
    (Y - 5.08, "S5"),         # D3 pin 14
    (Y - 2.54, "S4"),         # D4 pin 3
    (Y, "S3"),                # D5 pin 4
    (Y + 2.54, "S2"),         # D6 pin 5
    (Y + 5.08, "S1"),         # D7 pin 6
    (Y + 10.16, "LOAD"),      # ~PL pin 1
    (Y + 15.24, "CLK"),       # CP pin 2
    (Y + 17.78, "GND"),       # ~CE pin 15
]
for py, lbl in left_pins:
    py = round(py, 2)
    wire(LX - STUB, py, LX, py)
    glabel(lbl, LX - STUB, py, 180)
# VCC pin16 at (152.4, 73.66)
wire(X, Y - 27.94, X, Y - 22.86)
glabel("+3V3", X, Y - 27.94, 90)
# GND pin8 at (152.4, 121.92)
wire(X, Y + 25.4, X, Y + 30.48)
glabel("GND", X, Y + 30.48, 270)
# Q7 pin9 at (165.1, 81.28)
wire(X + 12.7, Y - 15.24, X + 17.78, Y - 15.24)
glabel("DATA_OUT", X + 17.78, Y - 15.24, 0)
# ~Q7 pin7 no-connect at (165.1, 83.82)
no_connect(X + 12.7, Y - 12.7)

# ---------------------------------------------------------------- connectors
JFP = "Connector_JST:JST_XH_S6B-XH-A_1x06_P2.50mm_Horizontal"
for ref, val, JY, labels in [
        ("J1", "CTRL", 63.5, ["+3V3", "GND", "CLK", "GND", "LOAD", "DATA_OUT"]),
        ("J2", "NEXT", 132.08, ["+3V3", "GND", "CLK", "GND", "LOAD", "DATA_IN"])]:
    JX = 241.3
    symbol("Connector_Generic:Conn_01x06", ref, val, JX, JY,
           ["1", "2", "3", "4", "5", "6"], JFP,
           ref_at=(JX + 2.54, JY - 5.08), val_at=(JX + 2.54, JY - 2.54))
    for n in range(1, 7):
        py = round(JY - (5.08 - (n - 1) * 2.54), 2)   # sheet y of pin n
        px = JX - 5.08
        wire(px - STUB, py, px, py)
        glabel(labels[n - 1], px - STUB, py, 180)

# -------------------------------------------------------------- power drivers
# +3V3 rail anchor: global label + PWR_FLAG + +3V3 power symbol
wire(63.5, 233.68, 68.58, 233.68)
wire(68.58, 233.68, 73.66, 233.68)
glabel("+3V3", 63.5, 233.68, 180)
symbol("power:PWR_FLAG", "#FLG01", "PWR_FLAG", 68.58, 233.68, ["1"],
       ref_at=(68.58, 227.33), val_at=(68.58, 229.87), hide_ref=True)
symbol("power:+3V3", "#PWR01", "+3V3", 73.66, 233.68, ["1"],
       ref_at=(73.66, 237.49), val_at=(75.2, 230.0), hide_ref=True)
# GND rail anchor
wire(63.5, 246.38, 68.58, 246.38)
wire(68.58, 246.38, 73.66, 246.38)
glabel("GND", 63.5, 246.38, 180)
symbol("power:PWR_FLAG", "#FLG02", "PWR_FLAG", 68.58, 246.38, ["1"],
       ref_at=(68.58, 240.03), val_at=(68.58, 242.57), hide_ref=True)
symbol("power:GND", "#PWR02", "GND", 73.66, 246.38, ["1"],
       ref_at=(73.66, 252.73), val_at=(75.2, 250.0), hide_ref=True)

# ------------------------------------------------------------------ assemble
lib_block = "\n\t".join(s if s.startswith("(symbol") else s for s in lib_syms)

doc = f"""(kicad_sch
	(version 20250114)
	(generator "eeschema")
	(generator_version "9.0")
	(uuid "{ROOT_UUID}")
	(paper "A3")
	(title_block
		(title "chessbit sensor strip v1")
		(date "2026-07-23")
		(rev "v1")
		(company "chessbit")
		(comment 1 "8x DRV5032FA hall switch -> 74HC165 PISO chain, JST-XH 6P in/out")
	)
	(lib_symbols
	{lib_block}
	)
{chr(10).join(body)}
	(sheet_instances
		(path "/"
			(page "1")
		)
	)
	(embedded_fonts no)
)
"""
open(OUT, "w").write(doc)
print("wrote", OUT, len(doc), "bytes")
