#
#  GoogleFindMyTools - A set of tools to interact with the Google Find My API
#  Copyright © 2024 Leon Böttger. All rights reserved.
#

import binascii
import datetime
import subprocess

import pytz
from google.protobuf import text_format

from example_data_provider import get_example_data
from ProtoDecoders import DeviceUpdate_pb2, LocationReportsUpload_pb2


# Custom message formatter to print the Protobuf byte fields as hex strings
def custom_message_formatter(message, indent, as_one_line):
    lines = []
    indent = f"{indent}"
    indent = indent.removeprefix("0")

    for field, value in message.ListFields():
        if field.type == field.TYPE_BYTES:
            hex_value = binascii.hexlify(value).decode('utf-8')
            lines.append(f"{indent}{field.name}: \"{hex_value}\"")
        elif field.type == field.TYPE_MESSAGE:
            if field.is_repeated:
                for sub_message in value:
                    if field.message_type.name == "Time":
                        # Convert Unix time to human-readable format
                        unix_time = sub_message.seconds
                        local_time = datetime.datetime.fromtimestamp(unix_time, pytz.timezone('Europe/Berlin'))
                        lines.append(f"{indent}{field.name} {{\n{indent}  {local_time}\n{indent}}}")
                    else:
                        nested_message = custom_message_formatter(sub_message, f"{indent}  ", as_one_line)
                        lines.append(f"{indent}{field.name} {{\n{nested_message}\n{indent}}}")
            else:
                if field.message_type.name == "Time":
                    # Convert Unix time to human-readable format
                    unix_time = value.seconds
                    local_time = datetime.datetime.fromtimestamp(unix_time, pytz.timezone('Europe/Berlin'))
                    lines.append(f"{indent}{field.name} {{\n{indent}  {local_time}\n{indent}}}")
                else:
                    nested_message = custom_message_formatter(value, f"{indent}  ", as_one_line)
                    lines.append(f"{indent}{field.name} {{\n{nested_message}\n{indent}}}")
        else:
            lines.append(f"{indent}{field.name}: {value}")
    return "\n".join(lines)


def parse_location_report_upload_protobuf(hex_string):
    location_reports = LocationReportsUpload_pb2.LocationReportsUpload()
    location_reports.ParseFromString(bytes.fromhex(hex_string))
    return location_reports


def parse_device_update_protobuf(hex_string):
    device_update = DeviceUpdate_pb2.DeviceUpdate()
    device_update.ParseFromString(bytes.fromhex(hex_string))
    return device_update


def parse_device_list_protobuf(hex_string):
    device_list = DeviceUpdate_pb2.DevicesList()
    device_list.ParseFromString(bytes.fromhex(hex_string))
    return device_list


def get_last_seen(device) -> int | None:
    """Unix timestamp of when this device was last seen, matching what the
    real Find My Device web app shows for both device types, from whichever
    of two different underlying sources actually applies:
    - Phones: hardwareInfo.lastSeenTime (reverse engineered from a live
      account capture, cross-checked against the real web app's own data
      for the same device at the same moment - see DeviceHardwareInfo in
      DeviceUpdate.proto for the caveats). Spot/BLE tags never have this.
    - Spot/BLE tags (and phones too, as a fallback): the most recent
      location report's own timestamp - there's no hardware-status concept
      for a tag, so the web app uses "last reported a location" instead.
    None if neither is present.
    """
    if device.HasField("hardwareInfo") and device.hardwareInfo.HasField("lastSeenTime"):
        return device.hardwareInfo.lastSeenTime.seconds
    recent = device.information.locationInformation.reports.recentLocationAndNetworkLocations
    if recent.HasField("recentLocationTimestamp"):
        return recent.recentLocationTimestamp.seconds
    return None


_COMPONENT_NAMES = {
    DeviceUpdate_pb2.DEVICE_COMPONENT_LEFT: "left",
    DeviceUpdate_pb2.DEVICE_COMPONENT_RIGHT: "right",
    DeviceUpdate_pb2.DEVICE_COMPONENT_CASE: "case",
}


_COMPONENT_ORDER = [DeviceUpdate_pb2.DEVICE_COMPONENT_LEFT, DeviceUpdate_pb2.DEVICE_COMPONENT_RIGHT,
                    DeviceUpdate_pb2.DEVICE_COMPONENT_CASE]


