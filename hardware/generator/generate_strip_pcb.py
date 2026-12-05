#!/usr/bin/env python3
"""Generate the chessbit 8-square hall-sensor strip PCB (KiCad 9).

Runs with KiCad's bundled Python (needs the `pcbnew` module):

    /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 \
        generate_strip_pcb.py --pitch 50 --out ../kicad/sensor-strip/sensor-strip.kicad_pcb

Circuit: one hall switch per square at the square pitch, one 74HC165 that
serializes the 8 sensor outputs, 100n decoupling per IC, a 100k pull-down
on the chain data input (so the last strip needs no termination jumper)
and two 6-pin side-entry JST-XH connectors at the strip ends:

    J1 "CTRL" (toward the ESP32):  1=3V3 2=GND 3=CLK 4=GND 5=LOAD 6=DATA_OUT
    J2 "NEXT" (toward next strip): 1=3V3 2=GND 3=CLK 4=GND 5=LOAD 6=DATA_IN

Sensor-to-register wiring is crossing-free by construction:
S1..S4 (left half) go to D7..D4, S5..S8 to D3..D0, so the first bit
clocked out (D7) is the sensor at the J1/CTRL end.  In firmware this is
`BIT0_IS_FILE_H = True` when strips are mounted with J1 on the a-file side.

Layout bands (y in mm from the top edge, board width 26):
    5.0            sensor row (== square center line, magnet target)
    9.8            decoupling caps / optional pull-ups
    11.0           3V3 bus (B.Cu, end to end)
    13.1 .. 16.9   sensor-output lanes (B.Cu, at the register pad rows' y)
    19.6           GND stitch via row
    20.5 / 21.5    CLK / LOAD buses (B.Cu, end to end)
    22.4 / 23.2    DATA_OUT / DATA_IN runs (F.Cu)
GND is poured on both layers (solid pad connections) and stitched with
vias at every IC plus one between every pair of squares.

Sensor pinout is configurable; the default matches TI DRV5032 in SOT-23
(pin 1 = VCC, pin 2 = OUT, pin 3 = GND; KiCad SOT-23 pads: 1 = top-left,
2 = bottom-left, 3 = right-center).  --pullups adds per-sensor 100k
pull-ups for open-drain sensors (e.g. AH1815).
"""

import argparse
import os
import sys

import pcbnew
from pcbnew import VECTOR2I_MM as MM

KICAD_FP = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"

# 74HC165 pin numbers (SOIC-16).
HC165 = {
    "PL": "1", "CP": "2",
    "D4": "3", "D5": "4", "D6": "5", "D7": "6",
    "Q7n": "7", "GND": "8", "Q7": "9", "DS": "10",
    "D0": "11", "D1": "12", "D2": "13", "D3": "14",
    "CE": "15", "VCC": "16",
}

# Crossing-free sensor -> register input assignment (see module docstring).
D_OF_SENSOR = {0: "D7", 1: "D6", 2: "D5", 3: "D4",
               4: "D3", 5: "D2", 6: "D1", 7: "D0"}

SENSOR_PINOUTS = {
    "drv5032-sot23": {"vcc": "1", "out": "2", "gnd": "3"},
    "ah1815-sot23": {"vcc": "1", "out": "3", "gnd": "2"},
}

PROJECT_URL = "chessbit.dev"

SIG_W = 0.30      # signal track width, mm
PWR_W = 0.60      # power track width, mm
VIA_D = 0.6       # via drill
VIA_W = 1.0       # via diameter

Y_SENS = 5.0
Y_CAP = 9.8
Y_3V3 = 11.0
Y_STITCH = 19.6
Y_CLK = 20.5
Y_LOAD = 21.5
Y_DOUT = 22.4
Y_DIN = 23.2
WIDTH = 26.0

F = None  # set to pcbnew.F_Cu at runtime
B = None


def mmf(v):
    return v / 1e6


