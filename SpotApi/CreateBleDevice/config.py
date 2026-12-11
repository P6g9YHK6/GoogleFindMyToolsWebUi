#
#  GoogleFindMyTools - A set of tools to interact with the Google Find My API
#  Copyright © 2024 Leon Böttger. All rights reserved.
#

import os

from SpotApi.CreateBleDevice.util import hours_to_seconds

mcu_fast_pair_model_id = "003200"
# Default 2 days (was 4, then 1), longer than the default daily upload
# interval so a late upload never leaves a gap. Set with the
# EID_UPLOAD_MAX_DAYS env var or on the Config page.
def _eid_upload_max_days() -> int:
    # Inside the web app, the setting framework decides (env var first, then
    # config.yaml from the Config page); standalone, just the env var.
    try:
        from webui.settings_registry import effective
    except ImportError:
        return int(os.environ.get("EID_UPLOAD_MAX_DAYS", "2"))
    return int(effective("eid_upload_max_days"))


EID_UPLOAD_MAX_DAYS = _eid_upload_max_days()
max_truncated_eid_seconds_server = hours_to_seconds(EID_UPLOAD_MAX_DAYS * 24)