def _components(type_info) -> list[dict]:
    """The separately ringable parts of a multi-part device (earbuds: left,
    right, case), each with Google's photo of it. Empty for a one-piece
    tracker."""
    parts = {}
    for detail in type_info.componentDetails:
        if detail.component in _COMPONENT_NAMES:
            parts[detail.component] = detail.detail.imageUrl or None
    for info in type_info.deviceComponentsInformation:
        if info.deviceComponent in _COMPONENT_NAMES and not parts.get(info.deviceComponent):
            parts[info.deviceComponent] = info.imageUrl or None
    return [{"component": _COMPONENT_NAMES[c], "component_id": int(c), "image_url": url}
            for c, url in sorted(parts.items(), key=lambda item: _COMPONENT_ORDER.index(item[0]))]


def _field_numbers(data: bytes) -> set[int]:
    """Field numbers present in a serialized message, read straight off the
    wire: an ExecuteActionType names its action by which field is set, and
    most phone action numbers have no field in our schema to test for."""
    numbers: set[int] = set()
    pos = 0

    def varint() -> int:
        nonlocal pos
        shift = value = 0
        while True:
            if pos >= len(data) or shift > 63:
                raise ValueError("truncated varint")
            byte = data[pos]
            pos += 1
            value |= (byte & 0x7F) << shift
            if not byte & 0x80:
                return value
            shift += 7

    while pos < len(data):
        tag = varint()
        number, wire_type = tag >> 3, tag & 7
        if wire_type == 0:
            varint()
        elif wire_type == 1:
            pos += 8
        elif wire_type == 2:
            length = varint()  # not `pos += varint()`: that reads pos before varint() moves it
            pos += length
        elif wire_type == 5:
            pos += 4
        else:
            raise ValueError(f"unsupported wire type {wire_type}")
        if pos > len(data):
            raise ValueError("truncated field")
        numbers.add(number)
    return numbers


def supported_actions(device) -> frozenset[int]:
    """The action numbers Google lists for this device. An entry that
    doesn't parse is skipped, never the device."""
    actions: set[int] = set()
    for raw in device.supportedActions:
        try:
            entry = DeviceUpdate_pb2.SupportedAction()
            entry.ParseFromString(raw)
            actions |= _field_numbers(entry.type)
        except Exception:  # noqa: BLE001 - a malformed entry must not break the list
            continue
    return frozenset(actions)


# A sound needs a start and a stop of the same kind: the phone pair (1 ring,
# 5 stop ring) or the tracker pair (31 play, 32 stop). Half a pair would
# start a sound nothing here can stop, so it counts as no sound at all.
PHONE_SOUND_PAIR = frozenset({1, 5})
TRACKER_SOUND_PAIR = frozenset({31, 32})


def can_play_sound(actions: frozenset[int]) -> bool | None:
    """True with a complete sound pair, False without one, None when Google
    listed no actions at all (older answers, other device kinds): unknown,
    so the UI keeps offering sound as it always did."""
    if not actions:
        return None
    return PHONE_SOUND_PAIR <= actions or TRACKER_SOUND_PAIR <= actions


def _fast_pair_canonic_ids(device) -> list:
    """Canonic ids of a Fast Pair entry, which keeps them in its own block
    (identifier field 5) instead of field 3. Empty when the block is
    missing or doesn't parse."""
    raw = device.identifierInformation.fastPairInformation
    if not raw:
        return []
    try:
        block = DeviceUpdate_pb2.FastPairIdentifier()
        block.ParseFromString(raw)
    except Exception:  # noqa: BLE001 - a malformed block must not break the list
        return []
    return list(block.canonicIds.canonicId)


def _fast_pair_registration(device):
    """The registration inside a Fast Pair entry's own record (metadata
    field 10): device type, model, parts. None when absent or unreadable.
    It also carries key material; callers here only read metadata."""
    raw = device.fastPairInformation
    if not raw:
        return None
    try:
        record = DeviceUpdate_pb2.FastPairRecord()
        record.ParseFromString(raw)
    except Exception:  # noqa: BLE001 - a malformed record must not break the list
        return None
    if record.information.HasField("deviceRegistration"):
        return record.information.deviceRegistration
    return None


