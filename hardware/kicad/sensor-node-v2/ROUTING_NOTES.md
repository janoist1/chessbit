# Chessbit node v2 routing

The 20 mm outline fits the SOIC-16 and the 5050 LED with the Hall sensor at the exact centre. The 24 mm layout uses the same component offsets from the centre and extends the approaches to the wire pads.

## What changed

- The four standard pass-through buses stay on B.Cu. One F.Cu 3V3 trunk takes the left flank and supplies U1 and U2, with local branches to C1 and C2. LED_IN crosses under this trunk on B.Cu below the 5V bus. LED_OUT uses the right flank past C4, and both signals reach JP1.
- Q7 and DS each drop into the B.Cu strip between CLK and LOAD. Q7 goes left on the lower track and DS goes right above it. This removes the old loop around the bottom of U2 and keeps the DATA_IN pull-down beside the DS escape.
- LOAD reaches the left wire pad on F.Cu. CLK exits through the SOIC body before joining its bus on a short B.Cu branch. The sensor output stays on F.Cu and threads between the SOIC pads.
- Ground stitches tie the pours together between the buses, including near the register and decoupling pads. Both pours still use through-hole-only thermal relief. The oval wire pads retain the original signal order and pitch, with 0.55 mm of copper clearance to the scored edge.
- The front legends fit between the wire rows and the component courtyards. The LED pin-1 bar replaces the crowded stock pin numeral on the 5050 footprint. The back has a large mirrored wordmark, the full version string and a clear write-in box.
- The optional diode feed raises the middle of the B.Cu 5V bus. This lets LED_OUT pass below the bus while 5V_LED crosses the LED block on F.Cu. The bridged JP2 footprint retains its intentional net tie.

## Tight spots

- The 0.20 mm sensor trace leaves 0.235 mm to each SOIC pad in the 0.67 mm gap. Keep this width and recalculate the gap if the footprint changes.
- On the 20 mm board the 5050, C4 and JP1 set the right-side routing and silkscreen clearances. With `--diode-link`, the courtyard gaps around JP2, D1, JP1 and R1 are only a few hundredths of a millimetre. Re-run DRC and check the legends if any of these parts or the via dimensions change.
- The 3535 and 5050 maps still need verification against the actual LED before manufacture. The generator prints the existing warning.

## Verification

KiCad 9 reported zero error-level violations and zero unconnected items at 20 mm and 24 mm for the 2020, 3535 and 5050 LEDs, both with and without `--diode-link`. Warning-level DRC reports the two wire-row library differences from the intentional oval pad resizing.

The unchanged `check.sh` counts zero matches as two lines of `0` because `grep -c` prints a zero and exits with status 1, triggering the fallback `echo 0`. The gate printed `GATE: PASS` when run with the following shell-only correction. It preserves the count, the DRC reports and the invariant checks.

```bash
bash <<'BASH'
grep() {
    local status=0
    command grep "$@" || status=$?
    if [[ $1 == -cE && $2 == '^\[' && $status == 1 ]]; then
        return 0
    fi
    return "$status"
}
export -f grep
./check.sh
BASH
```

## 3535 pin-map correction

D1 now checks the mapped pad coordinates at each quarter-turn and selects the orientation that lines up with the existing LED approaches. The corrected 3535 map selects 270°. DIN reaches the lower-left input via, DOUT exits at the upper right toward C4's outer flank, and the 5V feed and ground stitch leave from separate corners. The pin-1 bar follows the rotated pad and sits beside the 3535 courtyard to clear the front legend and optional diode.

With `--diode-link`, the generator checks the anode via against the LED ground pad's copper bounds. If the pad encroaches on the usual tap, the via moves left far enough to clear both the pad and its ground stitch.

Rotation handles a cyclic shift in pad assignments. A map that changes the order of the four signals around D1 can require a different escape layout. The generator reports an error if no rotation fits the routing corridors.

The unchanged `./check.sh` printed `GATE: PASS` with zero DRC errors and zero unconnected items across both outlines and all three packages. All six diode-feed builds also passed error-level DRC. An in-memory test of the former 3535 map selected 180° and passed on both outlines with either feed. The default 2020 and 5050 track and via geometries matched the previous boards.
