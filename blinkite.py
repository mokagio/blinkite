#!/usr/bin/env python3

import os
import sys
import time
import threading
import requests
from blinkt import set_pixel, show, set_brightness, clear

BUILDKITE_TOKEN = os.environ.get("BUILDKITE_TOKEN")
if not BUILDKITE_TOKEN:
    print("BUILDKITE_TOKEN not set")
    sys.exit(1)

BUILDKITE_USER = os.environ.get("BUILDKITE_USER")
if not BUILDKITE_USER:
    print("BUILDKITE_USER not set")
    sys.exit(1)

# # -- QUICK HARDWARE TEST --
# # If you don't even see this, blinkt is broken
# set_brightness(0.1)
# clear()
# set_pixel(0, 0, 0, 255)  # blue
# set_pixel(1, 255, 0, 0)  # red
# set_pixel(2, 0, 255, 0)  # green
# show()
# print("Test LEDs set. You should see blue, red, green.")
# print("Press enter to continue to API test...")
# input()

API_URL = "https://api.buildkite.com/v2/builds"
HEADERS = {"Authorization": f"Bearer {BUILDKITE_TOKEN}"}
POLL_INTERVAL = 30
BRIGHTNESS = 0.075

STATUS_LED = 0
BUILD_LEDS = range(1, 8)

# See https://htmlcolorcodes.com/colors/ for inspiration
GREEN       = (0, 255, 0)
DIM_GREEN   = (0, 100, 0)
RED         = (255, 0, 0)
# Yellow and orange shades may appear as white-ish when the brightness is < 0.1.
# The orange below is called "red orange" and is one that sands out enough.
ORANGE      = (255, 68, 51)
PURPLE      = (150, 0, 255)
DIM_PURPLE  = (60, 0, 100)
GRAY        = (80, 80, 80)
BLUE        = (0, 0, 255)
OFF         = (0, 0, 0)
RASPBERRY_PI = (200, 0, 80)

COLORS = {
    "passed":    GREEN,
    "failed":    RED,
    "running":   ORANGE,
    "scheduled": ORANGE,
    "canceling": PURPLE,
    "canceled":  DIM_PURPLE,
    "blocked":   DIM_GREEN,
    "not_run":   GRAY,
}
DEFAULT_COLOR = RASPBERRY_PI
WAVE_COLOR = BLUE


blink_stop = threading.Event()


def status_blink():
    on = True
    while not blink_stop.is_set():
        r, g, b = BLUE if on else OFF
        set_pixel(STATUS_LED, r, g, b)
        show()
        on = not on
        blink_stop.wait(0.3)


def set_status_idle():
    set_pixel(STATUS_LED, *BLUE)


def fetch_builds():
    blink_stop.clear()
    blink_thread = threading.Thread(target=status_blink, daemon=True)
    blink_thread.start()

    try:
        url = f"{API_URL}"
        print(f"\nFetching: {url}")
        resp = requests.get(
            API_URL,
            headers=HEADERS,
            params={"per_page": 7, "creator": BUILDKITE_USER, "sort": "created_at"},
            timeout=15,
        )
        print(f"Status: {resp.status_code}")
        resp.raise_for_status()
        builds = resp.json()

        print(f"Got {len(builds)} builds:")
        for i, b in enumerate(builds):
            print(f"  [{i}] {b.get('state'):<12} {b.get('pipeline', {}).get('slug', '?'):<30} {b.get('web_url', '?')}")

    except Exception as e:
        print(f"Error fetching builds: {e}")
        builds = []
    finally:
        blink_stop.set()
        blink_thread.join()

    return builds


def update_leds(builds):
    set_status_idle()

    for i, led in enumerate(BUILD_LEDS):
        # Wave effect while setting the light
        set_pixel(led, *WAVE_COLOR)
        show()
        time.sleep(0.04)

        # Set actual color
        if i < len(builds):
            state = builds[i].get("state", "unknown")
            r, g, b = COLORS.get(state, DEFAULT_COLOR)
        else:
            r, g, b = OFF

        set_pixel(led, r, g, b)
        show()

    # Reverse wave effect
    for led in reversed(BUILD_LEDS):
        current = (
            COLORS.get(builds[led - 1].get("state", "unknown"), DEFAULT_COLOR)
            if (led - 1) < len(builds)
            else OFF
        )
        set_pixel(led, *WAVE_COLOR)
        show()
        time.sleep(0.04)
        set_pixel(led, *current)
        show()

    print("LEDs updated")


def main():
    set_brightness(BRIGHTNESS)
    clear()
    show()

    print("Buildkite LED monitor started")

    try:
        while True:
            builds = fetch_builds()
            update_leds(builds)
            print(f"Next poll in {POLL_INTERVAL}s...")
            time.sleep(POLL_INTERVAL)
    except KeyboardInterrupt:
        clear()
        show()
        print("\nStopped")


if __name__ == "__main__":
    main()
