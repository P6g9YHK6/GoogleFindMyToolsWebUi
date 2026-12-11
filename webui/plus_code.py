"""Open Location Code ("plus code") for a fix - the 10-digit form Google
Maps shows (e.g. "849VCWC8+R9", about 14 m x 14 m), offered in each fix's
Map menu on the Devices page as a copy-to-clipboard entry. Encoding only,
straight from the published spec: https://github.com/google/open-location-code"""

_ALPHABET = "23456789CFGHJMPQRVWX"
_BASE = 20
_PAIR_RESOLUTIONS = (20.0, 1.0, 0.05, 0.0025, 0.000125)


def encode(latitude: float, longitude: float) -> str:
    lat = min(max(latitude, -90.0), 90.0)
    if lat == 90.0:
        lat -= _PAIR_RESOLUTIONS[-1] / 2  # the north pole folds into the last row
    lng = (longitude + 180.0) % 360.0 - 180.0
    lat += 90.0
    lng += 180.0

    code = ""
    for resolution in _PAIR_RESOLUTIONS:
        lat_digit = int(lat // resolution)
        lng_digit = int(lng // resolution)
        lat -= lat_digit * resolution
        lng -= lng_digit * resolution
        code += _ALPHABET[min(lat_digit, _BASE - 1)] + _ALPHABET[min(lng_digit, _BASE - 1)]
    return code[:8] + "+" + code[8:]
