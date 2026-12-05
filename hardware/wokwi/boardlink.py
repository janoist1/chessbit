"""Hardware driver for the 74HC165 sensor chain (MicroPython / ESP32).

Chain wiring (all strips share the bus lines):
    ESP32 PIN_SCK  -> CP    (clock, 74HC165 pin 2) on every strip
    ESP32 PIN_LOAD -> /PL   (parallel load, pin 1) on every strip
    ESP32 PIN_MISO <- Q7    (pin 9) of strip #1; each strip's DS (pin 10)
                      comes from the next strip's Q7; last strip's DS
                      is tied to GND
    /CE (clock enable, pin 15) tied to GND on every strip

Read sequence: pulse /PL low to latch all sensor states, then clock out
NUM_STRIPS bytes over SPI.  SPI mode 2 (polarity=1, phase=0) samples the
pre-loaded Q7 bit before the first shift edge, so the first bit read is
strip #1's D7 with no launch/sample race.  Mode 0 at <= 2 MHz is the
documented fallback if a one-bit rotation is ever observed.
"""

from machine import Pin, SPI, SoftSPI


class ShiftChain:
    def __init__(self, n_bytes, sck, miso, mosi, load,
                 baud=1_000_000, polarity=1, phase=0, soft=False):
        self.n_bytes = n_bytes
        self.buf = bytearray(n_bytes)
        self.load = Pin(load, Pin.OUT, value=1)
        if soft:
            self.spi = SoftSPI(baudrate=baud, polarity=polarity, phase=phase,
                               sck=Pin(sck), mosi=Pin(mosi), miso=Pin(miso))
        else:
            # VSPI on classic ESP32; id may need adjusting on S2/S3/C3.
            self.spi = SPI(2, baudrate=baud, polarity=polarity, phase=phase,
                           sck=Pin(sck), mosi=Pin(mosi), miso=Pin(miso))

    def read_raw(self):
        """Latch and shift out the whole chain.  Returns the internal
        buffer (valid until the next call)."""
        self.load.value(0)      # parallel load while low...
        self.load.value(1)      # ...latch on rising edge; >=1 us is plenty
        self.spi.readinto(self.buf)
        return self.buf
