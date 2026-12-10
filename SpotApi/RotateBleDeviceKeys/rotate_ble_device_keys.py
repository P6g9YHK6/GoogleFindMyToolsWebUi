#
#  GoogleFindMyTools - A set of tools to interact with the Google Find My API
#  Copyright © 2024 Leon Böttger. All rights reserved.
#

"""Re-submits a tracker's keys (SpotService/RotateBleDeviceKeys), which is
what clears Google's "key rotation needed" flag
(DeviceRegistration.keyRotationInformation). Same request the Spot iOS
client sends (leonboe1/Spot, SpotApi/RotateBleDeviceKeys.swift): the
tracker's existing encrypted secrets with a fresh creation date, plus the
ring, recovery and unwanted-tracking keys derived from its identity key.
The identity key itself doesn't change, so the tracker keeps working
without a reflash."""

import time

from FMDNCrypto.key_derivation import FMDNOwnerOperations
from NovaApi.ListDevices.nbe_list_devices import request_device_list
from ProtoDecoders import DeviceUpdate_pb2
from ProtoDecoders.decoder import parse_device_list_protobuf
from SpotApi.identity_key import retrieve_identity_key
from SpotApi.spot_request import spot_request


def build_rotate_request(canonic_id: str, registration, identity_key: bytes, now: int | None = None):
    keys = FMDNOwnerOperations()
    keys.generate_keys(identity_key)

    request = DeviceUpdate_pb2.RotateBleDeviceKeysRequest()
    request.canonicId.id = canonic_id
    rotated = request.rotatedUserSecrets
    rotated.encryptedUserSecrets.CopyFrom(registration.encryptedUserSecrets)
    rotated.encryptedUserSecrets.creationDate.seconds = int(now if now is not None else time.time())
    rotated.pairDate = registration.pairDate
    rotated.ringKey = keys.ringing_key
    rotated.recoveryKey = keys.recovery_key
    rotated.unwantedTrackingKey = keys.tracking_key
    return request


def _registration_for(canonic_id: str):
    for device in parse_device_list_protobuf(request_device_list()).deviceMetadata:
        if any(c.id == canonic_id for c in device.identifierInformation.canonicIds.canonicId):
            return device.information.deviceRegistration
    raise ValueError("Tracker not found in the account's device list")


def rotate_keys(canonic_id: str) -> None:
    registration = _registration_for(canonic_id)
    identity_key = retrieve_identity_key(registration)
    request = build_rotate_request(canonic_id, registration, identity_key)
    spot_request("RotateBleDeviceKeys", request.SerializeToString())
