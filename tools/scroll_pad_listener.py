# Scroll pad frequency listener (CircuitPython, second Ground Studio Marble Pico)
#
# WHAT WE'VE LEARNED SO FAR:
# GP0 and GP3 toggle together (same signal) at a steady ~50Hz even with no
# touch at all, and it still responds through a 1.5mm plastic spacer - that
# rules out a resistive (contact-pressure) strip. This fits a self-oscillating
# capacitive sensor instead: touch/proximity changes capacitance, which shifts
# the oscillator's FREQUENCY. The oscillator never turns off - position (or
# touch presence) shows up as the signal speeding up or slowing down, not as
# on/off.
#
# WHAT THIS SCRIPT DOES:
# Measures the live frequency of GP0's oscillation (averaged over a small
# rolling window to smooth out jitter from the print statements themselves)
# and prints it continuously, a few times a second - not on every single
# edge. Watch the number while you slide your finger across the pad: if it
# climbs or drops with finger position, that's your position signal.
# GP1 and GP2 have been silent so far; this still flags immediately if either
# of them ever moves, in case that shows up under a different test.
#
# HOW TO USE:
# 1. Save this as code.py on the SECOND Pico's CIRCUITPY drive.
# 2. Open its serial console.
# 3. Watch the idle frequency for a couple seconds with your hand away.
# 4. Then slowly slide a finger from one end of the pad to the other and
#    watch whether/how the frequency number changes.

import board
import digitalio
import time

# ---- EDIT THESE if you wired the pad to different GPIOs ----
OSC_PIN_NAME = "GP0"        # the toggling signal (GP0/GP3 are the same net)
WATCH_PIN_NAMES = ["GP1", "GP2"]   # pins that have been silent so far
# ------------------------------------------------------------------

EDGE_WINDOW = 10   # how many edges to average the frequency over

osc_io = digitalio.DigitalInOut(getattr(board, OSC_PIN_NAME))
osc_io.direction = digitalio.Direction.INPUT
osc_io.pull = None

watch_ios = []
for name in WATCH_PIN_NAMES:
    io = digitalio.DigitalInOut(getattr(board, name))
    io.direction = digitalio.Direction.INPUT
    io.pull = None
    watch_ios.append(io)

print("Scroll pad frequency listener starting...")
print("Measuring oscillation on {}, watching {} for any change.".format(
    OSC_PIN_NAME, WATCH_PIN_NAMES
))
print("Keep your hand away for a couple seconds first to see the idle rate.\n")

edge_times = []
prev_osc = osc_io.value
prev_watch = tuple(io.value for io in watch_ios)
last_print = time.monotonic()

while True:
    now = time.monotonic()
    cur_osc = osc_io.value

    if cur_osc and not prev_osc:
        edge_times.append(now)
        if len(edge_times) > EDGE_WINDOW + 1:
            edge_times.pop(0)
        if len(edge_times) >= 2 and (now - last_print) > 0.15:
            periods = [edge_times[i + 1] - edge_times[i] for i in range(len(edge_times) - 1)]
            avg_period = sum(periods) / len(periods)
            freq = (1.0 / avg_period) if avg_period > 0 else 0
            print("{} freq ~{:7.2f} Hz   (avg period {:6.2f} ms over {} edges)".format(
                OSC_PIN_NAME, freq, avg_period * 1000, len(periods)
            ))
            last_print = now
    prev_osc = cur_osc

    cur_watch = tuple(io.value for io in watch_ios)
    if cur_watch != prev_watch:
        print("  *** {} changed: {} -> {} ***".format(WATCH_PIN_NAMES, prev_watch, cur_watch))
        prev_watch = cur_watch
