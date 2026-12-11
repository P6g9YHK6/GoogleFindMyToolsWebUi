#
#  GoogleFindMyTools - A set of tools to interact with the Google Find My API
#  Copyright © 2024 Leon Böttger. All rights reserved.
#

"""Uploads a position for one of the account's own trackers as an owner
report (SpotService/UploadOwnerScans) - what the owner's phone does when it
is near its own tracker. Same request as the Spot iOS client
(leonboe1/Spot, SpotApi/UploadOwnerScans.swift):

- the position (DeviceUpdate.Location, degrees * 1e7) is AES-GCM encrypted
  with SHA256(identity key), like every own report Google hands back;
- it is wrapped in a LocationReportsUpload naming the tracker by canonic id;
- that whole message is encrypted to Google's server key (ECIES: ECDH on
  P-256 with a fresh key pair, HKDF-SHA256 to a 16-byte AES-GCM key, Tink
  header: version 0 + key id + our public point)."""

import hashlib
import os
import time

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from ProtoDecoders import DeviceUpdate_pb2, LocationReportsUpload_pb2
from SpotApi.identity_key import retrieve_identity_key
from SpotApi.RotateBleDeviceKeys.rotate_ble_device_keys import registration_for
from SpotApi.spot_request import spot_request

_PLAY_SERVICES_VERSION = "24.36.33 (100300-{{cl}})"
_server_key = None


def _aes_gcm_encrypt(key: bytes, plaintext: bytes) -> bytes:
    iv = os.urandom(12)
    return iv + AESGCM(key).encrypt(iv, plaintext, None)


def encrypt_location(identity_key: bytes, latitude: float, longitude: float, altitude: int = 0) -> bytes:
    location = DeviceUpdate_pb2.Location()
    location.latitude = round(latitude * 1e7)
    location.longitude = round(longitude * 1e7)
    location.altitude = int(altitude)
    return _aes_gcm_encrypt(hashlib.sha256(identity_key).digest(), location.SerializeToString())


def build_owner_report(identity_key: bytes, canonic_id: str, latitude: float, longitude: float,
                       accuracy_m: float, when: int | None = None) -> LocationReportsUpload_pb2.LocationReportsUpload:
    upload = LocationReportsUpload_pb2.LocationReportsUpload()
    report = upload.reports.add()
    report.time.seconds = int(when if when is not None else time.time())
    report.location.geoLocation.encryptedReport.encryptedLocation = encrypt_location(identity_key, latitude, longitude)
    report.location.geoLocation.encryptedReport.isOwnReport = True
    report.location.geoLocation.accuracy = float(accuracy_m)
    report.advertisement.identifier.canonicDeviceId = bytes.fromhex(canonic_id.replace("-", "").lower())
    upload.clientMetadata.version.playServicesVersion = _PLAY_SERVICES_VERSION
    return upload


def encrypt_to_server_key(key_id: int, server_x: bytes, server_y: bytes, plaintext: bytes) -> bytes:
    server_key = ec.EllipticCurvePublicNumbers(
        int.from_bytes(server_x, "big"), int.from_bytes(server_y, "big"), ec.SECP256R1(),
    ).public_key()
    ours = ec.generate_private_key(ec.SECP256R1())
    our_point = ours.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)[1:]
    shared = ours.exchange(ec.ECDH(), server_key)
    aes_key = HKDF(algorithm=hashes.SHA256(), length=16, salt=None, info=b"").derive(our_point + shared)
    return b"\x00" + key_id.to_bytes(4, "big", signed=True) + our_point + _aes_gcm_encrypt(aes_key, plaintext)


def _get_server_key():
    global _server_key
    if _server_key is None:
        keys = DeviceUpdate_pb2.GooglePublicKeys()
        keys.ParseFromString(spot_request("GetServicePublicKey", b""))
        if not keys.eciesAeadHkdfPublicKeys.keys:
            raise ValueError("Google sent no server public key")
        _server_key = keys.eciesAeadHkdfPublicKeys.keys[0]
    return _server_key


def upload_owner_location(canonic_id: str, latitude: float, longitude: float, accuracy_m: float = 10.0) -> None:
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError("Coordinates out of range")
    identity_key = retrieve_identity_key(registration_for(canonic_id))
    upload = build_owner_report(identity_key, canonic_id, latitude, longitude, accuracy_m)
    key = _get_server_key()
    material = key.keyInformation.material
    request = DeviceUpdate_pb2.UploadScansRequest()
    request.reportsEncryptedWithServerKey = encrypt_to_server_key(
        key.keyIdentifier, material.x, material.y, upload.SerializeToString(),
    )
    spot_request("UploadOwnerScans", request.SerializeToString())
