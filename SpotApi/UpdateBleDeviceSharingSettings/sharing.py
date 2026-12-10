#
#  GoogleFindMyTools - A set of tools to interact with the Google Find My API
#  Copyright © 2024 Leon Böttger. All rights reserved.
#

"""Placeholder: sharing a tracker with another Google account
(SpotService/UpdateBleDeviceSharingSettings). Not wired into the web UI
yet - every function raises NotImplementedError.

The flow, as the Spot iOS client does it (leonboe1/Spot,
SpotApi/UpdateBleDeviceSharingSettings.swift):

1. Owner: CREATE_INVITE (operation 7) for the tracker - Google answers
   with an invitation link to hand to the other person.
2. Invitee: RETRIEVE_INVITATION (0) from that link, then ACCEPT_INVITE (9)
   with a fresh EC key pair; both sides can show a PIN computed from the
   two public keys to check they talk to each other.
3. Owner: UPLOAD_KEYS (10) - the tracker's EIK and account key encrypted
   with the ECDH shared secret of owner and invitee, so the invitee can
   decrypt its reports.
4. Either side: STOP_SHARING (4), optionally naming the account removed.

Request: UpdateBleDeviceSharingSettingsRequest {canonicId = 1,
operation = 2, updateForAccount = 3, encryptedUserSecrets = 5,
sharingID = 6, encryptedPrivateKeyWrapper = 7}. Those messages aren't in
ProtoDecoders/DeviceUpdate.proto yet."""

_NOT_YET = "Sharing trackers isn't implemented yet - see this module's docstring"


def create_invite(canonic_id: str) -> str:
    """Returns the invitation link to send to the other person."""
    raise NotImplementedError(_NOT_YET)


def accept_invite(link: str) -> str:
    """Returns the PIN both sides compare."""
    raise NotImplementedError(_NOT_YET)


def upload_keys_for_invitee(canonic_id: str, invitee_account: str) -> None:
    raise NotImplementedError(_NOT_YET)


def stop_sharing(canonic_id: str, removed_account: str | None = None) -> None:
    raise NotImplementedError(_NOT_YET)
