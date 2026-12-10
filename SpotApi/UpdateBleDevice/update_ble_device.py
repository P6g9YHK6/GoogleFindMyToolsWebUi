#
#  GoogleFindMyTools - A set of tools to interact with the Google Find My API
#  Copyright © 2024 Leon Böttger. All rights reserved.
#

"""Changes to a tracker in the account, via SpotService - same requests
the Spot iOS client (leonboe1/Spot, SpotApi/UpdateBleDevice.swift,
DeleteBleDevice.swift, GetScannedDeviceInfo.swift) sends.

UpdateBleDevice carries a field mask ("scope") naming what it changes;
anything outside the mask is left alone, so each helper here sets exactly
one scope."""

from ProtoDecoders import DeviceUpdate_pb2
from SpotApi.spot_request import spot_request

TRUNCATED_EID_BYTES = 10


def _update(canonic_id: str, scope: str, request: DeviceUpdate_pb2.UpdateBleDeviceRequest) -> bytes:
    request.value.canonicId.id = canonic_id
    request.scope.scope = scope
    return spot_request("UpdateBleDevice", request.SerializeToString())


def set_lost_mode(canonic_id: str, enabled: bool) -> None:
    request = DeviceUpdate_pb2.UpdateBleDeviceRequest()
    request.value.lostMode.enableLostMode = enabled
    _update(canonic_id, "lost_info.lost_state", request)


def set_contact_info(canonic_id: str, phone_number: str = "", message: str = "", email: str = "") -> None:
    """What a finder sees for a tracker in lost mode."""
    request = DeviceUpdate_pb2.UpdateBleDeviceRequest()
    contact = request.value.description.contactInfo
    contact.phoneNumber = phone_number
    contact.infoMessage = message
    contact.email = email
    _update(canonic_id, "description.contact_info", request)


def set_description(canonic_id: str, name: str, device_type: int, image_url: str = "",
                    components: list[dict] | None = None) -> None:
    """Renames the tracker. The "description" scope replaces type and
    images too, so the caller passes the current ones to keep them - for a
    multi-part device (earbuds) one image per part, from get_device_details's
    "components"."""
    request = DeviceUpdate_pb2.UpdateBleDeviceRequest()
    description = request.value.description
    description.userDefinedName = name
    description.deviceType = device_type
    for part in components or [{"component_id": DeviceUpdate_pb2.DeviceComponent.DEVICE_COMPONENT_UNSPECIFIED,
                                "image_url": image_url}]:
        entry = description.deviceComponentsInformation.add()
        entry.deviceComponent = part["component_id"]
        entry.imageUrl = part.get("image_url") or ""
    _update(canonic_id, "description", request)


def set_ringing_volume(canonic_id: str, volume: int) -> None:
    """Experimental: Spot never sends this, so the field mask is inferred
    from the message layout. Google refuses a wrong mask rather than
    applying it, so a failure changes nothing."""
    request = DeviceUpdate_pb2.UpdateBleDeviceRequest()
    request.value.description.ringingVolume = volume
    _update(canonic_id, "description.ringing_volume", request)


def delete_device(canonic_id: str) -> None:
    """Removes the tracker from the account. Can't be undone."""
    request = DeviceUpdate_pb2.DeleteBleDeviceRequest()
    request.deviceToBeDeleted.id = canonic_id
    spot_request("DeleteBleDevice", request.SerializeToString())


def get_scanned_device_info(eid: bytes, language: str = "en-us") -> dict | None:
    """What Google knows about a tracker from an EID seen over Bluetooth -
    the lookup behind Android's unknown tracker alerts. None if Google has
    nothing for it."""
    if len(eid) < TRUNCATED_EID_BYTES:
        raise ValueError(f"An EID has at least {TRUNCATED_EID_BYTES} bytes, got {len(eid)}")
    request = DeviceUpdate_pb2.GetScannedDeviceInfoRequest()
    request.identifier.truncatedEid = eid[:TRUNCATED_EID_BYTES]
    request.languageTag = language
    raw = spot_request("GetScannedDeviceInfo", request.SerializeToString())
    if not raw:
        return None
    response = DeviceUpdate_pb2.GetScannedDeviceInfoResponse()
    response.ParseFromString(raw)
    return {
        "manufacturer": response.manufacturerName or None,
        "model": response.modelName or None,
        "image_url": next((c.imageUrl for c in response.deviceComponentsInformation if c.imageUrl), None),
        "disable_instructions_url": response.disableTrackerInstructionsUrl or None,
        "owner_info_instructions": list(response.enableOwnerInformationModeInstructions),
    }