def fallback_name(is_phone: bool, manufacturer: str | None, model: str | None, device_type: str | None) -> str:
    """A name for a device Google lists without one: a tracker's model, else
    its type ("Earbuds"), else what it is. A phone's model is a code
    (M2007J17G), so a phone goes by its maker instead."""
    if is_phone:
        return f"{manufacturer} phone" if manufacturer else "Phone"
    if model:
        return model
    if device_type and not device_type.startswith("DEVICE_TYPE_UNKNOWN"):
        return device_type.removeprefix("DEVICE_TYPE_").replace("_", " ").capitalize()
    return "Tracker"


def get_device_details(device_list) -> list[dict]:
    """Every field the Devices page wants to show, per canonic id - a richer
    view than get_canonic_ids' plain (name, canonic_id, last_seen) tuples,
    for the one caller (webui/routers/devices.py) that actually wants the
    rest of what Google's response carries (device category/photo,
    manufacturer/model, phone hardware, sharing info). See DeviceMetadata in
    DeviceUpdate.proto for where each of these lives.

    Scalar string fields (manufacturer, model, carrier, codename, imei) are
    "" rather than absent when unset - proto3 doesn't distinguish the two
    without an explicit `optional` in the schema - so each is normalized to
    None here rather than carrying an empty string through to the UI."""
    result = []
    seen_ids: set[str] = set()
    for device in device_list.deviceMetadata:
        is_phone = device.identifierInformation.type == DeviceUpdate_pb2.IDENTIFIER_ANDROID
        # Earbuds and other Fast Pair accessories: listed with their own id
        # block and registration record, and no keys in the list.
        is_fast_pair = device.identifierInformation.type == DeviceUpdate_pb2.IDENTIFIER_FASTPAIR
        android_id = None
        if is_phone:
            canonic_ids = device.identifierInformation.phoneInformation.canonicIds.canonicId
            # What phone actions (NovaApi/ExecuteAction/LocatePhone) address
            # the phone by - 0 means Google didn't send one.
            android_id = device.identifierInformation.phoneInformation.androidId or None
        else:
            canonic_ids = device.identifierInformation.canonicIds.canonicId
            if is_fast_pair:
                canonic_ids = _fast_pair_canonic_ids(device) or canonic_ids
        device_name = device.userDefinedDeviceName.strip()
        last_seen = get_last_seen(device)
        image_url = device.imageInformation.imageUrl if device.HasField("imageInformation") else None

        manufacturer = model = carrier = codename = imei = device_type = None
        lost_mode = key_rotation_needed = is_shared = False
        ringing_volume = None
        ringing_volume_supported = False
        components: list[dict] = []
        type_id = None
        registered_at = None
        if is_phone and device.HasField("hardwareInfo"):
            hw = device.hardwareInfo
            manufacturer = hw.manufacturer or None
            model = hw.model or None
            carrier = hw.carrier or None
            codename = hw.codename or None
            imei = hw.imei or None
            if hw.HasField("registrationTime"):
                registered_at = hw.registrationTime.seconds
        elif device.information.HasField("deviceRegistration") or (
                is_fast_pair and _fast_pair_registration(device) is not None):
            reg = (device.information.deviceRegistration if device.information.HasField("deviceRegistration")
                   else _fast_pair_registration(device))
            lost_mode = reg.lostModeInformation.lostModeEnabled
            key_rotation_needed = reg.keyRotationInformation.keyRotationNeeded
            is_shared = reg.isShared
            ringing_volume_supported = reg.capabilities.ringingVolumeSupported
            type_info = reg.deviceTypeInformation
            # proto3 can't tell "factory default" (0) from "not sent", so a
            # volume is only reported for a tracker that says it has one.
            if ringing_volume_supported or type_info.ringingVolume:
                ringing_volume = DeviceUpdate_pb2.DeviceDescription.RingingVolume.Name(type_info.ringingVolume)
            components = _components(type_info)
            manufacturer = reg.manufacturer or None
            model = reg.model or None
            if reg.HasField("deviceTypeInformation"):
                type_value = reg.deviceTypeInformation.deviceType
                type_id = type_value
                try:
                    device_type = DeviceUpdate_pb2.SpotDeviceType.Name(type_value)
                except ValueError:
                    # Google occasionally rolls out new device type values
                    # (e.g. new supported product categories) before this
                    # enum is updated to match - fall back to the raw number
                    # instead of taking down the whole device list over one
                    # unrecognized device.
                    device_type = f"DEVICE_TYPE_UNKNOWN_{type_value}"

        access = [
            {"email": a.email, "has_access": a.hasAccess, "is_owner": a.isOwner, "this_account": a.thisAccount}
            for a in device.information.accessInformation
        ]

        actions = supported_actions(device)
        name_is_fallback = not device_name
        if name_is_fallback:
            device_name = fallback_name(is_phone, manufacturer, model, device_type)

        ids = [c.id for c in canonic_ids]
        if not ids and is_phone and android_id:
            # A phone Google lists without a canonic id - only phone actions
            # (addressed by Android ID) reach it. Imported here, not at the
            # top: phone_status itself imports this module.
            from NovaApi.ExecuteAction.LocatePhone.phone_status import phone_row_id
            ids = [phone_row_id(android_id)]

        for canonic_id in ids:
            # The same accessory can come back as a Fast Pair entry and a
            # regular one; the first row wins.
            if canonic_id in seen_ids:
                continue
            seen_ids.add(canonic_id)
            result.append({
                "name": device_name, "name_is_fallback": name_is_fallback, "canonic_id": canonic_id, "last_seen": last_seen,
                "is_phone": is_phone, "is_fast_pair": is_fast_pair, "image_url": image_url or None, "device_type": device_type,
                # Same SpotDeviceType as device_type above, but the raw numeric
                # enum value, for callers that want to key off it without string
                # matching - stays populated (even 0, DEVICE_TYPE_UNKNOWN) when
                # device_type falls back to DEVICE_TYPE_UNKNOWN_<n> above.
                "type_id": type_id,
                "manufacturer": manufacturer, "model": model, "carrier": carrier, "codename": codename,
                "imei": imei, "registered_at": registered_at, "access": access,
                "android_id": android_id,
                # Spot-derived registration flags (see DeviceRegistration in
                # DeviceUpdate.proto) - always False for phones.
                "lost_mode": lost_mode, "key_rotation_needed": key_rotation_needed, "is_shared": is_shared,
                "ringing_volume": ringing_volume, "ringing_volume_supported": ringing_volume_supported,
                "components": components,
                "supported_actions": sorted(actions),
                "can_sound": can_play_sound(actions),
            })
    return result


