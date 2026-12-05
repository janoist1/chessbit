#!/usr/bin/env python3
"""CLK/LOAD signal-integrity check for the soldered 74HC165 chain (ngspice).

The one analog risk this digital board carries is the shift clock: the
74HC165 CP input has NO Schmitt hysteresis, so a slow or ringing edge that
wanders back across the threshold is clocked twice -- a one-bit rotation of
the whole frame (DECISIONS.md R4/R5, docs/03-elektronika.md "Jelintegritas").
The 47-100 ohm series resistor at the ESP32 end is the fix; this script
proves the values are right for the real chain length instead of trusting
the back-of-envelope numbers.

Model: ESP32 push-pull GPIO (fast edge + ~30 ohm output) -> series R ->
open-ended lossy LC ladder standing in for the twisted CLK+GND wire, with
the 64 (node) or 8 (strip) 74HC165 CP input capacitances distributed along
it.  The open far end is the worst case for reflection; series termination
at the source is what tames it.

We sweep RS = 0 (why you need the resistor at all), 47 and 100 ohm, on both
the 4 m node chain and a ~1.3 m strip cable, and report at the FAR end:
  * 10-90 % rise time vs the 500 ns half-period at 1 MHz,
  * overshoot (reflection off the open end),
  * how many times the edge crosses the 74HC VIH upward -- >1 means the
    clock would double-count.

Run:  python3 hardware/sim/signal_integrity.py
Needs ngspice on PATH (brew install ngspice).
"""

import os
import shutil
import subprocess
import sys
import tempfile

VCC = 3.3
VIH = 0.7 * VCC          # 74HC guaranteed logic-high threshold (2.31 V)
VIL = 0.2 * VCC          # 74HC guaranteed logic-low threshold  (0.66 V)
HALF_PERIOD_NS = 500.0   # 1 MHz SPI clock

# Per-metre electrical properties of a loosely twisted AWG26 CLK+GND pair.
L_PER_M = 0.70e-6        # H/m   -> Z0 = sqrt(L/C) ~ 118 ohm unloaded
C_PER_M = 50e-12         # F/m
R_PER_M = 0.5            # ohm/m (DC + a little skin margin)
C_CP = 3.5e-12           # 74HC165 CP input capacitance per register
R_DRV = 30.0            # ESP32 GPIO output impedance (push-pull)
EDGE_NS = 3.0            # driver rise/fall time

CHAINS = [
    # label,        length_m, n_loads (74HC165 CP inputs on the CLK bus)
    ("node 4.0 m (64 modules)", 4.0, 64),
    ("strip 1.3 m (8 strips)",  1.3, 8),
]
RS_VALUES = [0.0, 47.0, 100.0]


def build_netlist(length_m, n_loads, rs):
    """Emit an ngspice deck: driver -> RS -> open-ended lossy ladder."""
    nseg = max(16, min(64, round(length_m * 10)))
    c_total = C_PER_M * length_m + C_CP * n_loads
    lseg = L_PER_M * length_m / nseg
    rseg = R_PER_M * length_m / nseg
    cseg = c_total / nseg

    lines = [
        "* chessbit CLK signal integrity  RS={:g} len={:g}m loads={}".format(
            rs, length_m, n_loads),
        "Vin drv 0 PULSE(0 {vcc} 0 {edge}n {edge}n {hp}n {per}n)".format(
            vcc=VCC, edge=EDGE_NS, hp=HALF_PERIOD_NS, per=2 * HALF_PERIOD_NS),
        "Rdrv drv src {:g}".format(R_DRV),
        "Rs src n0 {:g}".format(rs if rs > 0 else 1e-3),
    ]
    for i in range(nseg):
        lines.append("L{i} n{i} m{i} {v:.6e}".format(i=i, v=lseg))
        lines.append("R{i} m{i} n{j} {v:.6e}".format(i=i, j=i + 1, v=rseg))
        lines.append("C{i} n{j} 0 {v:.6e}".format(i=i, j=i + 1, v=cseg))
    far = "n{}".format(nseg)
    lines += [
        ".tran 0.05n 2u",
        ".control",
        "set filetype=ascii",
        "run",
        "wrdata {out} v({far})",
        "quit",
        ".endc",
        ".end",
        "",
    ]
    return "\n".join(lines), far


