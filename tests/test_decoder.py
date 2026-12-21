from ProtoDecoders import DeviceUpdate_pb2
from ProtoDecoders.decoder import get_canonic_ids, get_device_details, get_last_seen


def _phone_device(canonic_id: str, name: str, last_seen: int | None) -> DeviceUpdate_pb2.DeviceMetadata:
    device = DeviceUpdate_pb2.DeviceMetadata()
    device.identifierInformation.type = DeviceUpdate_pb2.IDENTIFIER_ANDROID
    device.identifierInformation.phoneInformation.canonicIds.canonicId.add(id=canonic_id)
    device.userDefinedDeviceName = name
    if last_seen is not None:
        device.hardwareInfo.lastSeenTime.seconds = last_seen
    return device


def _tag_device(canonic_id: str, name: str, recent_location_time: int | None = None) -> DeviceUpdate_pb2.DeviceMetadata:
    device = DeviceUpdate_pb2.DeviceMetadata()
    device.identifierInformation.type = DeviceUpdate_pb2.IDENTIFIER_SPOT
    device.identifierInformation.canonicIds.canonicId.add(id=canonic_id)
    device.userDefinedDeviceName = name
    if recent_location_time is not None:
        reports = device.information.locationInformation.reports.recentLocationAndNetworkLocations
        reports.recentLocationTimestamp.seconds = recent_location_time
    return device


def test_get_last_seen_returns_none_when_nothing_is_present():
    device = _tag_device("tag-1", "My Tag")
    assert get_last_seen(device) is None


def test_get_last_seen_returns_none_when_hardware_info_present_but_unset():
    device = DeviceUpdate_pb2.DeviceMetadata()
    device.hardwareInfo.model = "some-model"  # touches hardwareInfo without setting lastSeenTime
    assert get_last_seen(device) is None


def test_get_last_seen_uses_hardware_info_time_for_phones():
    device = _phone_device("phone-1", "My Phone", last_seen=1786118431)
    assert get_last_seen(device) == 1786118431


def test_get_last_seen_falls_back_to_recent_location_time_for_tags():
    # Spot/BLE tags have no hardware-status concept - the real Find My
    # Device web app shows "last seen" for them too, sourced from the most
    # recent location report's own timestamp instead.
    device = _tag_device("tag-1", "My Tag", recent_location_time=1786118431)
    assert get_last_seen(device) == 1786118431


def test_get_last_seen_prefers_hardware_info_time_when_both_are_present():
    device = _phone_device("phone-1", "My Phone", last_seen=1786118431)
    reports = device.information.locationInformation.reports.recentLocationAndNetworkLocations
    reports.recentLocationTimestamp.seconds = 1  # much older - should be ignored
    assert get_last_seen(device) == 1786118431


def test_get_canonic_ids_includes_last_seen_per_row():
    device_list = DeviceUpdate_pb2.DevicesList()
    device_list.deviceMetadata.append(_phone_device("phone-1", "My Phone", last_seen=1786118431))
    device_list.deviceMetadata.append(_tag_device("tag-1", "My Tag", recent_location_time=1786118000))

    result = get_canonic_ids(device_list)
    assert result == [
        ("My Phone", "phone-1", 1786118431),
        ("My Tag", "tag-1", 1786118000),
    ]


def test_get_device_details_extracts_phone_hardware_info():
    device = _phone_device("phone-1", "My Phone", last_seen=1786118431)
    device.hardwareInfo.manufacturer = "Xiaomi"
    device.hardwareInfo.model = "M2007J17G"
    device.hardwareInfo.carrier = "No carrier"
    device.hardwareInfo.codename = "gauguin"
    device.hardwareInfo.imei = "864025058184054"
    device.hardwareInfo.registrationTime.seconds = 1785964218
    device.imageInformation.imageUrl = "https://example.com/phone.png"

    device_list = DeviceUpdate_pb2.DevicesList()
    device_list.deviceMetadata.append(device)

    [detail] = get_device_details(device_list)
    assert detail["is_phone"] is True
    assert detail["manufacturer"] == "Xiaomi"
    assert detail["model"] == "M2007J17G"
    assert detail["carrier"] == "No carrier"
    assert detail["codename"] == "gauguin"
    assert detail["imei"] == "864025058184054"
    assert detail["registered_at"] == 1785964218
    assert detail["image_url"] == "https://example.com/phone.png"
    assert detail["device_type"] is None  # SpotDeviceType doesn't apply to phones
    assert detail["type_id"] is None


