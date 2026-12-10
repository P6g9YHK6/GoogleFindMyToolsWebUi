import hashlib

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from ProtoDecoders import DeviceUpdate_pb2
from SpotApi.UploadOwnerScans import upload_owner_scans as up

EIK = bytes(range(32))


def test_location_decrypts_like_an_own_report():
    blob = up.encrypt_location(EIK, 47.3655901, 8.5249972, 412)
    plain = AESGCM(hashlib.sha256(EIK).digest()).decrypt(blob[:12], blob[12:], None)
    loc = DeviceUpdate_pb2.Location()
    loc.ParseFromString(plain)
    assert (loc.latitude, loc.longitude, loc.altitude) == (473655901, 85249972, 412)


def test_owner_report_names_the_tracker():
    upload = up.build_owner_report(EIK, "0a1b2c3d-4e5f-6071-8293-a4b5c6d7e8f9", 1.0, 2.0, 15, when=1000)
    [report] = upload.reports
    assert report.advertisement.identifier.canonicDeviceId == bytes.fromhex("0a1b2c3d4e5f60718293a4b5c6d7e8f9")
    assert report.location.geoLocation.encryptedReport.isOwnReport
    assert report.location.geoLocation.accuracy == 15
    assert report.time.seconds == 1000


def test_server_encryption_is_decryptable_by_the_server():
    server = ec.generate_private_key(ec.SECP256R1())
    nums = server.public_key().public_numbers()
    blob = up.encrypt_to_server_key(7, nums.x.to_bytes(32, "big"), nums.y.to_bytes(32, "big"), b"payload")

    assert blob[0] == 0 and int.from_bytes(blob[1:5], "big") == 7
    point = blob[5:69]
    ephemeral = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), b"\x04" + point)
    shared = server.exchange(ec.ECDH(), ephemeral)
    key = HKDF(algorithm=hashes.SHA256(), length=16, salt=None, info=b"").derive(point + shared)
    rest = blob[69:]
    assert AESGCM(key).decrypt(rest[:12], rest[12:], None) == b"payload"


def test_route_refuses_phones_and_reports_trackers(client, monkeypatch):
    from webui.routers import manage
    calls = []
    monkeypatch.setattr(manage, "fetch_device_details", lambda: [
        {"canonic_id": "tag-1", "name": "Keys", "is_phone": False},
        {"canonic_id": "phone-1", "name": "Pixel", "is_phone": True},
    ])
    monkeypatch.setattr(up, "upload_owner_location", lambda *a: calls.append(a))
    ok = client.post("/devices/tag-1/owner-location", data={"latitude": "47.1", "longitude": "8.5"}).json()
    no = client.post("/devices/phone-1/owner-location", data={"latitude": "47.1", "longitude": "8.5"}).json()
    assert ok["ok"] and calls == [("tag-1", 47.1, 8.5, 10.0)]
    assert not no["ok"]
