# Azoteq IQS572 trackpad raw data listener (CircuitPython, second Marble Pico)
#
# This chip is real and documented (unlike the scroll strip), but I'm not
# fully certain of the exact byte layout of its data registers from memory -
# getting that subtly wrong would be worse than not guessing at all. So this
# follows the protocol parts I'm confident about (confirmed against the
# IQS5xx-B000 datasheet and the Linux kernel's iqs5xx driver):
#   - 7-bit I2C address 0x74
#   - 16-bit (2 byte) register addressing, not the usual 8-bit
#   - RDY is ACTIVE HIGH: the chip raises it when there's data ready to read
#   - after reading, you write to the "END_WINDOW" address (0xEEEE) to let
#     the chip's next sensing cycle proceed
#
# ...and dumps the RAW BYTES from the start of the data window instead of
# trying to decode specific fields as X/Y/gesture. Move a finger around the
# pad and watch which byte positions change - that confirms (or corrects)
# the exact layout empirically, same approach as the scroll strip.
#
# WHAT TO DO WITH THE OUTPUT:
# - If nothing ever prints, the wiring or address is off - check the scan
#   result at startup actually shows 0x74 (or note whatever it DOES show).
# - Once data starts flowing, try: resting finger still in one spot, then
#   moving in a straight line, then a two-finger touch. Watch for byte(s)
#   that change smoothly/proportionally with position (position/gesture
#   data) vs ones that just flip once per touch/release (status flags).
#
# HOW TO USE:
# 1. Save this as code.py on the SECOND Pico's CIRCUITPY drive (same board
#    running the scroll strip - this uses different pins, GP4-7, so it's
#    safe to run alongside/after that).
# 2. Open its serial console and watch.

import board
import busio
import digitalio
import time

I2C_ADDRESS = 0x74
END_WINDOW_REG = bytes([0xEE, 0xEE])
DATA_START_REG = bytes([0x00, 0x00])
READ_LENGTH = 44  # a guess at a reasonable window size - raw bytes either way

RDY_PIN_NAME = "GP6"
NRST_PIN_NAME = "GP7"

rdy = digitalio.DigitalInOut(getattr(board, RDY_PIN_NAME))
rdy.direction = digitalio.Direction.INPUT

nrst = digitalio.DigitalInOut(getattr(board, NRST_PIN_NAME))
nrst.direction = digitalio.Direction.OUTPUT
nrst.value = True  # keep the chip OUT of reset

i2c = busio.I2C(scl=board.GP5, sda=board.GP4, frequency=400000)

while not i2c.try_lock():
    pass

try:
    found = i2c.scan()
finally:
    i2c.unlock()

print("Trackpad raw listener starting...")
print("I2C scan found: {}".format(["0x{:02X}".format(a) for a in found]))
if I2C_ADDRESS not in found:
    print(
        "WARNING: expected address 0x{:02X} not found - check wiring "
        "(SDA=GP4, SCL=GP5, VDD=3V3, GND=GND) before trusting anything below.".format(
            I2C_ADDRESS
        )
    )
print("Waiting for RDY ({})...\n".format(RDY_PIN_NAME))

buf = bytearray(READ_LENGTH)
start = time.monotonic()
last_hex = None

while True:
    if rdy.value:
        try:
            while not i2c.try_lock():
                pass
            try:
                i2c.writeto_then_readfrom(I2C_ADDRESS, DATA_START_REG, buf)
                i2c.writeto(I2C_ADDRESS, END_WINDOW_REG)
            finally:
                i2c.unlock()
        except OSError as e:
            print("I2C error: {}".format(e))
            time.sleep(0.1)
            continue

        hex_str = " ".join("{:02X}".format(b) for b in buf)
        if hex_str != last_hex:
            elapsed = time.monotonic() - start
            print("t={:8.2f}s  {}".format(elapsed, hex_str))
            last_hex = hex_str
