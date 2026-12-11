#
#  GoogleFindMyTools - A set of tools to interact with the Google Find My API
#  Copyright © 2024 Leon Böttger. All rights reserved.
#

from Auth.fcm_receiver import FcmReceiver
from NovaApi.ExecuteAction import sent_requests
from NovaApi.ExecuteAction.PlaySound.sound_request import create_sound_request
from NovaApi.nova_request import nova_request
from NovaApi.scopes import NOVA_ACTION_API_SCOPE
from NovaApi.util import generate_random_uuid


def play_sound(canonic_device_id, should_start, name=None, component=0):
    gcm_registration_id = FcmReceiver().get_fcm_token()

    request_uuid = generate_random_uuid()
    sent_requests.note(request_uuid, "sound_start" if should_start else "sound_stop", canonic_device_id, name)
    hex_payload = create_sound_request(should_start, canonic_device_id, gcm_registration_id, request_uuid, component)
    nova_request(NOVA_ACTION_API_SCOPE, hex_payload)

    return {"ok": True, "should_start": should_start}
