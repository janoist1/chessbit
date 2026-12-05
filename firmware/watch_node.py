"""Continuous single-node monitor -- no keypresses, watch the LED instead.

Reads one node in a loop and prints a line only when the sensor changes
state, so you can sweep a magnet around the board and read the result off
the built-in LED without looking at the screen.

    lit LED   = magnet detected (sensor output low)
    dark LED  = no field

Run it on the ESP32:

    import watch_node

Stop it with Ctrl-C.  If the LED turns out to work the other way round on
your board, flip "led_active_low" in the board profile in config.py.

NOTE: a neodymium magnet is nickel-plated and therefore CONDUCTIVE.  Put a
strip of tape on it before resting it on a bare board -- otherwise it
shorts the exposed joints together and drops the supply, which looks
exactly like a dead sensor.
"""

import time

import config
from lib.board_state import expected_node_bytes, node_status
from lib.boardlink import ShiftChain

try:
    from machine import Pin
except ImportError:      # host-side import for linting only
    Pin = None

HW_REV = getattr(config, "NODE_HW_REV", 1)
EXPECTED = expected_node_bytes(HW_REV)
LABELS = {"piece": "MAGNET", "idle": "EMPTY", "dead": "DEAD (D0 missing)",
          "frozen": "NOT SHIFTING"}


def _led():
    profile = config.BOARDS[config.BOARD]
    pin = profile.get("led")
    if pin is None or Pin is None:
        return None, False
    return Pin(pin, Pin.OUT), bool(profile.get("led_active_low"))


def main(hz=25):
    chain = ShiftChain(1, sck=config.PIN_SCK, miso=config.PIN_MISO,
                       mosi=config.PIN_MOSI, load=config.PIN_LOAD,
                       baud=config.SPI_BAUD, polarity=config.SPI_POLARITY,
                       phase=config.SPI_PHASE, soft=config.USE_SOFT_SPI)
    led, active_low = _led()
    chain.read_raw()     # the first frame after power-up is undefined

    delay = max(1, 1000 // hz)
    prev = None
    changes = 0
    t0 = time.ticks_ms()
    print("watching node -- move a magnet over the sensor, Ctrl-C to stop")

    try:
        while True:
            raw = chain.read_raw()[0]
            state = node_status(raw, HW_REV)
            magnet = state == "piece"
            if led is not None:
                led.value(0 if magnet == active_low else 1)
            if raw != prev:
                if prev is not None:
                    changes += 1
                note = ("  <- grounded input reads high"
                        if state in ("idle", "piece") and raw not in EXPECTED else "")
                print("%7d ms  0x%02X  %s%s"
                      % (time.ticks_diff(time.ticks_ms(), t0), raw,
                         LABELS[state], note))
                prev = raw
            time.sleep_ms(delay)
    except KeyboardInterrupt:
        if led is not None:
            led.value(1 if active_low else 0)
        print("stopped after %d changes" % changes)


main()
