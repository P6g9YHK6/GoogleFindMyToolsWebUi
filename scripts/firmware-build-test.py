#!/usr/bin/env python3
"""Builds the ESP32 firmware through the same code as the Firmware page, for
both boards, with and without the Apple key, and checks the merged images.
The first build downloads ESP-IDF (about 2.5 GB). Runs inside the image:

    docker run --rm -v "$PWD/scripts:/checks:ro" gfmt:smoke python3 /checks/firmware-build-test.py
"""

import asyncio
import functools
import pathlib
import sys

sys.path.insert(0, "/app")
from webui import firmware_build, firmware_store  # noqa: E402

EID = "0123456789abcdef0123456789abcdef01234567"
APPLE_KEY = "a1" * 28
# Where each chip's ROM looks for the bootloader, and its ID in the image header
CHIPS = {"esp32": (0x1000, 0), "esp32c3": (0x0, 5)}


def check_image(board, image, apple):
    bootloader, chip_id = CHIPS[board]
    app = 0x10000
    for name, offset in (("bootloader", bootloader), ("app", app)):
        assert image[offset] == 0xE9, f"no {name} at {offset:#x}"
        assert int.from_bytes(image[offset + 12:offset + 14], "little") == chip_id, f"the {name} is for another chip"
    assert image[0x8000:0x8002] == b"\xaa\x50", "no partition table at 0x8000"
    assert EID.encode() in image[app:], "the advertisement key isn't in the app"
    assert (APPLE_KEY.encode() in image[app:]) == apple, "the Apple key is wrong"
    assert len(image) <= 2 * 1024 * 1024, f"{len(image)} bytes don't fit in 2 MB"


async def main():
    failed = 0
    for board in CHIPS:
        for apple in (False, True):
            name = f"{board}{' with an Apple key' if apple else ''}"
            firmware_store.apple_adv_key_for = functools.partial(lambda key, eid: key, APPLE_KEY if apple else None)
            firmware_store.flags_mask_for = functools.partial(lambda mask, eid: mask, 0x5A if apple else None)
            await firmware_build._run_build(board, EID, "CI Tracker")
            state = firmware_build.get_state()
            try:
                assert state["phase"] == "done", state["message"]
                assert state["built_chip"] == board, state["built_chip"]
                image = pathlib.Path(state["artifact_path"]).read_bytes()
                check_image(board, image, apple)
                print(f"ok   {name}: {len(image)} bytes", flush=True)
            except AssertionError as e:
                failed += 1
                print(f"FAIL {name}: {e}", flush=True)
    sys.exit(1 if failed else 0)


asyncio.run(main())
