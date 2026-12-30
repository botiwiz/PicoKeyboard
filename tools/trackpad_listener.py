# Azoteq IQS572 trackpad decoded listener (CircuitPython, second Marble Pico)
#
# This replaces the raw hex dump with decoded fields, based on what a real
# capture showed (see conversation / commit history for the raw samples).
# Layout confirmed by watching values track actual finger motion:
#   offset 11      - gesture/event flags (raw, meaning of each bit not
#                    confirmed - 0xFF means "no finger down")
#   offset 15      - status byte (0x80 while touching, 0x82 for one frame
#                    right as a touch starts)
#   offset 17      - number of fingers down
#   offset 18-19   - Relative X, signed 16-bit (instantaneous motion delta)
#   offset 20-21   - Relative Y, signed 16-bit
#   offset 22-28   - finger 1: AbsX(u16), AbsY(u16), Strength(u16), Area(u8)
#   offset 29-35   - finger 2: same 7-byte layout, FF FF FF FF 00 00 00
#                    when no second finger is down
#   offset 36-42   - finger 3: same layout again
#
# Absolute X/Y are the actual coordinate on the pad - these climb/fall
# smoothly as you slide a finger across it. Relative X/Y are small values
# that spike during motion and sit near zero when the finger is still.
#
# WHAT TO TRY:
# - Touch and hold still in one spot: AbsX/AbsY should stay constant,
#   RelX/RelY should hover near 0.
# - Slide slowly in a straight line: AbsX or AbsY should climb/fall
#   smoothly, matching the direction you moved.
# - Lift off: NumFingers should drop to 0 and the Abs/Rel fields should
#   stop updating (go to their "no touch" sentinel).
# - Two fingers: NumFingers should read 2 and the "finger 2" line should
#   start showing real numbers instead of blanks.
#
# HOW TO USE:
# 1. Save this as code.py on the SECOND Pico's CIRCUITPY drive (uses
#    GP4-7, separate from the scroll strip's GP0-3 on the same board).
# 2. Open its serial console and watch.

import board
import busio
import digitalio
import time

I2C_ADDRESS = 0x74
END_WINDOW_REG = bytes([0xEE, 0xEE])
DATA_START_REG = bytes([0x00, 0x00])
READ_LENGTH = 44

RDY_PIN_NAME = "GP6"
NRST_PIN_NAME = "GP7"

rdy = digitalio.DigitalInOut(getattr(board, RDY_PIN_NAME))
rdy.direction = digitalio.Direction.INPUT

nrst = digitalio.DigitalInOut(getattr(board, NRST_PIN_NAME))
nrst.direction = digitalio.Direction.OUTPUT
nrst.value = True

i2c = busio.I2C(scl=board.GP5, sda=board.GP4, frequency=400000)

while not i2c.try_lock():
    pass
try:
    found = i2c.scan()
finally:
    i2c.unlock()

print("Trackpad decoded listener starting...")
print("I2C scan found: {}".format(["0x{:02X}".format(a) for a in found]))
if I2C_ADDRESS not in found:
    print(
        "WARNING: expected address 0x{:02X} not found - check wiring "
        "(SDA=GP4, SCL=GP5, VDD=3V3, GND=GND) before trusting anything below.".format(
            I2C_ADDRESS
        )
    )
print("Waiting for RDY ({})...\n".format(RDY_PIN_NAME))


def u16(hi, lo):
    return (hi << 8) | lo


def s16(hi, lo):
    v = u16(hi, lo)
    return v - 0x10000 if v >= 0x8000 else v


def decode_finger(buf, offset):
    abs_x = u16(buf[offset], buf[offset + 1])
    abs_y = u16(buf[offset + 2], buf[offset + 3])
    strength = u16(buf[offset + 4], buf[offset + 5])
    area = buf[offset + 6]
    return abs_x, abs_y, strength, area


buf = bytearray(READ_LENGTH)
last_printed = None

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

        gesture0 = buf[11]
        status = buf[15]
        num_fingers = buf[17]
        rel_x = s16(buf[18], buf[19])
        rel_y = s16(buf[20], buf[21])
        f1 = decode_finger(buf, 22)
        f2 = decode_finger(buf, 29)

        line = (
            "fingers={}  status=0x{:02X}  gesture0=0x{:02X}  "
            "relX={:5d} relY={:5d}  "
            "f1(absX={:5d} absY={:5d} strength={:5d} area={:3d})  "
            "f2(absX={:5d} absY={:5d})".format(
                num_fingers, status, gesture0, rel_x, rel_y,
                f1[0], f1[1], f1[2], f1[3],
                f2[0], f2[1],
            )
        )
        if line != last_printed:
            print(line)
            last_printed = line
