import hashlib

from FMDNCrypto.eid_generator import calculate_r, flags_xor_mask, hashed_flags
from webui import firmware_build


def test_mask_is_the_last_byte_of_sha256_of_r():
    eik = bytes(range(32))
    r = calculate_r(eik, 0)
    assert flags_xor_mask(eik, 0) == hashlib.sha256(r.to_bytes(20, "big")).digest()[-1]


def test_flags_round_trip_through_the_mask():
    mask = 0xA7
    encoded = hashed_flags(mask, battery_level=2, unwanted_tracking_mode=True)
    decoded = encoded ^ mask
    assert (decoded >> 1) & 0x03 == 2   # battery low
    assert decoded & 0x01 == 1          # unwanted tracking mode


def test_build_config_writes_the_mask_only_when_known(tmp_path):
    (tmp_path / "main").mkdir()
    firmware_build._write_build_config(tmp_path, "esp32c3", "aa" * 20, "Tag", 20, 9, True, 1, 0x5c)
    config = (tmp_path / "main" / "build_config.h").read_text()
    assert "#define GFMT_FLAGS_XOR_MASK 0x5c" in config
    assert "#define GFMT_BATTERY_LEVEL 1" in config

    firmware_build._write_build_config(tmp_path, "esp32c3", "aa" * 20, "Tag", 20, 9, True)
    assert "GFMT_FLAGS_XOR_MASK" not in (tmp_path / "main" / "build_config.h").read_text()
