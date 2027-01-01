# Azoteq IQS572 trackpad -> USB HID mouse (CircuitPython, second Marble Pico)
#
# Takes the decoded Relative X/Y fields (confirmed against a real capture -
# see trackpad_listener.py for the decode notes) and feeds them straight to
# a USB HID mouse, so this Pico moves the system cursor while a finger
# slides across the pad.
#
# REQUIRES: the adafruit_hid library in CIRCUITPY/lib on THIS Pico (same
# library used for the Jornada keyboard project - copy it over from the
# Adafruit CircuitPython Library Bundle if it's not already there).
#
# HOW TO USE:
# 1. Make sure adafruit_hid is installed in lib on this board.
# 2. Save this as code.py on the SECOND Pico's CIRCUITPY drive (uses
#    GP4-7, same wiring as trackpad_listener.py, plus GP8-10 for the
#    LMB/RMB/MMB switches - each switch wired from its GPIO to GND).
# 3. Plug it into a PC/phone/tablet and slide a finger across the pad -
#    the cursor should move. Tune SENSITIVITY below if it feels too
#    slow/fast.

import board
import busio
import digitalio
import time
import usb_hid
from adafruit_hid.mouse import Mouse

I2C_ADDRESS = 0x74
END_WINDOW_REG = bytes([0xEE, 0xEE])
DATA_START_REG = bytes([0x00, 0x00])
READ_LENGTH = 44

RDY_PIN_NAME = "GP6"
NRST_PIN_NAME = "GP7"

LMB_PIN_NAME = "GP8"
RMB_PIN_NAME = "GP9"
MMB_PIN_NAME = "GP10"

SENSITIVITY = 1.0  # multiply raw relative deltas before sending to the host

rdy = digitalio.DigitalInOut(getattr(board, RDY_PIN_NAME))
rdy.direction = digitalio.Direction.INPUT

nrst = digitalio.DigitalInOut(getattr(board, NRST_PIN_NAME))
nrst.direction = digitalio.Direction.OUTPUT
nrst.value = True


def as_button(pin_name):
    io = digitalio.DigitalInOut(getattr(board, pin_name))
    io.direction = digitalio.Direction.INPUT
    io.pull = digitalio.Pull.UP
    return io


BUTTONS = (
    (as_button(LMB_PIN_NAME), Mouse.LEFT_BUTTON),
    (as_button(RMB_PIN_NAME), Mouse.RIGHT_BUTTON),
    (as_button(MMB_PIN_NAME), Mouse.MIDDLE_BUTTON),
)
button_pressed = [False, False, False]

i2c = busio.I2C(scl=board.GP5, sda=board.GP4, frequency=400000)
mouse = Mouse(usb_hid.devices)


def s16(hi, lo):
    v = (hi << 8) | lo
    return v - 0x10000 if v >= 0x8000 else v


def clamp_i8(v):
    if v > 127:
        return 127
    if v < -127:
        return -127
    return v


buf = bytearray(READ_LENGTH)

while True:
    for i, (pin, button_code) in enumerate(BUTTONS):
        pressed = not pin.value  # active low - switch pulls the pin to GND
        if pressed != button_pressed[i]:
            button_pressed[i] = pressed
            if pressed:
                mouse.press(button_code)
            else:
                mouse.release(button_code)

    if rdy.value:
        try:
            while not i2c.try_lock():
                pass
            try:
                i2c.writeto_then_readfrom(I2C_ADDRESS, DATA_START_REG, buf)
                i2c.writeto(I2C_ADDRESS, END_WINDOW_REG)
            finally:
                i2c.unlock()
        except OSError:
            time.sleep(0.1)
            continue

        rel_x = s16(buf[18], buf[19])
        rel_y = s16(buf[20], buf[21])

        if rel_x or rel_y:
            dx = clamp_i8(int(rel_x * SENSITIVITY))
            dy = clamp_i8(int(rel_y * SENSITIVITY))
            mouse.move(dx, dy)
