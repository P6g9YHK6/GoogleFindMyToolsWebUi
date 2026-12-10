import pytest

from webui.plus_code import encode


@pytest.mark.parametrize("lat,lng,code", [
    (47.365590, 8.524997, "8FVC9G8F+6X"),
    (-41.2730, 174.7859, "4VCPPQGP+Q9"),
])
def test_encode_matches_the_reference(lat, lng, code):
    assert encode(lat, lng) == code


def test_map_menu_offers_the_plus_code(client, tmp_path):
    from tests.conftest import FAKE_CANONIC_ID
    from webui import device_location_store
    device_location_store.set_last_location(FAKE_CANONIC_ID, [
        {"latitude": 47.365590, "longitude": 8.524997, "time": 100, "map_links": {"OSM": "https://x"}},
    ], 100)
    assert 'data-copy="8FVC9G8F+6X"' in client.get("/devices/table").text
