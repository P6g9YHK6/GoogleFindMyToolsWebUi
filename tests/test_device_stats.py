from tests.conftest import FAKE_CANONIC_ID
from webui import device_stats


def test_counts_locates_and_report_kinds(client):
    device_stats.record_result("dev-1", [
        {"status": "LAST_KNOWN", "is_own_report": True},
        {"status": "CROWDSOURCED", "is_own_report": False},
        {"status": "PHONE", "is_own_report": True},
    ])
    device_stats.record_result("dev-1", [])
    device_stats.record_failure("dev-1")
    stats = device_stats.get("dev-1")
    assert (stats["locates"], stats["empty"], stats["failed"]) == (3, 1, 1)
    assert (stats["own"], stats["crowdsourced"], stats["phone"]) == (1, 1, 1)


def test_reset_button_clears_the_counters(client):
    device_stats.record_result(FAKE_CANONIC_ID, [{"status": "LAST_KNOWN", "is_own_report": True}])
    page = client.get("/devices/table").text
    assert "Reset counters" in page
    client.post(f"/devices/{FAKE_CANONIC_ID}/stats/reset")
    assert device_stats.get(FAKE_CANONIC_ID) is None
    assert "Reset counters" not in client.get("/devices/table").text
