from webui.forwarders.presets import BUILTIN_VARIABLES, variable_groups


def _names(groups):
    return [name for _, _, rows in groups for name, _, _ in rows]


def test_every_variable_is_in_exactly_one_group():
    names = _names(variable_groups(None))
    assert sorted(names) == sorted(name for name, _ in BUILTIN_VARIABLES)


def test_phone_group_only_for_phones_or_unknown_devices():
    keys = lambda meta: [key for key, _, _ in variable_groups(meta)]  # noqa: E731
    assert "phone" not in keys({"type": "Keys"})
    assert "phone" in keys({"type": "Phone"})
    assert "phone" in keys(None)


def test_label_variables_join_the_device_group():
    groups = dict((key, rows) for key, _, rows in variable_groups({"type": "Phone", "carrier": "Swisscom"}))
    assert ("label_carrier", "Carrier") in [(name, label) for name, label, _ in groups["device"]]


def test_endpoint_block_renders_the_list(client):
    from tests.conftest import FAKE_CANONIC_ID
    page = client.get(f"/settings/devices/{FAKE_CANONIC_ID}/endpoints/blank").text
    assert 'class="var-filter"' in page
    for name, _ in BUILTIN_VARIABLES:
        if name not in ("battery_pct", "wifi_ssid", "sim_name"):
            assert f'data-var="{name}"' in page
