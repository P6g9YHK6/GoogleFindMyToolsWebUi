import pytest

from webui.routers import tools

EID = bytes(range(20))


@pytest.mark.parametrize("text", [
    EID.hex(),
    " ".join(f"{b:02x}" for b in EID),
    "40" + EID.hex() + "05",          # service data with hashed flags
    "aafe41" + EID.hex(),             # with the 0xFEAA UUID, UTM frame
    "0x" + EID.hex().upper(),
])
def test_parse_eid_accepts_common_pastes(text):
    assert tools.parse_eid(text) == EID


@pytest.mark.parametrize("text", ["", "zz", "abc", "0102"])
def test_parse_eid_rejects_junk(text):
    with pytest.raises(ValueError):
        tools.parse_eid(text)


def test_lookup_shows_what_google_returns(client, monkeypatch):
    seen = []
    monkeypatch.setattr(tools, "get_scanned_device_info", lambda eid: seen.append(eid) or {
        "manufacturer": "Chipolo", "model": "ONE Point", "image_url": None,
        "disable_instructions_url": "https://example.invalid/off", "owner_info_instructions": [],
    })
    resp = client.post("/tools/eid-lookup", data={"eid": "40" + EID.hex()})
    assert seen == [EID]
    assert "Chipolo" in resp.text and "How to disable" in resp.text


def test_lookup_reports_unknown_eids(client, monkeypatch):
    monkeypatch.setattr(tools, "get_scanned_device_info", lambda eid: None)
    assert "doesn't know this EID" in client.post("/tools/eid-lookup", data={"eid": EID.hex()}).text


def test_tools_page_renders(client):
    assert "Identify a tracker" in client.get("/tools").text