def test_get_device_details_extracts_spot_tag_registration_info():
    device = _tag_device("tag-1", "My Tag")
    reg = device.information.deviceRegistration
    reg.manufacturer = "Chipolo"
    reg.model = "Chipolo ONE Point"
    reg.deviceTypeInformation.deviceType = DeviceUpdate_pb2.DEVICE_TYPE_KEYS
    device.imageInformation.imageUrl = "https://example.com/tag.png"

    device_list = DeviceUpdate_pb2.DevicesList()
    device_list.deviceMetadata.append(device)

    [detail] = get_device_details(device_list)
    assert detail["is_phone"] is False
    assert detail["manufacturer"] == "Chipolo"
    assert detail["model"] == "Chipolo ONE Point"
    assert detail["device_type"] == "DEVICE_TYPE_KEYS"
    assert detail["type_id"] == DeviceUpdate_pb2.DEVICE_TYPE_KEYS
    assert detail["image_url"] == "https://example.com/tag.png"
    # Phone-only fields must not leak onto a tag
    assert detail["carrier"] is None
    assert detail["imei"] is None


def test_get_device_details_reads_lost_mode_key_rotation_and_shared_flags():
    device = _tag_device("tag-1", "My Tag")
    reg = device.information.deviceRegistration
    reg.lostModeInformation.lostModeEnabled = True
    reg.keyRotationInformation.keyRotationNeeded = True
    reg.isShared = True
    plain = _tag_device("tag-2", "Plain Tag")
    plain.information.deviceRegistration.manufacturer = "Chipolo"

    device_list = DeviceUpdate_pb2.DevicesList()
    device_list.deviceMetadata.extend([device, plain])

    flagged, unflagged = get_device_details(device_list)
    assert (flagged["lost_mode"], flagged["key_rotation_needed"], flagged["is_shared"]) == (True, True, True)
    assert (unflagged["lost_mode"], unflagged["key_rotation_needed"], unflagged["is_shared"]) == (False, False, False)


def test_get_device_details_survives_an_unrecognized_device_type():
    # Google occasionally rolls out new SpotDeviceType values before this
    # enum is updated to match (see decoder.py's comment) - one unrecognized
    # device shouldn't take down the whole device list.
    device = _tag_device("tag-1", "Mystery Tag")
    device.information.deviceRegistration.deviceTypeInformation.deviceType = 99

    device_list = DeviceUpdate_pb2.DevicesList()
    device_list.deviceMetadata.append(device)

    [detail] = get_device_details(device_list)
    assert detail["device_type"] == "DEVICE_TYPE_UNKNOWN_99"
    assert detail["type_id"] == 99


def test_get_device_details_type_id_zero_is_a_real_value_not_a_missing_one():
    # DEVICE_TYPE_UNKNOWN is enum value 0, a legitimate reading (an
    # untyped/unrecognized Spot device) rather than "no type at all" - the
    # phone case above is the actual "no type at all" (type_id is None
    # there, never 0).
    device = _tag_device("tag-1", "Untyped Tag")
    device.information.deviceRegistration.deviceTypeInformation.deviceType = DeviceUpdate_pb2.DEVICE_TYPE_UNKNOWN

    device_list = DeviceUpdate_pb2.DevicesList()
    device_list.deviceMetadata.append(device)

    [detail] = get_device_details(device_list)
    assert detail["device_type"] == "DEVICE_TYPE_UNKNOWN"
    assert detail["type_id"] == 0


def test_get_device_details_extracts_access_information():
    device = _tag_device("tag-1", "My Tag")
    device.information.accessInformation.add(
        email="me@example.com", hasAccess=True, isOwner=True, thisAccount=True,
    )
    device.information.accessInformation.add(
        email="family@example.com", hasAccess=True, isOwner=False, thisAccount=False,
    )

    device_list = DeviceUpdate_pb2.DevicesList()
    device_list.deviceMetadata.append(device)

    [detail] = get_device_details(device_list)
    assert detail["access"] == [
        {"email": "me@example.com", "has_access": True, "is_owner": True, "this_account": True},
        {"email": "family@example.com", "has_access": True, "is_owner": False, "this_account": False},
    ]


def test_get_device_details_normalizes_unset_scalar_fields_to_none():
    # proto3 can't tell "unset" apart from "" on a plain (non-optional)
    # string field - hardwareInfo.manufacturer etc. are untouched here, so
    # they're "" at the protobuf level and must come back as None, not "".
    device = _phone_device("phone-1", "My Phone", last_seen=None)
    device_list = DeviceUpdate_pb2.DevicesList()
    device_list.deviceMetadata.append(device)

    [detail] = get_device_details(device_list)
    assert detail["manufacturer"] is None
    assert detail["model"] is None
    assert detail["carrier"] is None
    assert detail["codename"] is None
    assert detail["imei"] is None
    assert detail["image_url"] is None
    assert detail["access"] == []


