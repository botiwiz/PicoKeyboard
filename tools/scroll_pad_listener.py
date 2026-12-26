# Scroll pad raw signal listener (CircuitPython, second Ground Studio Marble Pico)
#
# WHAT THIS DOES:
# You don't know this touch pad's protocol yet (its chip is unidentified), so
# this doesn't try to speak SPI/I2C/anything - it just watches the raw
# voltage level on each of the 4 wired pins continuously, and prints a
# timestamped line every time ANY of them changes. Slide your finger on the
# pad while watching the output to see what the chip actually does on the
# wire.
#
# HOW TO READ THE OUTPUT:
# - A pin toggling at a fast, perfectly regular rate even while idle -> likely
#   a clock line (SCK) - the chip (or something) is clocking continuously.
# - A pin that sits still at idle and only toggles irregularly in bursts when
#   you touch the pad -> likely a data line (MOSI/MISO/SDA) or an interrupt /
#   "data ready" line.
# - A pin that's steady HIGH at idle and drops LOW only during a burst of
#   activity on the other lines -> likely a chip-select (CS) or similar
#   "transaction in progress" line.
# - If NOTHING ever changes no matter what you do to the pad, that pin might
#   be power/ground after all, or the pad needs to be actively queried first
#   (some chips stay silent until a host sends a request) - worth rechecking
#   with a multimeter.
#
# HOW TO USE:
# 1. Save this as code.py on the SECOND Pico's CIRCUITPY drive.
# 2. Open its serial console (Mu, etc).
# 3. Touch / slide on the pad and watch for patterns in the printed lines.

import board
import digitalio
import time

# ---- EDIT THIS LIST if you wired the pad to different GPIOs ----
PIN_NAMES = ["GP0", "GP1", "GP2", "GP3"]
# ------------------------------------------------------------------

pins = [getattr(board, name) for name in PIN_NAMES]


def as_input(pin):
    io = digitalio.DigitalInOut(pin)
    io.direction = digitalio.Direction.INPUT
    io.pull = None  # don't assume idle level yet - watch it bare first
    return io


ios = [as_input(p) for p in pins]


def read_bits():
    return tuple(io.value for io in ios)


def format_bits(bits):
    return "".join("1" if b else "0" for b in bits)


print("Scroll pad raw listener starting...")
print("Watching pins: {}".format(PIN_NAMES))
print("Idle levels right now: {}".format(format_bits(read_bits())))
print("Touch/slide the pad now - watching for any change.\n")

last_bits = read_bits()
start = time.monotonic()
change_count = 0

while True:
    bits = read_bits()
    if bits != last_bits:
        change_count += 1
        elapsed_ms = (time.monotonic() - start) * 1000
        print(
            "t={:9.2f}ms  {}  (was {})  [{}]".format(
                elapsed_ms, format_bits(bits), format_bits(last_bits), ", ".join(PIN_NAMES)
            )
        )
        last_bits = bits
        if change_count % 500 == 0:
            print("... {} changes so far ...".format(change_count))
