from ProtoDecoders import DeviceUpdate_pb2
from SpotApi import identity_key


def test_identity_key_is_decrypted_once_per_secret(monkeypatch):
    identity_key.clear_identity_key_cache()
    calls = []
    monkeypatch.setattr(identity_key, "_retrieve_identity_key", lambda secrets, is_mcu: calls.append(1) or b"k" * 32)

    reg = DeviceUpdate_pb2.DeviceRegistration()
    reg.encryptedUserSecrets.encryptedIdentityKey = b"enc-1"
    assert identity_key.retrieve_identity_key(reg) == b"k" * 32
    assert identity_key.retrieve_identity_key(reg) == b"k" * 32
    assert len(calls) == 1

    reg.encryptedUserSecrets.encryptedIdentityKey = b"enc-2"  # a different (e.g. rotated) key
    identity_key.retrieve_identity_key(reg)
    assert len(calls) == 2

    identity_key.clear_identity_key_cache()
    identity_key.retrieve_identity_key(reg)
    assert len(calls) == 3