def test_get_canonic_ids_ignores_the_richer_fields_get_device_details_adds():
    device = _tag_device("tag-1", "My Tag")
    device.information.deviceRegistration.manufacturer = "Chipolo"
    device_list = DeviceUpdate_pb2.DevicesList()
    device_list.deviceMetadata.append(device)

    assert get_canonic_ids(device_list) == [("My Tag", "tag-1", None)]


def test_custom_message_formatter_handles_repeated_messages():
    # protobuf 7 removed FieldDescriptor.label, which this formatter used to
    # tell repeated fields apart; this broke the debug export's text dumps.
    from google.protobuf import text_format

    from ProtoDecoders import DeviceUpdate_pb2
    from ProtoDecoders.decoder import custom_message_formatter

    device_list = DeviceUpdate_pb2.DevicesList()
    device_list.deviceMetadata.add().userDefinedDeviceName = "Keys"
    device_list.deviceMetadata.add().userDefinedDeviceName = "Bag"

    text = text_format.MessageToString(device_list, message_formatter=custom_message_formatter)
    assert text.count("deviceMetadata {") == 2


def test_get_device_details_reads_parts_and_ringing_volume():
    device = _tag_device("buds-1", "Pixel Buds")
    reg = device.information.deviceRegistration
    reg.capabilities.ringingVolumeSupported = True
    reg.deviceTypeInformation.ringingVolume = DeviceUpdate_pb2.DeviceDescription.RingingVolume.HIGH
    for component, url in ((DeviceUpdate_pb2.DEVICE_COMPONENT_CASE, "https://case"),
                           (DeviceUpdate_pb2.DEVICE_COMPONENT_RIGHT, "https://right"),
                           (DeviceUpdate_pb2.DEVICE_COMPONENT_LEFT, "https://left")):
        part = reg.deviceTypeInformation.componentDetails.add()
        part.component = component
        part.detail.imageUrl = url
    plain = _tag_device("tag-2", "Plain Tag")
    plain.information.deviceRegistration.manufacturer = "Chipolo"

    device_list = DeviceUpdate_pb2.DevicesList()
    device_list.deviceMetadata.extend([device, plain])
    buds, tag = get_device_details(device_list)

    assert buds["ringing_volume"] == "HIGH" and buds["ringing_volume_supported"] is True
    assert [(p["component"], p["image_url"]) for p in buds["components"]] == [
        ("left", "https://left"), ("right", "https://right"), ("case", "https://case")]
    assert tag["components"] == [] and tag["ringing_volume"] is None


def _action(number: int) -> bytes:
    """One supportedActions entry: SupportedAction{type: ExecuteActionType
    with just field `number` set to an empty message}."""
    action_type = bytes([number << 3 | 2, 0]) if number < 16 else bytes([(number << 3 | 2) & 0x7F | 0x80, number >> 4, 0])
    entry = DeviceUpdate_pb2.SupportedAction(type=action_type)
    return entry.SerializeToString()


def _with_actions(device, *numbers):
    for n in numbers:
        device.supportedActions.append(_action(n))
    return device


def _details_of(device):
    device_list = DeviceUpdate_pb2.DevicesList()
    device_list.deviceMetadata.append(device)
    return get_device_details(device_list)[0]


def test_supported_actions_are_read_from_the_set_field_numbers():
    details = _details_of(_with_actions(_tag_device("tag-1", "Tag"), 30, 31, 32))
    assert details["supported_actions"] == [30, 31, 32]
    assert details["can_sound"] is True


def test_phone_ring_pair_counts_as_sound():
    details = _details_of(_with_actions(_phone_device("phone-1", "Phone", None), 1, 4, 5, 13))
    assert details["can_sound"] is True


def test_half_a_sound_pair_offers_no_sound():
    assert _details_of(_with_actions(_tag_device("tag-1", "Tag"), 30, 31))["can_sound"] is False
    assert _details_of(_with_actions(_phone_device("p", "Phone", None), 4, 5))["can_sound"] is False


def test_no_listed_actions_leaves_sound_unknown():
    details = _details_of(_tag_device("tag-1", "Tag"))
    assert details["supported_actions"] == []
    assert details["can_sound"] is None


