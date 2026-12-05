#!/usr/bin/env python3
"""Generate the chessbit per-square sensor node PCB, revision v2.0 (KiCad 9).

Runs with KiCad's bundled Python (needs the `pcbnew` module):

    /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 \
        generate_node_v2_pcb.py --out ../kicad/sensor-node-v2/sensor-node-v2.kicad_pcb

The centre-mounted DRV5032 reads one square. Its output feeds D7 of the
74HC165. D0 is tied to 3V3 as a live-node marker, D1-D6 are grounded,
and a 100k pull-down on the serial input makes the last node shift in zeros.

Two rows of solder pads carry power and signals to the neighbouring nodes.
From top to bottom: 3V3, 5V, LEDDATA, GND, CLK, DATA, LOAD. Ground is
adjacent to both fast-edged signals. An optional addressable RGB LED has
its own 5V feed and a bypass jumper for boards assembled without the LED.

The default outline is 20 x 20 mm. The elongated solder pads leave 0.55 mm
of copper clearance for V-scoring.
"""

import argparse
import os
import sys

import pcbnew
from pcbnew import VECTOR2I_MM as MM

KICAD_FP = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"

HC165 = {
    "PL": "1", "CP": "2",
    "D4": "3", "D5": "4", "D6": "5", "D7": "6",
    "Q7n": "7", "GND": "8", "Q7": "9", "DS": "10",
    "D0": "11", "D1": "12", "D2": "13", "D3": "14",
    "CE": "15", "VCC": "16",
}

# Push-pull sensor only (DRV5032 family): the node has no pull-up option.
# For open-drain sensors use the strip variant (generate_strip_pcb.py).
SENSOR_PINOUTS = {
    "drv5032-sot23": {"vcc": "1", "out": "2", "gnd": "3"},
}

PROJECT_URL = "chessbit.dev"

SIG_W = 0.30
PWR_W = 0.50
VIA_D = 0.4
VIA_W = 0.8

F = None
B = None


def mmf(v):
    return v / 1e6


