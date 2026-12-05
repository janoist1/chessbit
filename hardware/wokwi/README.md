# Wokwi simulation — node + ESP32 together

This Wokwi project **runs a chessbit node chain with the emulated ESP32**:
the real firmware driver (`boardlink.ShiftChain`) reads out a row of custom 74HC165
chips, with one pushbutton per node in place of the Hall sensor.
Press a button (magnet on the square) → the square switches to "occupied" on the serial monitor.
This is the **node ↔ ESP32 read path live**, on emulated silicon.

By default it is an 8-node row (one rank) — the smallest layout that shows the
whole chain. Larger board: `python3 generate_wokwi.py 16`.

## What it shows — and what it does not

- ✅ The **logical** operation of the node chain with the ESP32: latch →
  shift out → bit order → square mapping, with the **real driver code**.
- ✅ The chaining (Q7→DS) and the serpentine/mapping, made visible.
- ⚠️ It does **not** show analog timing/resistors — the `hardware/sim/`
  ngspice model covers that. The demo uses SoftSPI mode 0 (the most robust
  for Wokwi's timing model); the real HW default is hardware SPI mode 2.
  If you see a one-square shift in the simulation, that is
  exactly the `R4` mode dependence — live. (see [`../DECISIONS.md`](../DECISIONS.md),
  [`../../docs/03-electronics.md`](../../docs/03-electronics.md))

The correctness of the full pipeline on CPython is proven by
[`firmware/tests/test_boardlink.py`](../../firmware/tests/test_boardlink.py);
Wokwi is the **demonstration**.

## Files

| File | Role |
|---|---|
| `chip-74hc165.chip.c` / `.chip.json` | custom 74HC165 PISO register (the chip logic + pins) |
| `generate_wokwi.py` | generator for `diagram.json` (parametric N nodes) + a snapshot of the firmware modules |
| `diagram.json` | the circuit (ESP32 + N chips + N buttons + CLK/LOAD bus + DATA chain) |
| `main.py` | MicroPython demo — drives the real `boardlink`/`board_state` modules |
| `config.py`, `board_state.py`, `boardlink.py` | real modules copied from `firmware/` (the generator refreshes them — do not edit here) |
| `wokwi.toml` | VS Code Wokwi extension / wokwi-cli config |

## Running

### A) Browser — wokwi.com (no local dependencies, the simplest)

1. [wokwi.com](https://wokwi.com) → **New Project** → *MicroPython on ESP32*.
2. Copy the contents of `diagram.json` into the project's "diagram.json" tab.
3. Create `main.py`, and copy this folder's `main.py`,
   `config.py`, `board_state.py`, `boardlink.py` files into it (all four `.py`).
4. **Add custom chip**: upload `chip-74hc165.chip.c` and
   `chip-74hc165.chip.json` (wokwi.com compiles it server-side).
5. **Start** → the header appears on the serial monitor; press a button, and
   its square switches to `#`.

### B) VS Code Wokwi extension / wokwi-cli

1. Get an ESP32 MicroPython image
   ([micropython.org](https://micropython.org/download/ESP32_GENERIC/)),
   and set the `firmware`/`elf` fields of `wokwi.toml`.
2. Flash the `.py` files to the MicroPython filesystem (e.g. with `mpremote`),
   or put them in the Wokwi flash image.
3. Open the folder in VS Code with the Wokwi extension, or run `wokwi-cli .`.

## Regenerating

```bash
python3 generate_wokwi.py [N]   # N = number of nodes (default 8)
```

The generator rewrites `diagram.json` **and** refreshes the copied firmware
modules from the `firmware/` source — so the demo always runs the real driver.