class Gen:
    def __init__(self, args, out_path):
        self.a = args
        self.pitch = args.pitch
        self.n = args.squares
        self.length = self.pitch * self.n
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        # NewBoard attaches a project; CreateEmptyBoard segfaults on zone fill.
        self.board = pcbnew.NewBoard(out_path)
        self.out_path = out_path
        self.nets = {}

    # -- primitives ---------------------------------------------------------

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

    def via(self, x, y, netname):
        v = pcbnew.PCB_VIA(self.board)
        v.SetPosition(MM(x, y))
        v.SetDrill(int(VIA_D * 1e6))
        v.SetWidth(int(VIA_W * 1e6))
        v.SetLayerPair(F, B)
        v.SetNet(self.net(netname))
        self.board.Add(v)

    def text(self, s, x, y, size=1.0):
        t = pcbnew.PCB_TEXT(self.board)
        t.SetText(s)
        t.SetPosition(MM(x, y))
        t.SetLayer(pcbnew.F_SilkS)
        t.SetTextSize(MM(size, size))
        t.SetTextThickness(int(0.15 * 1e6))
        self.board.Add(t)

    def silk_seg(self, x1, y1, x2, y2):
        s = pcbnew.PCB_SHAPE(self.board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(MM(x1, y1))
        s.SetEnd(MM(x2, y2))
        s.SetLayer(pcbnew.F_SilkS)
        s.SetWidth(int(0.12 * 1e6))
        self.board.Add(s)

    # -- board --------------------------------------------------------------

    def outline(self):
        pts = [(0, 0), (self.length, 0), (self.length, WIDTH),
               (0, WIDTH), (0, 0)]
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            s = pcbnew.PCB_SHAPE(self.board)
            s.SetShape(pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(MM(x1, y1))
            s.SetEnd(MM(x2, y2))
            s.SetLayer(pcbnew.Edge_Cuts)
            s.SetWidth(int(0.1 * 1e6))
            self.board.Add(s)

    def gnd_zones(self):
        for layer in (F, B):
            z = pcbnew.ZONE(self.board)
            z.SetLayer(layer)
            z.SetNet(self.net("GND"))
            chain = pcbnew.SHAPE_LINE_CHAIN()
            for x, y in ((0.6, 0.6), (self.length - 0.6, 0.6),
                         (self.length - 0.6, WIDTH - 0.6),
                         (0.6, WIDTH - 0.6)):
                p = MM(x, y)
                chain.Append(p.x, p.y)
            chain.SetClosed(True)
            z.Outline().AddOutline(chain)
            z.SetLocalClearance(int(0.3 * 1e6))
            z.SetMinThickness(int(0.25 * 1e6))
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
            self.board.Add(z)

    def sensor_cell(self, i, u9):
        """One square: sensor, cap, optional pull-up, power and output."""
        a = self.a
        cx = self.pitch / 2.0 + i * self.pitch
        spins = SENSOR_PINOUTS[a.sensor]
        netname = "S{}".format(i + 1)

        u = self.load_fp("Package_TO_SOT_SMD", "SOT-23",
                         "U{}".format(i + 1), a.sensor_value, cx, Y_SENS)
        self.assign(u, spins["vcc"], "+3V3")
        self.assign(u, spins["gnd"], "GND")
        self.assign(u, spins["out"], netname)

        c = self.load_fp("Capacitor_SMD", "C_0603_1608Metric",
                         "C{}".format(i + 1), "100n", cx - 4.5, Y_CAP)
        self.assign(c, "1", "+3V3")
        self.assign(c, "2", "GND")

        self.text("S{}".format(i + 1), cx + 3.6, Y_SENS - 1.8, size=0.8)
        self.silk_seg(cx, 0.8, cx, 2.2)      # magnet target column mark

        # VCC (top-left pad): jog left past the OUT pad column, then down
        # to the 3V3 bus.
        vx, vy = self.pad_xy(u, spins["vcc"])
        self.track(vx, vy, cx - 2.6, vy, "+3V3")
        self.track(cx - 2.6, vy, cx - 2.6, Y_3V3, "+3V3")
        self.via(cx - 2.6, Y_3V3, "+3V3")
        # cap: 3V3 pad straight down to the bus, GND pad stitched upward
        c1x, c1y = self.pad_xy(c, "1")
        self.track(c1x, c1y, c1x, Y_3V3, "+3V3")
        self.via(c1x, Y_3V3, "+3V3")
        c2x, c2y = self.pad_xy(c, "2")
        self.track(c2x, c2y, c2x, c2y - 1.4, "GND")
        self.via(c2x, c2y - 1.4, "GND")
        # sensor GND: stitch via placed according to which pad GND is on --
        # right-center pad (DRV5032): stub right; bottom-left pad (AH18xx):
        # stub down into the free band above the cap row.
        gx, gy = self.pad_xy(u, spins["gnd"])
        if gx > cx:
            self.track(gx, gy, gx + 1.4, gy, "GND")
            self.via(gx + 1.4, gy, "GND")
        else:
            self.track(gx, gy, gx, 7.5, "GND")
            self.via(gx, 7.5, "GND")

        # OUT (bottom-left pad): straight drop to the lane at the register
        # pad's own y, B.Cu lane to a via beside the pad, stub in.
        dpad = HC165[D_OF_SENSOR[i]]
        px, py = self.pad_xy(u9, dpad)
        ox, oy = self.pad_xy(u, spins["out"])
        self.track(ox, oy, ox, py, netname)
        self.via(ox, py, netname)
        stub_x = px - 1.8 if i < self.n // 2 else px + 1.8
        self.track(ox, py, stub_x, py, netname, B)
        self.via(stub_x, py, netname)
        self.track(stub_x, py, px, py, netname)

        if a.pullups:
            r = self.load_fp("Resistor_SMD", "R_0603_1608Metric",
                             "R{}".format(i + 2), "100k", cx + 2.8, Y_CAP)
            self.assign(r, "1", netname)
            self.assign(r, "2", "+3V3")
            r1x, r1y = self.pad_xy(r, "1")
            r2x, r2y = self.pad_xy(r, "2")
            self.track(r1x, r1y, ox, r1y, netname)   # tap the OUT drop
            self.track(r2x, r2y, r2x, Y_3V3, "+3V3")
            self.via(r2x, Y_3V3, "+3V3")

    def register(self, mid):
        """74HC165 + support parts; returns the footprint."""
        u9 = self.load_fp("Package_SO", "SOIC-16_3.9x9.9mm_P1.27mm", "U9",
                          "74HC165", mid, 15.0)
        for name, netname in (("VCC", "+3V3"), ("GND", "GND"), ("CE", "GND"),
                              ("PL", "LOAD"), ("CP", "CLK"),
                              ("DS", "DATA_IN"), ("Q7", "DATA_OUT")):
            self.assign(u9, HC165[name], netname)
        for i in range(8):
            self.assign(u9, HC165[D_OF_SENSOR[i]], "S{}".format(i + 1))
        # pin 7 (/Q7) is intentionally left unconnected

        c9 = self.load_fp("Capacitor_SMD", "C_0603_1608Metric", "C9", "100n",
                          mid + 7.5, Y_CAP)
        self.assign(c9, "1", "+3V3")
        self.assign(c9, "2", "GND")
        c1x, c1y = self.pad_xy(c9, "1")
        self.track(c1x, c1y, c1x, Y_3V3, "+3V3")
        self.via(c1x, Y_3V3, "+3V3")
        c2x, c2y = self.pad_xy(c9, "2")
        self.track(c2x, c2y, c2x, c2y - 1.4, "GND")
        self.via(c2x, c2y - 1.4, "GND")

        # VCC pin 16 (right column, top): right then down onto the bus
        x, y = self.pad_xy(u9, HC165["VCC"])
        self.track(x, y, x + 2.0, y, "+3V3")
        self.track(x + 2.0, y, x + 2.0, Y_3V3, "+3V3")
        self.via(x + 2.0, Y_3V3, "+3V3")
        # GND pin 8 (left column, bottom): stub left, via into the pour
        x, y = self.pad_xy(u9, HC165["GND"])
        self.track(x, y, x - 1.8, y, "GND")
        self.via(x - 1.8, y, "GND")
        # CE pin 15 connects through the F.Cu pour (solid connect); a stitch
        # via right of the register ties that pour region down to B.Cu.
        self.via(mid + 6.0, 12.2, "GND")

        # CP -> CLK bus / PL -> LOAD bus, routed around the left pad column
        x, y = self.pad_xy(u9, HC165["CP"])
        self.track(x, y, mid - 6.5, y, "CLK")
        self.track(mid - 6.5, y, mid - 6.5, Y_CLK, "CLK")
        self.via(mid - 6.5, Y_CLK, "CLK")
        x, y = self.pad_xy(u9, HC165["PL"])
        self.track(x, y, mid - 7.5, y, "LOAD")
        self.track(mid - 7.5, y, mid - 7.5, Y_LOAD, "LOAD")
        self.via(mid - 7.5, Y_LOAD, "LOAD")

        # Q7 -> DATA_OUT run (westward), DS <- DATA_IN run (eastward)
        x, y = self.pad_xy(u9, HC165["Q7"])
        self.track(x, y, mid + 6.5, y, "DATA_OUT")
        self.track(mid + 6.5, y, mid + 6.5, Y_DOUT, "DATA_OUT")
        x, y = self.pad_xy(u9, HC165["DS"])
        self.track(x, y, mid + 8.0, y, "DATA_IN")
        self.track(mid + 8.0, y, mid + 8.0, Y_DIN, "DATA_IN")

        # pull-down on the chain input, tapping the DATA_IN run
        r1 = self.load_fp("Resistor_SMD", "R_0603_1608Metric", "R1", "100k",
                          mid + 9.5, 24.4)
        self.assign(r1, "1", "DATA_IN")
        self.assign(r1, "2", "GND")
        x, y = self.pad_xy(r1, "1")
        self.track(x, y, x, Y_DIN, "DATA_IN")
        x, y = self.pad_xy(r1, "2")
        self.track(x, y, x + 1.4, y, "GND")
        self.via(x + 1.4, y, "GND")
        return u9

    def connector(self, ref, value, end_x, sgn, data_net, data_y):
        """Side-entry 6-pin JST-XH at a strip end.  sgn=+1: left end (J1),
        sgn=-1: right end (J2).  Pinout keeps a ground next to the clock
        for cable signal integrity: 1=3V3 2=GND 3=CLK 4=GND 5=LOAD 6=DATA.
        Escape plan (x offsets from the strip end; pad column 5 mm in; all
        horizontal jogs run at the pad's own y):
            pad1 3V3  -> B.Cu jog to +-7,  B.Cu vertical to the 3V3 bus
            pad2/4 GND-> pours (solid THT connect)
            pad3 CLK  -> F.Cu to +-10.8 (J1) / +-9.4 (J2), via, B.Cu down
            pad5 LOAD -> F.Cu to +-9.4 (J1, B.Cu down) / +-10.8 (J2, F.Cu
                         down with the via at the bus, clearing the 3V3 bus)
            pad6 DATA -> F.Cu to +-14, F.Cu vertical to the DATA run
        """
        # KiCad rotates +x pad rows toward -y for rot=90, so rot=270 lays
        # J1's pads downward from the anchor (pad1 on top) and rot=90 lays
        # J2's upward (pad1 at the bottom).  Escape plans are verified
        # crossing-free for exactly these two arrangements.
        x0 = end_x + sgn * 5.0
        j = self.load_fp("Connector_JST",
                         "JST_XH_S6B-XH-A_1x06_P2.50mm_Horizontal",
                         ref, value, x0, 7.0 if sgn > 0 else 19.5,
                         rot=270 if sgn > 0 else 90)
        want_pad1_y = 7.0 if sgn > 0 else 19.5
        assert abs(self.pad_xy(j, "1")[1] - want_pad1_y) < 0.01, \
            "unexpected connector pad order"
        for num, netname in (("1", "+3V3"), ("2", "GND"), ("3", "CLK"),
                             ("4", "GND"), ("5", "LOAD"), ("6", data_net)):
            self.assign(j, num, netname)

        def esc(num, netname, jog, target_y, jog_layer, vert_layer,
                via_at_jog=False, via_at_target=False):
            px, py = self.pad_xy(j, num)
            vx = end_x + sgn * jog
            self.track(px, py, vx, py, netname, jog_layer)
            if via_at_jog:
                self.via(vx, py, netname)
            self.track(vx, py, vx, target_y, netname, vert_layer)
            if via_at_target:
                self.via(vx, target_y, netname)

        esc("1", "+3V3", 7.0, Y_3V3, B, B)
        if sgn > 0:
            # left end: LOAD vertical at 9.4 stops short of the CLK bus
            # (which starts at 10.8); both drop to B.Cu at the jog.
            esc("3", "CLK", 10.8, Y_CLK, F, B, via_at_jog=True)
            esc("5", "LOAD", 9.4, Y_LOAD, F, B, via_at_jog=True)
        else:
            # right end: pad5 sits above the 3V3 bus, so LOAD stays on
            # F.Cu (outside the CLK jog's x range) with a via at the bus.
            esc("3", "CLK", 9.4, Y_CLK, F, B, via_at_jog=True)
            esc("5", "LOAD", 10.8, Y_LOAD, F, F, via_at_target=True)
        esc("6", data_net, 14.0, data_y, F, F)
        return j

    def build(self):
        pitch, n, L = self.pitch, self.n, self.length
        mid = L / 2.0
        self.outline()

        u9 = self.register(mid)
        for i in range(n):
            self.sensor_cell(i, u9)

        self.connector("J1", "CTRL", 0.0, +1, "DATA_OUT", Y_DOUT)
        self.connector("J2", "NEXT", L, -1, "DATA_IN", Y_DIN)

        # bulk capacitor for the strip (unsynchronized sensor sample pulses);
        # pad1 lands at x=11.5, the one bus spot clear of both the J1 CLK
        # via (10.8, 12.0) and square 1's cap via at every supported pitch
        c10 = self.load_fp("Capacitor_SMD", "C_0805_2012Metric", "C10",
                           "10u", 12.45, 5.5)
        self.assign(c10, "1", "+3V3")
        self.assign(c10, "2", "GND")
        x, y = self.pad_xy(c10, "1")
        self.track(x, y, x, Y_3V3, "+3V3")
        self.via(x, Y_3V3, "+3V3")
        x, y = self.pad_xy(c10, "2")
        self.track(x, y, x, y - 1.4, "GND")
        self.via(x, y - 1.4, "GND")

        # long buses (B.Cu) between the connector verticals
        self.track(7.0, Y_3V3, L - 7.0, Y_3V3, "+3V3", B, PWR_W)
        self.track(10.8, Y_CLK, L - 9.4, Y_CLK, "CLK", B)
        self.track(9.4, Y_LOAD, L - 10.8, Y_LOAD, "LOAD", B)
        # data runs (F.Cu) from the connectors to the register
        self.track(14.0, Y_DOUT, mid + 6.5, Y_DOUT, "DATA_OUT")
        self.track(L - 14.0, Y_DIN, mid + 8.0, Y_DIN, "DATA_IN")

        # GND stitch row between squares
        for i in range(1, n):
            self.via(i * pitch, Y_STITCH, "GND")

        # mounting holes
        h1 = self.load_fp("MountingHole", "MountingHole_2.7mm_M2.5_Pad", "H1",
                          "", pitch, 3.4)
        self.assign(h1, "1", "GND")
        h2 = self.load_fp("MountingHole", "MountingHole_2.7mm_M2.5_Pad", "H2",
                          "", L - pitch, 3.4)
        self.assign(h2, "1", "GND")

        # silkscreen
        self.text("chessbit strip v1  pitch {:g} mm".format(pitch),
                  mid, 2.0, size=1.2)
        self.text("CTRL", 8.0, 24.6, size=0.9)
        self.text("NEXT", L - 8.0, 24.6, size=0.9)
        self.text("1:3V3 2:GND 3:CLK 4:GND 5:LOAD 6:DATA", mid - 40.0, 24.6,
                  size=0.8)
        # project URL in the top band, clear of the title and both M2.5 holes
        self.text(PROJECT_URL, mid + 60.0, 2.0, size=1.2)

        self.gnd_zones()
        filler = pcbnew.ZONE_FILLER(self.board)
        filler.Fill(self.board.Zones())

    def save(self):
        self.board.Save(self.out_path)
        print("wrote", self.out_path)


def main():
    global F, B
    F, B = pcbnew.F_Cu, pcbnew.B_Cu

    ap = argparse.ArgumentParser()
    ap.add_argument("--pitch", type=float, default=50.0,
                    help="square size in mm (default 50)")
    ap.add_argument("--squares", type=int, default=8)
    ap.add_argument("--sensor", choices=list(SENSOR_PINOUTS),
                    default="drv5032-sot23")
    ap.add_argument("--sensor-value", default="DRV5032FA")
    ap.add_argument("--pullups", action="store_true",
                    help="add per-sensor 100k pull-ups (open-drain sensors)")
    ap.add_argument("--out",
                    default="../kicad/sensor-strip/sensor-strip.kicad_pcb")
    args = ap.parse_args()
    if args.squares % 2:
        sys.exit("--squares must be even (register sits mid-strip)")
    if args.pitch < 36:
        sys.exit("--pitch below 36 mm leaves no room for the cell parts")

    g = Gen(args, os.path.abspath(args.out))
    g.build()
    g.save()


if __name__ == "__main__":
    main()
