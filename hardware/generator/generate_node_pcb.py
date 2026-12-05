#!/usr/bin/env python3
"""Generate the chessbit per-square sensor node PCB (KiCad 9).

Runs with KiCad's bundled Python (needs the `pcbnew` module):

    /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 \
        generate_node_pcb.py --out ../kicad/sensor-node/sensor-node.kicad_pcb

One node goes under the center of ONE square; nodes are chained with
soldered wires (no connectors).  Every node is identical, so the same
module retrofits any board size -- spacing is set at installation time.

Circuit: 1x DRV5032FA hall switch (dead center of the board), 1x 74HC165
whose D7 input reads the sensor (D0..D6 and CE grounded), 100 nF at both
ICs plus 1 uF bulk, 100 k pull-down on DS (the last node in the chain
needs no termination), and two 5-position solder-pad rows at the left
(CTRL, toward the master) and right (NEXT) edges:

    1=3V3  2=GND  3=CLK  4=LOAD  5=DATA
    (left DATA = Q7 output toward the master; right DATA = DS input from
    the next node.  Wire the five pads 1:1 between neighbouring nodes.)

Reading: the master shifts one byte per node; bit 7 of each byte (the
first bit clocked out, register input D7) is that node's sensor, the
remaining bits read 0.  Nodes are protocol-compatible with the 8-square
chessbit strip -- strips and nodes may share one chain.

Layout (default 24 x 24 mm): pad rows at x=2 / x=22 on a 2.54 mm grid,
B.Cu bus lines run straight between the 3V3, CLK and LOAD pad pairs
(passing under the SMD-only sensor), GND pours both layers.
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
VIA_D = 0.6
VIA_W = 1.0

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

    def text(self, s, x, y, size=0.9, rot=0.0, layer=None, mirror=False):
        t = pcbnew.PCB_TEXT(self.board)
        t.SetText(s)
        t.SetPosition(MM(x, y))
        t.SetLayer(pcbnew.F_SilkS if layer is None else layer)
        t.SetTextSize(MM(size, size))
        t.SetTextThickness(int(0.13 * 1e6))
        t.SetTextAngleDegrees(rot)
        t.SetMirrored(mirror)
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

    def build(self):
        a = self.a
        S = self.size
        c = S / 2.0                    # sensor sits at the exact center
        spins = SENSOR_PINOUTS[a.sensor]
        self.outline()

        # --- solder-pad rows (plain 2.54 mm THT pads, wire or pin header) --
        # pad k (1..5) at y = c - 5.08 + (k-1)*2.54:  3V3 GND CLK LOAD DATA
        # (PinHeader_1x05 already runs downward at rot=0)
        names = ["3V3", "GND", "CLK", "LOAD"]
        jl = self.load_fp("Connector_PinHeader_2.54mm",
                          "PinHeader_1x05_P2.54mm_Vertical", "J1", "CTRL",
                          2.0, c - 5.08)
        jr = self.load_fp("Connector_PinHeader_2.54mm",
                          "PinHeader_1x05_P2.54mm_Vertical", "J2", "NEXT",
                          S - 2.0, c - 5.08)
        assert abs(self.pad_xy(jl, "5")[1] - (c + 5.08)) < 0.01
        for j, data in ((jl, "DATA_OUT"), (jr, "DATA_IN")):
            for k, netname in enumerate(names, start=1):
                self.assign(j, str(k), netname)
            self.assign(j, "5", data)

        y_3v3 = c - 5.08
        y_clk = c
        y_load = c + 2.54
        y_data = c + 5.08

        # --- B.Cu bus lines straight between the pad pairs -----------------
        # (they pass under the SMD-only sensor; THT pads join on B.Cu)
        self.track(2.0, y_3v3, S - 2.0, y_3v3, "3V3", B, PWR_W)
        self.track(2.0, y_clk, S - 2.0, y_clk, "CLK", B)
        self.track(2.0, y_load, S - 2.0, y_load, "LOAD", B)

        # --- sensor at dead center -----------------------------------------
        u1 = self.load_fp("Package_TO_SOT_SMD", "SOT-23", "U1",
                          a.sensor_value, c, c, rot=0)
        self.assign(u1, spins["vcc"], "3V3")
        self.assign(u1, spins["gnd"], "GND")
        self.assign(u1, spins["out"], "S")
        # crosshair marking the magnet target
        self.silk_seg(c - 3.2, c, c - 1.8, c)
        self.silk_seg(c + 1.8, c, c + 3.2, c)
        self.silk_seg(c, c - 3.2, c, c - 1.8)

        # VCC (top-left pad): straight up on F.Cu, via onto the 3V3 bus
        vx, vy = self.pad_xy(u1, spins["vcc"])
        self.track(vx, vy, vx, y_3v3, "3V3")
        self.via(vx, y_3v3, "3V3")
        # GND (right-center pad): stub right, stitch via between the buses
        gx, gy = self.pad_xy(u1, spins["gnd"])
        self.track(gx, gy, 14.3 + (S - 24.0) / 2.0, gy, "GND")
        self.track(14.3 + (S - 24.0) / 2.0, gy, 14.3 + (S - 24.0) / 2.0,
                   gy + 1.5, "GND")
        self.via(14.3 + (S - 24.0) / 2.0, gy + 1.5, "GND")

        # --- register below the sensor (rot 90: pins 1-8 along the bottom
        # pad row left-to-right, pins 16-9 along the top row) ---------------
        u2 = self.load_fp("Package_SO", "SOIC-16_3.9x9.9mm_P1.27mm", "U2",
                          "74HC165", c, c + 6.4, rot=90)
        for name, netname in (("VCC", "3V3"), ("GND", "GND"), ("CE", "GND"),
                              ("PL", "LOAD"), ("CP", "CLK"),
                              ("DS", "DATA_IN"), ("Q7", "DATA_OUT")):
            self.assign(u2, HC165[name], netname)
        self.assign(u2, HC165["D7"], "S")
        for dn in ("D0", "D1", "D2", "D3", "D4", "D5", "D6"):
            self.assign(u2, HC165[dn], "GND")   # grounded by the pours

        p16x, p16y = self.pad_xy(u2, HC165["VCC"])   # top-left
        p9x, p9y = self.pad_xy(u2, HC165["Q7"])      # top-right
        assert p16x < c < p9x and p16y < c + 6.4, "unexpected U2 pin layout"
        bot_y = self.pad_xy(u2, HC165["PL"])[1]

        # sensor OUT -> D7: jog to the gap between the pad columns at
        # x = c - 1.27 and thread through both pad rows with a 0.2 mm
        # segment (0.235 mm clearance to the 1.27 mm-pitch pads), then jog
        # to the D7 pad inside the bottom corridor.
        ox, oy = self.pad_xy(u1, spins["out"])
        dx, dy = self.pad_xy(u2, HC165["D7"])
        thread_x = c - 1.27
        self.track(ox, oy, ox, c + 1.6, "S")
        self.track(ox, c + 1.6, thread_x, c + 1.6, "S")
        self.track(thread_x, c + 1.6, thread_x, bot_y - 1.375, "S",
                   width=0.2)
        self.track(thread_x, bot_y - 1.375, dx, bot_y - 1.375, "S")
        self.track(dx, bot_y - 1.375, dx, dy, "S")

        # VCC pin 16 (top-left): straight up to the 3V3 bus.  Its 100n (C2)
        # sits in the top cap row -- ~7 mm away through the 0.5 mm bus, a
        # compromise that keeps the crowded left flank routable; the solid
        # GND pours and C3 bulk keep the supply quiet at 1 MHz.
        self.track(p16x, p16y, p16x, y_3v3, "3V3")
        self.via(p16x, y_3v3, "3V3")

        # CP pin 2 (bottom row): up through the body interior, out the left
        # side above the bottom pads, then to a via on the CLK bus
        p2x, p2y = self.pad_xy(u2, HC165["CP"])
        mid_y = c + 6.4
        self.track(p2x, p2y, p2x, mid_y, "CLK")
        self.track(p2x, mid_y, c - 6.1, mid_y, "CLK")
        self.track(c - 6.1, mid_y, c - 6.1, y_clk, "CLK")
        self.via(c - 6.1, y_clk, "CLK")

        # PL pin 1 (bottom-left): out to the left, then up to the LOAD bus
        p1x, p1y = self.pad_xy(u2, HC165["PL"])
        self.track(p1x, p1y, c - 7.4, p1y, "LOAD")
        self.track(c - 7.4, p1y, c - 7.4, y_load, "LOAD")
        self.via(c - 7.4, y_load, "LOAD")

        # GND pin 8 (bottom-right): stub right, via into the pours
        p8x, p8y = self.pad_xy(u2, HC165["GND"])
        self.track(p8x, p8y, p8x + 1.25, p8y, "GND")
        self.via(p8x + 1.25, p8y, "GND")

        # Q7 (top-right) -> around the register bottom -> left DATA pad
        drop_x = c + 6.6
        run_y = S - 1.5
        self.track(p9x, p9y, drop_x, p9y, "DATA_OUT")
        self.track(drop_x, p9y, drop_x, run_y, "DATA_OUT")
        self.track(drop_x, run_y, c - 9.0, run_y, "DATA_OUT")
        self.track(c - 9.0, run_y, c - 9.0, y_data, "DATA_OUT")
        self.track(c - 9.0, y_data, 2.0, y_data, "DATA_OUT")

        # DS (top row) -> over the register's right shoulder -> right DATA
        # pad; the 100k pull-down hangs off the same vertical, which passes
        # between R1's own pads
        p10x, p10y = self.pad_xy(u2, HC165["DS"])
        over_y = c + 2.0
        turn_x = c + 8.6
        self.track(p10x, p10y, p10x, over_y, "DATA_IN")
        self.track(p10x, over_y, turn_x, over_y, "DATA_IN")
        self.track(turn_x, over_y, turn_x, y_data, "DATA_IN")
        self.track(turn_x, y_data, S - 2.0, y_data, "DATA_IN")
        r1 = self.load_fp("Resistor_SMD", "R_0603_1608Metric", "R1", "100k",
                          turn_x, c + 8.6, rot=0)
        self.assign(r1, "1", "DATA_IN")
        self.assign(r1, "2", "GND")
        r11x, r11y = self.pad_xy(r1, "1")
        r12x, r12y = self.pad_xy(r1, "2")
        self.track(turn_x, y_data, turn_x, r11y, "DATA_IN")
        self.track(turn_x, r11y, r11x, r11y, "DATA_IN")
        self.track(r12x, r12y, r12x + 1.4, r12y, "GND")
        self.via(r12x + 1.4, r12y, "GND")

        # --- cap row above the buses (rot 270: pad 1 on top) ----------------
        for ref, val, cxp, cyp in (("C1", "100n", c - 2.8, c - 3.0),
                                   ("C2", "100n", c + 2.2, c - 3.4),
                                   ("C3", "1u", c + 4.0, c - 3.0)):
            cap = self.load_fp("Capacitor_SMD", "C_0603_1608Metric", ref,
                               val, cxp, cyp, rot=270)
            self.assign(cap, "1", "3V3")
            self.assign(cap, "2", "GND")
            x1, y1 = self.pad_xy(cap, "1")
            self.track(x1, y1, x1, y_3v3, "3V3")
            self.via(x1, y_3v3, "3V3")
            x2, y2 = self.pad_xy(cap, "2")
            if ref == "C3":
                self.track(x2, y2, x2 + 1.4, y2, "GND")
                self.via(x2 + 1.4, y2, "GND")
            else:
                self.track(x2, y2, x2, y2 + 1.0, "GND")
                self.via(x2, y2 + 1.0, "GND")

        # --- mounting holes (use NYLON screws near the sensor!) -------------
        for hx, hn in ((5.6, "H1"), (S - 5.6, "H2")):
            h = self.load_fp("MountingHole", "MountingHole_2.2mm_M2_Pad",
                             hn, "", hx, 3.0)
            self.assign(h, "1", "GND")

        # --- silkscreen -------------------------------------------------------
        self.text("chessbit node v1", c, 4.6, size=1.0)
        for k, lbl in enumerate(("3V3", "GND", "CLK", "LOAD", "DATA")):
            y = c - 5.08 + k * 2.54
            self.text(lbl, 5.2, y, size=0.7)
            self.text(lbl, S - 5.2, y, size=0.7)
        # direction labels directly above their own pad rows
        self.text("<CTRL", 4.6, c - 6.4, size=0.7)
        self.text("NEXT>", S - 4.6, c - 6.4, size=0.7)
        # Project URL.  The front is full at 24 mm (title between the mounting
        # holes, pad labels down both edges, U2 and R1 across the bottom), so
        # it goes on the back -- which is the side you see once the node is
        # screwed under the carrier panel.  Mirrored, so it reads from the back.
        self.text(PROJECT_URL, c, S - 3.0, size=1.0,
                  layer=pcbnew.B_SilkS, mirror=True)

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
    ap.add_argument("--size", type=float, default=24.0,
                    help="square board edge length in mm (default 24)")
    ap.add_argument("--sensor", choices=list(SENSOR_PINOUTS),
                    default="drv5032-sot23")
    ap.add_argument("--sensor-value", default="DRV5032FA")
    ap.add_argument("--out",
                    default="../kicad/sensor-node/sensor-node.kicad_pcb")
    args = ap.parse_args()
    if args.size < 24:
        sys.exit("--size below 24 mm does not fit the parts")

    g = Gen(args, os.path.abspath(args.out))
    g.build()
    g.save()


if __name__ == "__main__":
    main()