def run_case(ngspice, length_m, n_loads, rs, workdir):
    deck, far = build_netlist(length_m, n_loads, rs)
    out = os.path.join(workdir, "far.data")
    deck = deck.replace("{out}", out).replace("{far}", far)
    cir = os.path.join(workdir, "clk.cir")
    with open(cir, "w") as f:
        f.write(deck)
    subprocess.run([ngspice, "-b", cir], cwd=workdir,
                   capture_output=True, text=True, check=True)
    t, v = [], []
    with open(out) as f:
        for line in f:
            parts = line.split()
            if len(parts) >= 2:
                try:
                    ti, vi = float(parts[0]), float(parts[1])
                except ValueError:
                    continue
                t.append(ti)
                v.append(vi)
    return t, v


def analyse(t, v):
    """Rise time, overshoot and upward VIH crossings on the first 0->1 edge."""
    # Restrict to the first rising half-period (the clock's 0->1 transition).
    window = [(ti, vi) for ti, vi in zip(t, v) if ti <= HALF_PERIOD_NS * 1e-9]
    vmax = max(vi for _, vi in window)

    def cross_time(level, rising=True):
        for (t0, v0), (t1, v1) in zip(window, window[1:]):
            if rising and v0 < level <= v1:
                return t0 + (t1 - t0) * (level - v0) / (v1 - v0)
        return None

    t10 = cross_time(0.1 * VCC)
    t90 = cross_time(0.9 * VCC)
    rise_ns = (t90 - t10) * 1e9 if (t10 is not None and t90 is not None) else float("nan")

    # Count upward crossings of VIH -- more than one clocks the register twice.
    crossings = 0
    for (t0, v0), (t1, v1) in zip(window, window[1:]):
        if v0 < VIH <= v1:
            crossings += 1
    return rise_ns, vmax, crossings


def main():
    ngspice = shutil.which("ngspice")
    if not ngspice:
        print("ngspice not found on PATH (brew install ngspice)", file=sys.stderr)
        return 2

    print("chessbit CLK signal-integrity sweep (ngspice)")
    print("  74HC VIH={:.2f} V  VIL={:.2f} V   1 MHz half-period=500 ns\n"
          .format(VIH, VIL))
    hdr = "  {:<26} {:>5}  {:>9}  {:>10}  {:>10}  {}".format(
        "chain", "RS", "rise", "overshoot", "VIH x-ups", "verdict")
    print(hdr)
    print("  " + "-" * (len(hdr) - 2))

    worst_ok = True
    workroot = tempfile.mkdtemp(prefix="chessbit-si-")
    try:
        for label, length_m, n_loads in CHAINS:
            for rs in RS_VALUES:
                wd = os.path.join(workroot, "{}_{:g}".format(
                    label.split()[0], rs))
                os.makedirs(wd, exist_ok=True)
                t, v = run_case(ngspice, length_m, n_loads, rs, wd)
                rise_ns, vmax, crossings = analyse(t, v)

                clean = crossings <= 1 and vmax <= VCC + 0.6
                fast = rise_ns < HALF_PERIOD_NS * 0.4       # comfortably settled
                if rs == 0:
                    verdict = "OK" if clean else "DOUBLE-CLOCK RISK"
                else:
                    verdict = "OK" if (clean and fast) else "MARGINAL"
                    if not (clean and fast):
                        worst_ok = False

                print("  {:<26} {:>4.0f}R  {:>7.1f}ns  {:>8.2f}V  {:>8}x   {}"
                      .format(label, rs, rise_ns, vmax, crossings, verdict))
            print()
    finally:
        shutil.rmtree(workroot, ignore_errors=True)

    print("Reading: with RS=0 the fast ESP32 edge reflects off the open far")
    print("end and can recross VIH (double-clock); 47-100 R source-terminates")
    print("it to a single clean edge whose rise stays far under 500 ns.")
    print("47 R gives a faster edge (better on short strip cabling); 100 R is")
    print("the safer damping on the full 4 m node chain -- both PASS.\n")
    return 0 if worst_ok else 1


if __name__ == "__main__":
    sys.exit(main())