def test_a_malformed_action_entry_is_skipped_not_the_device():
    device = _with_actions(_tag_device("tag-1", "Tag"), 31, 32)
    device.supportedActions.append(b"\xff\xff\xff")
    details = _details_of(device)
    assert details["canonic_id"] == "tag-1"
    assert details["supported_actions"] == [31, 32]


def _fast_pair_device(canonic_id: str, name: str) -> DeviceUpdate_pb2.DeviceMetadata:
    device = DeviceUpdate_pb2.DeviceMetadata()
    device.identifierInformation.type = DeviceUpdate_pb2.IDENTIFIER_FASTPAIR
    block = DeviceUpdate_pb2.FastPairIdentifier()
    block.canonicIds.canonicId.add(id=canonic_id)
    device.identifierInformation.fastPairInformation = block.SerializeToString()
    record = DeviceUpdate_pb2.FastPairRecord()
    reg = record.information.deviceRegistration
    reg.deviceTypeInformation.deviceType = DeviceUpdate_pb2.DEVICE_TYPE_EARBUDS
    reg.model = "Pixel Buds Pro"
    reg.manufacturer = "Google"
    device.fastPairInformation = record.SerializeToString()
    device.userDefinedDeviceName = name
    return device


def test_fast_pair_entry_becomes_a_row_with_its_metadata():
    details = _details_of(_fast_pair_device("fp-1", "Buds"))
    assert details["canonic_id"] == "fp-1"
    assert details["is_fast_pair"] is True
    assert details["device_type"] == "DEVICE_TYPE_EARBUDS"
    assert details["model"] == "Pixel Buds Pro" and details["manufacturer"] == "Google"


def test_fast_pair_entry_falls_back_to_the_regular_id_field():
    device = _fast_pair_device("ignored", "Buds")
    device.identifierInformation.fastPairInformation = b""
    device.identifierInformation.canonicIds.canonicId.add(id="fp-3")
    assert _details_of(device)["canonic_id"] == "fp-3"


def test_malformed_fast_pair_blocks_keep_the_list():
    device = _fast_pair_device("fp-1", "Buds")
    device.fastPairInformation = b"\xff\xff"
    device_list = DeviceUpdate_pb2.DevicesList()
    device_list.deviceMetadata.append(device)
    device_list.deviceMetadata.append(_tag_device("tag-1", "Tag"))
    details = get_device_details(device_list)
    assert [d["canonic_id"] for d in details] == ["fp-1", "tag-1"]
    assert details[0]["model"] is None


def test_a_canonic_id_listed_twice_gives_one_row():
    device_list = DeviceUpdate_pb2.DevicesList()
    device_list.deviceMetadata.append(_tag_device("same", "Tag"))
    device_list.deviceMetadata.append(_fast_pair_device("same", "Buds"))
    assert [d["name"] for d in get_device_details(device_list)] == ["Tag"]


def test_regular_trackers_are_not_fast_pair():
    assert _details_of(_tag_device("tag-1", "Tag"))["is_fast_pair"] is False


def test_named_devices_keep_their_name():
    details = _details_of(_tag_device("tag-1", "  Keys  "))
    assert details["name"] == "Keys" and details["name_is_fallback"] is False


def test_unnamed_tracker_takes_its_model_then_its_type():
    device = _tag_device("tag-1", "")
    reg = device.information.deviceRegistration
    reg.deviceTypeInformation.deviceType = DeviceUpdate_pb2.DEVICE_TYPE_REMOTE_CONTROL
    details = _details_of(device)
    assert details["name"] == "Remote control" and details["name_is_fallback"] is True
    reg.model = "Chipolo ONE"
    assert _details_of(device)["name"] == "Chipolo ONE"


def test_unnamed_fast_pair_entry_is_named_by_its_record():
    assert _details_of(_fast_pair_device("fp-1", ""))["name"] == "Pixel Buds Pro"


def test_unnamed_phone_goes_by_its_maker_not_its_model_code():
    device = _phone_device("phone-1", "", None)
    device.hardwareInfo.model = "M2007J17G"
    assert _details_of(device)["name"] == "Phone"
    device.hardwareInfo.manufacturer = "Xiaomi"
    assert _details_of(device)["name"] == "Xiaomi phone"


def test_unnamed_device_of_unknown_type_is_a_tracker():
    device = _tag_device("tag-1", "")
    device.information.deviceRegistration.deviceTypeInformation.deviceType = 999
    assert _details_of(device)["name"] == "Tracker"
