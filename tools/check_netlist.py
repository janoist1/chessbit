#!/usr/bin/env python3
"""Assert a KiCad schematic netlist matches its PCB, pad by pad.

Must run under KiCad's bundled Python (needs the `pcbnew` module):

    <kicad-python> tools/check_netlist.py <netlist.net> <board.kicad_pcb>

Exits non-zero (and prints the differences) on any mismatch.  Mounting
holes (refs starting with H) and single-pad / unconnected nets are ignored.
"""

import re
import sys

import pcbnew


def parse_netlist(path):
    text = open(path).read()
    nets = {}
    for chunk in text.split("(net (code ")[1:]:
        name = re.search(r'\(name "([^"]+)"\)', chunk).group(1).lstrip("/")
        pads = set(re.findall(
            r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', chunk))
        if len(pads) > 1:
            nets[name] = pads
    return nets


def parse_pcb(path):
    board = pcbnew.LoadBoard(path)
    nets = {}
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if ref.startswith("H"):
            continue
        for pad in fp.Pads():
            net = pad.GetNetname()
            if net:
                nets.setdefault(net, set()).add((ref, pad.GetNumber()))
    return {n: p for n, p in nets.items() if len(p) > 1}


def main():
    if len(sys.argv) != 3:
        sys.exit("usage: check_netlist.py <netlist.net> <board.kicad_pcb>")
    sch = parse_netlist(sys.argv[1])
    pcb = parse_pcb(sys.argv[2])

    ok = True
    for net in sorted(set(sch) | set(pcb)):
        a, b = sch.get(net, set()), pcb.get(net, set())
        if a != b:
            ok = False
            print("MISMATCH {}: sch-only={} pcb-only={}".format(
                net, sorted(a - b), sorted(b - a)))
    if ok:
        pads = sum(len(v) for v in pcb.values())
        print("netlist OK: {} nets, {} pads match exactly".format(
            len(pcb), pads))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
