# Roadmap

v1 is deliberately minimal: per-square occupancy sensing, USB serial JSON output, nothing more. This doc collects where to go next and, more importantly, whether the current hardware is enough for each direction or a new PCB is needed.

Starting point: [firmware/config.py](../firmware/config.py) and [hardware/DECISIONS.md](../hardware/DECISIONS.md) have already prepared for expansion in several places; they are referenced concretely below.

## Short term — software only

None of these need any hardware change; they work with the current v1 node modules and the ESP32 DevKitC.

- **WiFi/BLE event streaming.** The ESP32-WROOM-32 module has WiFi and BLE built in, and MicroPython supports both. The firmware writes every event as a JSON line through a single `emit()` function ([firmware/main.py](../firmware/main.py)) — swapping the transport (TCP/WebSocket alongside or instead of the serial port) happens at this one point and does not touch the move detection logic.
- **Lichess integration via the Board API.** A host-side bridge can feed the lichess Board API directly from the serial JSON events (the `move` event also carries `uci` + `fen` fields, see [06-firmware.md](06-firmware.md)). chess.com has no public board API — this stays a TODO until that changes.
- **python-chess on the host side.** [tools/monitor.py](../tools/monitor.py) already collects a UCI move list, from which python-chess can produce a PGN; the same library can also run as a secondary legality check on the moves coming from the board. Pure host-side development, no need to touch the firmware.

## Mid term — add-on hardware, v1 modules stay

- **Per-square LEDs for move hints.** A WS2812 LED strip *next to* the node modules, glued to the carrier panel (aligned with the square centers, the LEDs shine upward through the wood/frame gaps — the light path has to be worked out experimentally per board, TODO). Driving it needs one free ESP32 GPIO and a separate 5 V supply; the five wires of the module chain are taken, so the LED data runs on a separate wire. An LED *integrated* into the module, however, would already mean a new PCB (v2 node).
- **Clock / DGT-compatible output.** The DGT board protocol can be emulated on the host side from the JSON event stream, so existing DGT-compatible clock and broadcast software (e.g. chess clocks, live board) can be hooked up with a bridge program. Alternative: a second UART on the ESP32 directly to a clock. Concrete protocol choice: TODO.
- **Battery operation.** The sensor side is particularly well suited to this: the DRV5032FA averages 1.6 µA ([hardware/DECISIONS.md](../hardware/DECISIONS.md) D1), so even 64 of them draw only ~0.1 mA, and the static consumption of the 74HC165 is negligible. The dominant consumer is the ESP32: scanning needs an active CPU, so the strategy is duty-cycled operation (light/deep sleep between scans, lower `SCAN_HZ`). Because of the DevKitC's USB-UART bridge and LDO, true battery operation needs a bare WROOM module or a low-power dev board — this affects the ESP32-side carrier, not the sensor modules.

## Long term — new PCB or new architecture

- **Piece identification with polarity coding.** The groundwork is already done: per decision D2, *every magnet goes into the pieces with the same pole facing down*, precisely so that polarity can later carry information (e.g. light = north, dark = south pole down). The current DRV5032FA, however, is omnipolar, so it cannot see polarity in principle — this needs a v2 module with a polarity-sensitive (unipolar/latch) sensor or a sensor pair. The respin is cheap: the sensor pinout is configurable in the generators (`SENSOR_PINOUTS` in [generate_node_pcb.py](../hardware/generator/generate_node_pcb.py); for an open-drain sensor, the strip variant, [generate_strip_pcb.py](../hardware/generator/generate_strip_pcb.py), adds a pull-up with the `--pullups` switch).
- **Analog Hall / multiple threshold levels.** Different magnet size (field strength) per piece type + an analog Hall sensor or multiple thresholds = partial piece type identification. A new PCB is needed (analog signal path, ADC or multiplexer for 64 channels), and the R3 risk applies here in a magnified form: because of sensor and magnet tolerances it is not viable without per-square calibration.
- **NFC.** Full piece identification (a tag in every piece, an antenna per square or scanning) — an entirely new hardware layer, with orders of magnitude higher power consumption and cost. Worth it only if the polarity- and field-strength-based solutions prove insufficient.

## What the current hardware can do — what needs a new PCB

| Feature | Works with v1 hardware? | Notes |
|---|---|---|
| WiFi/BLE streaming | yes | built into the ESP32, firmware only |
| Lichess Board API | yes | host-side bridge from the serial JSON |
| python-chess PGN / legality | yes | host side only |
| WS2812 LED strip next to the modules | yes | +1 GPIO, +5 V supply, separate wire |
| LED integrated into the module | no | v2 PCB |
| Clock / DGT-compatible output | yes | bridge program or second UART |
| Battery operation | partly | sensor chain yes; the ESP32 carrier has to be replaced |
| Polarity-coded piece identification | no | magnets prepared (D2), but needs a v2 module with a polarity-sensitive sensor |
| Analog Hall / multiple thresholds | no | new PCB + calibration (R3) |
| NFC | no | entirely new hardware |

Related docs: [01-architecture.md](01-architecture.md) (architecture), [03-electronics.md](03-electronics.md) (wiring), [06-firmware.md](06-firmware.md) (configuration and JSON protocol), and the [hardware/DECISIONS.md](../hardware/DECISIONS.md) decision log.