def get_canonic_ids(device_list):
    return [(d["name"], d["canonic_id"], d["last_seen"]) for d in get_device_details(device_list)]


def print_location_report_upload_protobuf(hex_string):
    print(text_format.MessageToString(parse_location_report_upload_protobuf(hex_string), message_formatter=custom_message_formatter))


def print_device_update_protobuf(hex_string):
    print(text_format.MessageToString(parse_device_update_protobuf(hex_string), message_formatter=custom_message_formatter))


def print_device_list_protobuf(hex_string):
    print(text_format.MessageToString(parse_device_list_protobuf(hex_string), message_formatter=custom_message_formatter))


if __name__ == '__main__':
    # Recompile
    subprocess.run(["protoc", "--python_out=.", "ProtoDecoders/Common.proto"], cwd="../")
    subprocess.run(["protoc", "--python_out=.", "ProtoDecoders/DeviceUpdate.proto"], cwd="../")
    subprocess.run(["protoc", "--python_out=.", "ProtoDecoders/LocationReportsUpload.proto"], cwd="../")

    subprocess.run(["protoc", "--pyi_out=.", "ProtoDecoders/Common.proto"], cwd="../")
    subprocess.run(["protoc", "--pyi_out=.", "ProtoDecoders/DeviceUpdate.proto"], cwd="../")
    subprocess.run(["protoc", "--pyi_out=.", "ProtoDecoders/LocationReportsUpload.proto"], cwd="../")

    print("\n ------------------- \n")

    print("Device List: ")
    print_device_list_protobuf(get_example_data("sample_nbe_list_devices_response"))

    print("Own Report: ")
    print_location_report_upload_protobuf(get_example_data("sample_own_report"))

    print("\n ------------------- \n")

    print("Not Own Report: ")
    print_location_report_upload_protobuf(get_example_data("sample_foreign_report"))

    print("\n ------------------- \n")

    print("Device Update: ")
    print_device_update_protobuf(get_example_data("sample_device_update"))