class Gen:
    def __init__(self, args, out_path):
        self.a = args
        self.size = args.size
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        self.board = pcbnew.NewBoard(out_path)
        self.out_path = out_path
        self.nets = {}

    # -- primitives (same style as generate_strip_pcb.py) -------------------

    def net(self, name):
        if name not in self.nets:
            n = pcbnew.NETINFO_ITEM(self.board, name)
            self.board.Add(n)
            self.nets[name] = n
        return self.nets[name]

    def load_fp(self, lib, name, ref, value, x, y, rot=0.0):
        fp = pcbnew.FootprintLoad(os.path.join(KICAD_FP, lib + ".pretty"), name)
        if fp is None:
            sys.exit("footprint not found: {}:{}".format(lib, name))
        fpid = fp.GetFPID()
        fpid.SetLibNickname(pcbnew.UTF8(lib))
        fp.SetReference(ref)
        fp.SetValue(value)
        # The wire labels and pin markers take priority on the small face.
        fp.Reference().SetVisible(False)
        fp.SetPosition(MM(x, y))
        fp.SetOrientationDegrees(rot)
        self.board.Add(fp)
        return fp

    def pad(self, fp, num):
        for p in fp.Pads():
            if p.GetNumber() == str(num):
                return p
        sys.exit("pad {} not found on {}".format(num, fp.GetReference()))

    def pad_xy(self, fp, num):
        pos = self.pad(fp, num).GetPosition()
        return mmf(pos.x), mmf(pos.y)

    def assign(self, fp, num, netname):
        self.pad(fp, num).SetNet(self.net(netname))

    def track(self, x1, y1, x2, y2, netname, layer=None, width=SIG_W):
        if abs(x1 - x2) < 1e-6 and abs(y1 - y2) < 1e-6:
            return
        t = pcbnew.PCB_TRACK(self.board)
        t.SetStart(MM(x1, y1))
        t.SetEnd(MM(x2, y2))
        t.SetLayer(F if layer is None else layer)
        t.SetWidth(int(width * 1e6))
        t.SetNet(self.net(netname))
        self.board.Add(t)

    def route(self, netname, *points, layer=None, width=SIG_W):
        for start, end in zip(points, points[1:]):
            self.track(*start, *end, netname, layer, width)

    def via(self, x, y, netname):
        v = pcbnew.PCB_VIA(self.board)
        v.SetPosition(MM(x, y))
        v.SetDrill(int(VIA_D * 1e6))
        v.SetWidth(int(VIA_W * 1e6))
        v.SetLayerPair(F, B)
        v.SetNet(self.net(netname))
        self.board.Add(v)

    def text(self, s, x, y, size=0.9, rot=0.0, char_width=None):
        t = pcbnew.PCB_TEXT(self.board)
        t.SetText(s)
        t.SetPosition(MM(x, y))
        t.SetLayer(pcbnew.F_SilkS)
        t.SetTextSize(MM(size if char_width is None else char_width, size))
        t.SetTextThickness(int(0.13 * 1e6))
        t.SetTextAngleDegrees(rot)
        self.board.Add(t)

    def silk_seg(self, x1, y1, x2, y2):
        s = pcbnew.PCB_SHAPE(self.board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(MM(x1, y1))
        s.SetEnd(MM(x2, y2))
        s.SetLayer(pcbnew.F_SilkS)
        s.SetWidth(int(0.12 * 1e6))
        self.board.Add(s)

    def outline(self):
        S = self.size
        pts = [(0, 0), (S, 0), (S, S), (0, S), (0, 0)]
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            s = pcbnew.PCB_SHAPE(self.board)
            s.SetShape(pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(MM(x1, y1))
            s.SetEnd(MM(x2, y2))
            s.SetLayer(pcbnew.Edge_Cuts)
            s.SetWidth(int(0.1 * 1e6))
            self.board.Add(s)

    def gnd_zones(self):
        S = self.size
        for layer in (F, B):
            z = pcbnew.ZONE(self.board)
            z.SetLayer(layer)
            z.SetNet(self.net("GND"))
            chain = pcbnew.SHAPE_LINE_CHAIN()
            for x, y in ((0.6, 0.6), (S - 0.6, 0.6),
                         (S - 0.6, S - 0.6), (0.6, S - 0.6)):
                p = MM(x, y)
                chain.Append(p.x, p.y)
            chain.SetClosed(True)
            z.Outline().AddOutline(chain)
            z.SetLocalClearance(int(0.3 * 1e6))
            z.SetMinThickness(int(0.25 * 1e6))
            # Thermal relief on the THT pads only.  The J1/J2 wire pads are
            # soldered by hand with an iron, and a pad drowned in copper is
            # what turns a wire joint into a cold one; the SMD pads reflow on
            # a hotplate that heats the whole panel anyway, and relieving them
            # would starve U2's cramped GND pads of spokes.
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL)
            self.board.Add(z)


    # -- v2 additions ------------------------------------------------------

    def btext(self, s, x, y, size=1.0, rot=0.0, thick=0.15):
        """Silkscreen text on the back face (mirrored so it reads correctly)."""
        t = pcbnew.PCB_TEXT(self.board)
        t.SetText(s)
        t.SetPosition(MM(x, y))
        t.SetLayer(pcbnew.B_SilkS)
        t.SetTextSize(MM(size, size))
        t.SetTextThickness(int(thick * 1e6))
        t.SetTextAngleDegrees(rot)
        t.SetMirrored(True)
        self.board.Add(t)

    def bsilk_seg(self, x1, y1, x2, y2, w=0.15):
        s = pcbnew.PCB_SHAPE(self.board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(MM(x1, y1))
        s.SetEnd(MM(x2, y2))
        s.SetLayer(pcbnew.B_SilkS)
        s.SetWidth(int(w * 1e6))
        self.board.Add(s)

    def elongate(self, fp, radial_mm, along_mm):
        """Lengthen the solder lands across the row for drag soldering."""
        for p in fp.Pads():
            p.SetShape(pcbnew.PAD_SHAPE_OVAL)
            p.SetSize(MM(radial_mm, along_mm))

    # Pin maps for the candidate LED packages. Check the actual part before
    # freezing the board, especially the provisional 3535 map.
    LEDS = {
        "2020": ("LED_SMD", "LED_WS2812B-2020_PLCC4_2.0x2.0mm",
                 {"dout": "1", "gnd": "2", "din": "3", "vdd": "4"}, True),
        # KiCad 9's own SK6812MINI SYMBOL puts DOUT on pad 1, contradicting
        # the VDD-on-pad-1 order assumed here at first.  The symbol and the
        # footprint ship from the same library, and the 2020 map -- the one
        # that IS datasheet-derived -- has the same DOUT-first order, so the
        # symbol is the better bet.  Still unverified against a real part.
        "3535": ("LED_SMD", "LED_SK6812MINI_PLCC4_3.5x3.5mm_P1.75mm",
                 {"dout": "1", "gnd": "2", "din": "3", "vdd": "4"}, False),
        "5050": ("LED_SMD", "LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm",
                 {"vdd": "1", "dout": "2", "gnd": "3", "din": "4"}, True),
    }

    def decoupler(self, ref, value, x, y, supply, rot=0):
        cap = self.load_fp("Capacitor_SMD", "C_0603_1608Metric",
                           ref, value, x, y, rot)
        self.assign(cap, "1", supply)
        self.assign(cap, "2", "GND")
        return self.pad_xy(cap, "1"), self.pad_xy(cap, "2")

    def stitch(self, pad, via):
        self.route("GND", pad, via)
        self.via(*via, "GND")

    def build(self):
        c = self.size / 2.0
        self.outline()

        # The 20 mm outline sets the inner routing geometry. On larger
        # boards the rows move out and their straight approaches get longer.
        xl, xr = 1.85, self.size - 1.85
        rows = [c + k * 2.54 for k in range(-3, 4)]
        y_3v3, y_5v, y_led, _, y_clk, y_data, y_load = rows
        for ref, value, x, led, data in (
                ("J1", "CTRL", xl, "LED_IN", "DATA_OUT"),
                ("J2", "NEXT", xr, "LED_OUT", "DATA_IN")):
            j = self.load_fp("Connector_PinHeader_2.54mm",
                             "PinHeader_1x07_P2.54mm_Vertical", ref, value, x, y_3v3)
            self.elongate(j, 2.6, 1.7)
            # These are bare wire lands. The stock header outline would
            # cross the direction label above each row.
            for item in j.GraphicalItems():
                if item.GetLayer() == pcbnew.F_SilkS:
                    item.SetLayer(pcbnew.F_Fab)
            for k, netname in enumerate(
                    ("3V3", "5V", led, "GND", "CLK", data, "LOAD"), start=1):
                self.assign(j, str(k), netname)

        # The front layer carries all feeds across the bus lines. Ground
        # uses both pours, keeping a return next to LEDDATA and CLK.
        for netname, y, width in (("3V3", y_3v3, PWR_W), ("CLK", y_clk, SIG_W),
                                  ("LOAD", y_load, SIG_W)):
            self.route(netname, (xl, y), (xr, y), layer=B, width=width)
        feed_y = c - 6.74 if self.a.diode_link else y_5v
        if self.a.diode_link:
            # Raise the bus locally so the LED output can change layers
            # below it while the diode output crosses on the front.
            self.route("5V", (xl, y_5v), (c - 5.4, y_5v), (c - 3.74, feed_y),
                       (c + 5.0, feed_y), (c + 6.66, y_5v), (xr, y_5v),
                       layer=B, width=PWR_W)
        else:
            self.route("5V", (xl, y_5v), (xr, y_5v), layer=B, width=PWR_W)

        pins = SENSOR_PINOUTS[self.a.sensor]
        u1 = self.load_fp("Package_TO_SOT_SMD", "SOT-23", "U1",
                          self.a.sensor_value, c, c)
        for pin, netname in (("vcc", "3V3"), ("out", "S"), ("gnd", "GND")):
            self.assign(u1, pins[pin], netname)
        u1_vcc = self.pad_xy(u1, pins["vcc"])
        u1_out = self.pad_xy(u1, pins["out"])
        self.stitch(self.pad_xy(u1, pins["gnd"]), (c + 2.05, c + 0.45))
        self.silk_seg(c - 3.2, c, c - 2.05, c)

        u2_y = c + 6.0
        u2 = self.load_fp("Package_SO", "SOIC-16_3.9x9.9mm_P1.27mm", "U2",
                          "74HC165", c, u2_y, rot=90)
        for pin, netname in (("VCC", "3V3"), ("GND", "GND"), ("CE", "GND"),
                              ("PL", "LOAD"), ("CP", "CLK"), ("DS", "DATA_IN"),
                              ("Q7", "DATA_OUT"), ("D7", "S"), ("D0", "3V3")):
            self.assign(u2, HC165[pin], netname)
        for pin in ("D1", "D2", "D3", "D4", "D5", "D6"):
            self.assign(u2, HC165[pin], "GND")

        # Keep S on the front through the 0.67 mm gap between U2 pads.
        # A 0.20 mm trace leaves 0.235 mm to each pad at the narrowest point.
        d7 = self.pad_xy(u2, HC165["D7"])
        thread_x = c - 1.27
        self.route("S", u1_out, (u1_out[0], c + 1.6), (thread_x, c + 1.6))
        self.route("S", (thread_x, c + 1.6), (thread_x, d7[1] - 1.375), width=0.20)
        self.route("S", (thread_x, d7[1] - 1.375), (d7[0], d7[1] - 1.375), d7)

        # LOAD reaches the left solder pad directly. CLK escapes through
        # the body and lands on a short branch between the cable legends.
        pl = self.pad_xy(u2, HC165["PL"])
        self.route("LOAD", pl, (c - 5.3, y_load), (xl, y_load))
        cp = self.pad_xy(u2, HC165["CP"])
        clk_tap = (c - 5.7, c + 3.65)
        self.route("CLK", cp, (cp[0], u2_y + 0.7),
                   (c - 3.875, u2_y), (clk_tap[0], u2_y), clk_tap)
        self.via(*clk_tap, "CLK")
        self.route("CLK", clk_tap, (clk_tap[0], y_clk), layer=B)

        # Both data vias land in the same back-layer strip between CLK and
        # LOAD. Q7 goes west on the lower lane and DS heads east above it.
        q7 = self.pad_xy(u2, HC165["Q7"])
        out_via = (q7[0], c + 6.05)
        self.route("DATA_OUT", q7, out_via)
        self.via(*out_via, "DATA_OUT")
        self.route("DATA_OUT", out_via, (c - 5.45, out_via[1]),
                   (c - 6.42, y_data), (xl, y_data), layer=B)

        ds = self.pad_xy(u2, HC165["DS"])
        in_via = (ds[0], y_data)
        self.route("DATA_IN", ds, in_via)
        self.via(*in_via, "DATA_IN")
        self.route("DATA_IN", in_via, (xr, y_data), layer=B)

        r1 = self.load_fp("Resistor_SMD", "R_0603_1608Metric",
                          "R1", "100k", c + 3.85, c + 1.5)
        self.assign(r1, "1", "DATA_IN")
        self.assign(r1, "2", "GND")
        r1_data = self.pad_xy(r1, "1")
        self.route("DATA_IN", ds, (ds[0], r1_data[1] + 0.65), r1_data)
        self.stitch(self.pad_xy(r1, "2"), (c + 5.5, c + 1.5))

        # Give the register ground on both sides of the sensor trace.
        self.stitch(self.pad_xy(u2, HC165["CE"]), (c - 3.175, c + 5.15))
        self.stitch(self.pad_xy(u2, HC165["GND"]), (c + 6.55, c + 9.0))

        # One 3V3 trunk feeds both ICs. The local taps run below C1 so its
        # ground and the LED input can use the copper above that capacitor.
        vcc = self.pad_xy(u2, HC165["VCC"])
        d0 = self.pad_xy(u2, HC165["D0"])
        # Cross below the sensor trace on B.Cu, between CLK and DATA_OUT.
        marker_y = u2_y - 1.10
        vcc_via, d0_via = (vcc[0], marker_y), (d0[0], marker_y)
        self.route("3V3", vcc, vcc_via)
        self.via(*vcc_via, "3V3")
        # Jog north of the existing CE ground stitch.
        self.route("3V3", vcc_via, (vcc[0] + 0.55, marker_y - 0.55),
                   (d0[0] - 0.55, marker_y - 0.55), d0_via, layer=B)
        self.via(*d0_via, "3V3")
        self.route("3V3", d0_via, d0)

        c1_vcc, c1_gnd = self.decoupler("C1", "100n", c - 3.6, c - 0.65, "3V3", rot=180)
        c2_vcc, c2_gnd = self.decoupler("C2", "100n", vcc[0] + 0.775, c + 1.4, "3V3")
        c3_vcc, c3_gnd = self.decoupler("C3", "1u", c - 3.85, c - 8.65, "3V3", rot=180)
        tap_x, branch_y = c - 5.6, c + 0.35
        main_tap = (tap_x + 0.43, y_3v3)
        self.via(*main_tap, "3V3")
        self.route("3V3", main_tap, (tap_x, y_3v3 + 0.43), (tap_x, branch_y - 0.6),
                   (tap_x + 0.6, branch_y), (vcc[0], branch_y), c2_vcc, vcc)
        self.route("3V3", (vcc[0], branch_y), (c1_vcc[0], branch_y),
                   c1_vcc, (c1_vcc[0] + 0.3, u1_vcc[1]), u1_vcc)
        bulk_y = y_3v3 + 0.17
        self.route("3V3", c3_vcc, (c3_vcc[0], bulk_y),
                   (main_tap[0] + 0.17, bulk_y), main_tap)
        self.stitch(c1_gnd, (c1_gnd[0], c - 1.65))
        self.stitch(c2_gnd, (c - 2.08, c + 1.72))
        self.stitch(c3_gnd, (c - 5.48, c - 9.05))
        self.via(c - 4.1, c - 3.85, "GND")

        self.led_block(c, xl, xr, feed_y, y_led)
        self.silkscreen(c, rows)
        self.gnd_zones()
        filler = pcbnew.ZONE_FILLER(self.board)
        filler.Fill(self.board.Zones())

    def orient_led(self, led, pins):
        # Match the mapped pads to the four routing corridors. A change
        # in where the pin numbering starts can be absorbed by rotation.
        center = led.GetPosition()
        x, y = mmf(center.x), mmf(center.y)
        corners = {"din": (-1, 1), "dout": (1, -1),
                   "vdd": (1, 1), "gnd": (-1, -1)}
        for rotation in (0, 90, 180, 270):
            led.SetOrientationDegrees(rotation)
            pads = {pin: self.pad_xy(led, number) for pin, number in pins.items()}
            if all((pads[pin][0] - x) * sx > 0 and (pads[pin][1] - y) * sy > 0
                   for pin, (sx, sy) in corners.items()):
                return pads
        sys.exit("D1 pin map cannot be rotated to match the LED routing corridors")

    def led_block(self, c, xl, xr, feed_y, y_led):
        lib, fpname, pins, verified = self.LEDS[self.a.led]
        led_y = c - (4.63 if self.a.diode_link else 5.0)
        led = self.load_fp(lib, fpname, "D1",
                           "SK6812MINI" if self.a.led == "3535" else "WS2812B",
                           c, led_y)
        pads = self.orient_led(led, pins)
        supply = "5V_LED" if self.a.diode_link else "5V"
        for pin, netname in (("vdd", supply), ("gnd", "GND"),
                              ("din", "LED_IN"), ("dout", "LED_OUT")):
            self.assign(led, pins[pin], netname)
            # D1 is hand-soldered after hot-air reflow.
            pad = self.pad(led, pins[pin])
            layers = pad.GetLayerSet()
            layers.RemoveLayer(pcbnew.F_Paste)
            pad.SetLayerSet(layers)
        din, dout, vdd, gnd = (pads[pin] for pin in ("din", "dout", "vdd", "gnd"))

        for item in led.GraphicalItems():
            if isinstance(item, pcbnew.PCB_TEXT) and item.GetLayer() == pcbnew.F_SilkS:
                # The stock 5050 pin number lands inside C4's courtyard.
                item.SetLayer(pcbnew.F_Fab)
        jp = self.load_fp("Jumper", "SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm",
                          "JP1", "LEDBYP", c + 3.70, c - (0.54 if self.a.diode_link else 0.8))
        self.assign(jp, "1", "LED_IN")
        self.assign(jp, "2", "LED_OUT")
        jp_in, jp_out = self.pad_xy(jp, "1"), self.pad_xy(jp, "2")

        # The input crosses the 3V3 trunk on the back, below the 5V bus.
        # It tees off to DIN, then continues under the LED to the jumper.
        din_via = (din[0], c - 1.9)
        jp_in_via = (c + 2.25, jp_in[1] - 0.15)
        self.route("LED_IN", din, din_via)
        self.via(*din_via, "LED_IN")
        self.route("LED_IN", (xl, y_led), (din[0] - 0.64, y_led), din_via,
                   (c + 1.75, din_via[1]), jp_in_via, layer=B)
        self.via(*jp_in_via, "LED_IN")
        self.route("LED_IN", jp_in_via, jp_in)

        cap_x = c + (4.6 if self.a.diode_link else 4.35)
        cap_vdd, cap_gnd = self.decoupler("C4", "100n", cap_x, c - 4.8, supply, rot=90)
        power_corner = (c + 3.25, vdd[1])
        self.route(supply, vdd, power_corner, (cap_vdd[0] - 0.375, cap_vdd[1]), cap_vdd,
                   width=PWR_W)
        if self.a.diode_link:
            self.diode_feed(c, feed_y, power_corner, self.pad(led, pins["gnd"]))
            self.led_out_under_feed(c, dout, jp_out, xr, y_led)
            self.stitch(gnd, (c - 3.6, c - 5.35))
            c4_stitch = (c + 5.75, c - 3.85)
        else:
            power_tap = (power_corner[0], feed_y)
            self.route(supply, power_corner, power_tap, width=PWR_W)
            self.via(*power_tap, supply)
            self.stitch(gnd, (c - 3.65, c - 6.4))
            c4_stitch = (c + 5.5, c - 4.15)

            # The direct-feed output uses the right flank, skirting C4.
            right_x = c + 6.3
            over_y = c - 6.5
            self.route("LED_OUT", dout, (dout[0], over_y),
                       (right_x - 0.55, over_y), (right_x, over_y + 0.55),
                       (right_x, y_led), (xr, y_led))
            self.route("LED_OUT", (right_x, y_led), (right_x, c - 2.05),
                       (right_x - 0.55, c - 1.5), (jp_out[0], c - 1.5), jp_out)

        self.route("GND", cap_gnd, (c4_stitch[0], cap_gnd[1]), c4_stitch)
        self.via(*c4_stitch, "GND")

        if self.a.led == "5050":
            # Worldsemi WS2812B-V5/W datasheet V6.1, p. 2, Mechanical
            # Dimensions and PIN Configuration: the package chamfer sits
            # at GND (pad 3). The stock silk outline clips that corner.
            # Label VDD (pad 1) beside its land, clear of the JP1 outline.
            self.text("VDD", c + 4.45, led_y + 2.28,
                      size=0.8, char_width=0.60)
            return

        # A bar outside the alternate packages indicates pin 1.
        p1x, p1y = self.pad_xy(led, "1")
        courtyard = led.GetCourtyard(F).BBox()
        if self.a.led == "3535":
            # The side leaves room above the tall courtyard for D2 or the legend.
            mark_x = (mmf(courtyard.GetRight()) + 0.25 if p1x > c
                      else mmf(courtyard.GetLeft()) - 0.25)
            self.silk_seg(mark_x, p1y - 0.23, mark_x, p1y + 0.23)
        else:
            mark_y = (mmf(courtyard.GetBottom()) + 0.25 if p1y > led_y
                      else mmf(courtyard.GetTop()) - 0.25)
            self.silk_seg(p1x - 0.23, mark_y, p1x + 0.23, mark_y)

        if not verified:
            print("WARNING: the %s LED pin map is the conventional order, "
                  "NOT datasheet-verified -- check it against the part "
                  "actually bought before freezing." % self.a.led)

    def led_out_under_feed(self, c, dout, jp_out, xr, y_led):
        x, y = {"2020": (1.6, -5.1), "3535": (0.5, -5.05),
                "5050": (1.4, -5.21)}[self.a.led]
        via = (c + x, c + y)
        self.route("LED_OUT", dout, via)
        self.via(*via, "LED_OUT")
        turn = (c + 3.05, via[1])
        end_of_diagonal = (turn[0] + y_led - turn[1], y_led)
        self.route("LED_OUT", via, turn, end_of_diagonal, (xr, y_led), layer=B)
        jp_via = (jp_out[0], c - 1.95)
        self.via(*jp_via, "LED_OUT")
        self.route("LED_OUT", (jp_via[0], turn[1] + jp_via[0] - turn[0]),
                   jp_via, layer=B)
        self.route("LED_OUT", jp_via, jp_out)

    def diode_feed(self, c, feed_y, power_corner, led_ground):
        jp = self.load_fp("Jumper", "SolderJumper-2_P1.3mm_Bridged_RoundedPad1.0x1.5mm",
                          "JP2", "5VLNK", c + 4.3, c - 8.70)
        diode = self.load_fp("Diode_SMD", "D_SOD-123", "D2", "1N4148",
                             c + 0.1, c - 8.84, rot=180)
        self.assign(jp, "2", "5V")
        self.assign(jp, "1", "5V_LED")
        self.assign(diode, "2", "5V")
        self.assign(diode, "1", "5V_LED")
        anode = self.pad_xy(diode, "2")
        link_in = self.pad_xy(jp, "2")
        anode_tap = (c - 0.8, feed_y)
        ground_box = led_ground.GetBoundingBox()
        via_clearance = round((VIA_W / 2 + 0.2) * 1e6)
        if ground_box.GetInflated(via_clearance).Contains(MM(*anode_tap)):
            # The tall ground land reaches the bus. Leave room to its
            # left for both the anode via and the diagonal ground stitch.
            anode_tap = (mmf(ground_box.GetLeft()) - 0.95, feed_y)
        link_tap = (link_in[0], feed_y)
        self.route("5V", anode, (anode_tap[0], anode[1] + 0.75), anode_tap, width=PWR_W)
        self.route("5V", link_in, link_tap, width=PWR_W)
        self.via(*anode_tap, "5V")
        self.via(*link_tap, "5V")
        cathode = self.pad_xy(diode, "1")
        link = self.pad_xy(jp, "1")
        self.route("5V_LED", cathode, link, (c + 3.7, c - 5.0),
                   (power_corner[0], c - 4.55), power_corner)

    def silkscreen(self, c, rows):
        self.text("CTRL", 2.2, c - 9.24, size=0.8, char_width=0.65)
        self.text("NEXT", self.size - 2.2, c - 9.24, size=0.8, char_width=0.65)
        if self.a.diode_link:
            self.text("chessbit", c - 4.83, c - 4.55, size=0.85, rot=90)
        else:
            self.text("chessbit", c + 2.0, c - 8.65, size=0.85)
        labels = ("3V3", "5V", "LED", "GND", "CLK", "DATA", "LOAD")
        for y, label in zip(rows, labels):
            self.text(label, 4.17, y, size=0.8, rot=90, char_width=0.65)
            right_dy = 0.22 if label == "CLK" else 0.0
            if self.a.diode_link:
                right_dy = {"3V3": 1.28, "5V": 0.4}.get(label, right_dy)
            self.text(label, self.size - 4.10, y + right_dy,
                      size=0.8, rot=90, char_width=0.65)

        self.btext("chessbit", c - 0.4, c - 3.55, size=1.8, thick=0.22)
        # Domain under the wordmark, in the gap between it and the
        # node-number box.  The front is taken up by the pad labels and the
        # chain-direction markings, and the back is the face you see once the
        # node is mounted under the carrier panel.
        self.btext(PROJECT_URL, c, c - 0.65, size=0.9)
        self.btext("chessbit node v2.0", c, c + 8.2, size=0.93)
        self.btext("node #", c + 0.56, c + 1.6, size=0.9)
        corners = [(c - 2.8, c + 2.6), (c + 2.8, c + 2.6),
                   (c + 2.8, c + 7), (c - 2.8, c + 7)]
        for start, end in zip(corners, corners[1:] + corners[:1]):
            self.bsilk_seg(*start, *end)

    def save(self):
        self.board.Save(self.out_path)
        print("wrote", self.out_path)


def main():
    global F, B
    F, B = pcbnew.F_Cu, pcbnew.B_Cu
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", type=float, default=20.0)
    ap.add_argument("--sensor", choices=list(SENSOR_PINOUTS),
                    default="drv5032-sot23")
    ap.add_argument("--sensor-value", default="DRV5032FA")
    ap.add_argument("--led", choices=["2020", "3535", "5050"], default="5050",
                    help="addressable LED package (optionally populated). "
                         "5050 is the default on purpose: for a board that is "
                         "hand-placed and hot-air soldered, placement "
                         "forgiveness and the ability to rescue a bad joint "
                         "with an iron matter more than board area.")
    ap.add_argument("--diode-link", action="store_true",
                    help="add the diode position in the LED's 5V feed; only "
                         "needed for an LED with a 0.7 x VDD data threshold")
    ap.add_argument("--out",
                    default="../kicad/sensor-node-v2/sensor-node-v2.kicad_pcb")
    args = ap.parse_args()
    if args.size < 20:
        sys.exit("--size below 20 mm does not fit the v2 parts")
    g = Gen(args, os.path.abspath(args.out))
    g.build()
    g.save()


if __name__ == "__main__":
    main()
