#
#  GoogleFindMyTools - A set of tools to interact with the Google Find My API
#  Copyright © 2024 Leon Böttger. All rights reserved.
#

from NovaApi.ExecuteAction.nbe_execute_action import create_action_request, serialize_action_request
from ProtoDecoders import DeviceUpdate_pb2


def create_sound_request(should_start, canonic_device_id, gcm_registration_id, request_uuid=None,
                         component=DeviceUpdate_pb2.DeviceComponent.DEVICE_COMPONENT_UNSPECIFIED):
    """component picks one part of a multi-part device (left/right earbud,
    case); unspecified rings the whole device."""

    action_request = create_action_request(canonic_device_id, gcm_registration_id, request_uuid=request_uuid)

    if should_start:
        action_request.action.startSound.component = component
    else:
        action_request.action.stopSound.component = component

    return serialize_action_request(action_request)