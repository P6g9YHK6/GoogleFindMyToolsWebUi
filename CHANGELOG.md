# Changelog

## v2.6.0 (2026-12-31)

### Features

- Move the Google and Apple settings into their account cards
- Show a banner on every page until a Google account is set up
- Sort tables and move device cards with the keyboard
- Explain locate timeouts with the push connection's state
- Debug export shows build, stored credentials, push connection and phone status
- Send a notification when a new update is found

### Fixes

- Never write over a file that can't be read, and refuse changes coming from other websites
- Keep tokens and personal data out of the logs and the anonymized debug export
- Send every reading to every endpoint, retry the failed ones and finish on the newest
- Keep the last pin and coordinates when a locate finds nothing or fails
- Say why the device list can't be loaded and take any character in a device name
- Send now keeps unsaved edits and never sends a different endpoint
- Clicking anywhere inside Remove removes the endpoint
- Take removed devices off the map and pin the newest reading that has coordinates
- Show a message when a request fails and copy without HTTPS too
- Never flash an error page and show why a build can't start
- Bring the status to life after signing in and keep the demo buttons disabled
- Load the page again on Back so the logs can be sorted
- Start Chrome for the sign-in again, and use Google's ARM build on ARM
- Renew the self-signed certificate when its hostnames change
- Keep the container healthy after switching HTTPS on until it restarts
- Stop within Docker's 10 seconds even while a locate is running
- Count images built after a Dependabot merge in the update check
- Polled devices without an alias logged with a blank name
- Debug export strips any stored account secret from every file
- Start the sign-in Chrome from its known path first
- Only log the locate wait when the answer hasn't arrived yet

### Docs

- Refresh screenshots
- Say how to write a password with a dollar sign in the Docker settings
- List every outside connection and explain TRUSTED_ORIGINS

### Dependencies

- Update locked packages with known vulnerabilities

### Changes

- Keep private files and docs out of locally built images

## v2.5.2 (2026-12-30)

### Fixes

- Show a schedule's preview on its own device
- Remove a header or semantic place row when its icon is clicked
- Keep the Logs page in the address bar while filtering
- Stop Devices and Config from scrolling sideways on a phone

### Docs

- Refresh screenshots

## v2.5.1 (2026-12-30)

### Fixes

- Save newly added forwarding endpoints again

### Dependencies

- bump the python group with 5 updates (#51)

## v2.5.0 (2026-12-27)

### Features

- Only offer sound when Google lists a full sound pair
- List Fast Pair accessories like earbuds as devices
- Name unnamed devices after their model or type
- Check a tracker's keys from the Tools page

### Fixes

- Don't fail when Chrome's temp profile can't be removed yet
- Key check plural wording
- Raise text contrast to 4.5:1 in both themes
- Name every control, add a skip link and keyboard scrolling for logs

### Docs

- Add a code of conduct
- Add issue forms and a pull request template
- Rewrite the contributing guide and security policy
- Add a website with real screenshots
- Add an accessibility statement
- Follow the README layout
- Refresh screenshots
- Crop the screenshots so they stay readable
- Add a demo of the web UI to the website

### Dependencies

- bump astral-sh/setup-uv from 7.6.0 to 10.4.2 (#43)
- update ruff requirement from >=0.17.7 to >=0.17.8 (#44)
- update mypy requirement from >=2.4.1 to >=2.5.0 (#47)
- update uvicorn requirement from >=0.56.0 to >=0.58.0 (#45)
- update pyyaml requirement from >=6.0.4 to >=6.0.5 (#48)
- bump the python group across 1 directory with 5 updates (#50)

## v2.4.0 (2026-12-14)

### Features

- redrawn logo as svg, icons regenerated from it
- web ui and readme use the svg logo
- mqtt endpoints and home assistant discovery
- update available chip for the image's channel

### Fixes

- scheduler test no longer races a second tick

### Docs

- release badge back

### Dependencies

- bump the python group with 7 updates (#41)

## v2.3.1 (2026-12-11)

### Fixes

- vendor the markercluster 2.0 global build

### Docs

- releasing through the release PR
- release by tag, with or without the script

### Dependencies

- bump the webui-assets group with 4 updates

## v2.3.0 (2026-12-11)

### Features

- one settings framework, env always over config.yaml
- every setting on the config page, env-set ones locked
- release script and changelog config

### Fixes

- an empty env var doesn't lock a setting
- release script checks ci on origin, not upstream

### Docs

- settings table from the registry
- every setting listed in the compose files and .env.example
- todo
- release process and image tags

### Dependencies

- bump the python group with 3 updates (#40)

## v2.2.0 (2026-12-10)

There is no v2.0.0 or v2.1.0: those tags were deleted from an immutable release and GitHub won't let them be reused.

### Features

- general outage alert in app settings
- cards/table switch on devices page
- redo devices map
- phone battery, wifi and sim
- lost mode and key rotation chips
- normal or advanced request per endpoint
- encryption status chip and alert
- ring confirmation and unsolicited push log
- copy plus code from the map menu
- per-device locate counters
- manage trackers: lost mode, finder contact, rename, delete
- tools page with tracker eid lookup
- rotate keys button
- list phones that have no canonical id
- cache decrypted tracker keys in memory
- keep the eid upload interval across restarts, daily by default
- battery level in the esp32 firmware hashed flags
- report a tracker's location from the map
- apple find my account and tag keys
- dual google and apple advertising for diy tags
- cleaner config page layout
- grouped variable list on endpoint settings
- per-device and endpoint prometheus metrics
- earbud parts with per-part sound, ringing volume
- discard button on the unsaved changes banner

### Fixes

- status and own report labels match what google sends
- log what a phone status answer contained
- lock file header matches the ci command
- metrics sample type for mypy
- debug export card full width
- phone chips under the device name in table view
- revert now clears the unsaved changes flag

### Docs

- table view and map
- Update TODO list in README.md
- apple find my support
- shorter readme with the full feature list
- readme env vars and metrics, drop demo mode
- new screenshots
- firmware builder screenshot

### Changes

- add actionlint, quote the syntax sweep, contributing and license sections

## v1.5.4 (2026-12-08)

### Dependencies

- bump the python group across 1 directory with 4 updates (#38)

### Changes

- trust all proxy headers (forwarded_allow_ips=*)

## v1.5.3 (2026-12-04)

### Fixes

- update locate request

## v1.5.2 (2026-12-02)

### Fixes

- run the dependabot merge outside the checkout
- put the installation id in the FCM token refresh URL
- only quit our own chromedriver instead of pkill -f chrome
- upload µC tracker EIDs from the background loop too

### Docs

- add more badges to the readme
- drop the release badge until there's a release
- clock zeros live in devices.yaml now

### Dependencies

- bump the python group with 5 updates (#35)

## v1.5.1 (2026-11-24)

### Docs

- Add Bluetooth tracker task to TODO list

### Dependencies

- bump the python group with 6 updates (#32)
- bump the python group with 6 updates (#33)
- bump the python group with 6 updates (#34)

## v1.5.0 (2026-11-05)

### Features

- set an accuracy on semantic location mappings
- add OwnTracks Recorder and Home Assistant presets

### Fixes

- find the dh and salt header params by name
- skip bad FCM messages instead of stopping the listener
- send custom headers as UTF-8
- name Home Assistant trackers after their alias
- don't alert on a single failed MCS connect attempt
- make the endpoint body editor fill its column
- convert the body when switching its type

### Dependencies

- Bump the python group with 10 updates (#31)

## v1.4.0 (2026-11-02)

### Features

- improvements - configurable EID upload window, MAC failure summary, clock zero persistence, metrics

### Fixes

- fix the protobuf text dump on protobuf 7, FieldDescriptor.label is gone
- fix EID upload clock base so crowdsourced reports decrypt
- clamp clock_zero to current time to avoid future timestamps in EID upload
- skip future timestamps in EID upload to avoid INVALID_ARGUMENT
- deduplicate beacon offsets in rotating EID upload
- upload EIDs with registered pairDate but timestamps adjusted for tracker clock
- ruff import order + use devices.yaml for clock zero persistence
- lint - fix import order and unused imports in test files
- skip devices without canonicId in EID upload to avoid IndexError
- stop staleness flapping when Google drops recent reports
- keep raw locate response in debug export when decrypt fails
- retry nearby counters when a report fails its MAC check
- stop blaming old reports in the hourly MAC failure log
- let persisted clock zeros expire so they actually recalibrate
- calibrate clock zero from the counter reports really decrypt under
- upload upcoming EIDs again, past-only only if Google refuses
- keep forwarding URLs out of the logs
- name the tracker when logging a counter correction

### Dependencies

- Bump actions/setup-python from 6 to 7 in the actions group (#30)
- Bump the python group with 5 updates (#29)

### Changes

- upload rotating EIDs for regular trackers when no phone is around
- calibrate each tracker's clock from its reports before uploading EIDs
- turn the EID upload on by default

## v1.3.0 (2026-10-22)

### Fixes

- fix mypy error in locate retry loop

### Docs

- Update screenshots
- Remove screenshot
- Update README.md
- Add additional screenshot to README

### Dependencies

- Bump the webui-assets group with 2 updates (#26)
- Bump the actions group with 8 updates (#27)
- Bump the python group with 30 updates (#28)

### Changes

- warn in the UI when no admin password is set
- retry locate failures before alerting on them
- add dependabot config for pip, npm, docker and actions
- auto-merge dependabot PRs into dev once tests pass
- regenerate requirements.lock on dependabot pip PRs before merging
- add gap between sidebar and content at medium widths
- rename System theme option to Auto
- show Google API queue inside the diagnostic info box
- add device deletion to the TODO list
- make the demo registration key valid 40-char hex
- redo the firmware page as a 3 step flow
- lay out the sidebar footer as labelled rows
- move the no-password banner into the content column so the sidebar footer stays on screen

## v1.2.0 (2026-10-16)

### Fixes

- fix drag-to-reorder losing pointer capture mid-drag
- fix map resize fighting Leaflet's own drag handling
- fix import sorting in locate router

### Docs

- document staleness alerts and reorganize the env var table

### Changes

- redo web UI with a mobile-first Dracula-themed design
- cache devices.yaml reads to stop re-parsing it on every field lookup
- restore collapsed ping list on the devices page
- write build info to a file instead of an ENV to stop it serving stale
- show a timestamp tooltip when hovering a ping
- add drag-to-reorder for device and staleness cards
- make format_duration public for an upcoming tooltip use
- fold the staleness page into each device card as an Alerts section
- only map a collapsed device's newest ping, add expand/collapse all pings
- make the map resizable and remember the chosen height
- add hover tooltips explaining each device card's info
- check staleness inline during polling instead of a duplicate sweep
- stop repeating Fresh in the Alerts summary, match Details' quiet style
- show Tracking off as a header chip next to Fresh/Stale
- show build and current time in the footer, from the server's clock
- give device cards their own Forwarding section, move location above Details
- blur the signed-in email and give diagnostic info permanent visibility
- stop writing a duplicate Fresh label into the Alerts disclosure
- double the devices map's default height
- show the Fwd chip as just an icon and count, no text label
- confirm before re-running Google sign-in when already fully set up
- add a fullscreen button to the devices map
- show device alias and ping time in map pin popups
- remove dead code found in a webui cleanup pass
- stop alerting on routine FCM disconnects and transient Nova 500s

## v1.1.0 (2026-10-02)

### Fixes

- Fix misspelled NOVA_LIST_DEVICS_API_SCOPE constant
- Fix invalid tuple return type hints in foreign_tracker_cryptor.py
- Fix 6 mypy errors in browser_stack.py, auth_middleware.py, notify.py
- Fix 5 mypy errors in scheduler.py and device_location_store.py
- Fix the remaining 6 mypy errors - mypy now clean at 0 errors
- fix esp-idf provisioning: missing libusb breaks export, show clone progress
- fix idf.py falling back to the wrong tools path at build time
- fix idf.py env losing the system PATH entirely
- fix esp32c3 build: sdkconfig.defaults.esp32c3 wasn't actually applying
- fix stale-fix filter label and reorder the filters section
- fix webserial flash crash: pass flashSize keep to esptool-js
- fix webserial flash: enable compress so esptool-js doesn't hit its unimplemented non-compressed write path
- fix locate OOB swap replacing table cells with divs
- fix debug-export checkboxes and give clear-btn a reusable class
- fix NAMED_DEVICE_META_KEYS drift between custom.py and presets.py
- fix lint regressions from the login_required/ProgressCallback consolidation
- fix pre-existing lint/mypy failures inherited from dev
- fix same transient-502 crash in the aas token exchange
- fix import order in test_nova_request
- fix empty altitude/accuracy/timestamp rendering as a literal placeholder

### Docs

- Update README to clarify Find My Device references
- Update TODO list in README.md
- Document the policy.py/scheduler.py private-function boundary with __all__

### Changes

- Expose status and own_report as forwarder variables
- Add a per-status filter for forwarding
- Add a filter to only forward a tracker's own GPS reports
- Add a minimum-accuracy filter for forwarding
- Hide the per-status filter behind a report type toggle
- Only offer label chips a device actually has data for
- Wire per-device label chips into the settings page
- Prefer real device data in the endpoint request preview
- Stop the report-type filter losing its selection across the YAML view
- Make the report-type filter follow the same rule as its siblings
- Show this device's label chips in the YAML editor too
- Move the accuracy filter up to third in the Filters list
- Stop a settings save from wiping google_name and device_meta
- Log the destination's actual response body for each forward
- Keep the device heading on the fixed Google name, not the alias
- Fill in PhoneTrack's useragent field on the phonetrack preset
- Match the phonetrack preset's useragent value to what's actually live
- Coalesce concurrent locate requests for the same device
- Add status_id forwarding variable with Google's numeric fix-status code
- Add a Staleness page to alert when a device stops reporting new fixes
- Add status_id to the Nextcloud PhoneTrack preset's sat param
- Rename secrets_file to store_path in token_cache._load
- Publish dev branch pushes as a dev-tagged image, not latest
- Generate a fresh request_uuid per call instead of once at import time
- Let key derivation failures raise instead of silently leaving keys as None
- Make spot_request raise on failure instead of silently returning empty bytes
- Remove dead start/stop_sound_request.py scripts
- Extract shared yaml_io helpers, fix non-atomic writes across the 4 YAML stores
- Extract shared line_log_io helpers, fix non-atomic writes across the 2 log stores
- Log the previously-silent exceptions in the VNC websocket relay
- Persist migrated device shapes on load instead of re-migrating forever
- Add test coverage for FMDNCrypto
- Fuse forwarding.yaml, device_locations.yaml and latest_values.yaml into devices.yaml
- Back off exponentially on repeated FCM registration failures
- Bound Apprise notification threads with a small worker pool
- Raise a clear error for a malformed vault byte-array shape
- Reuse ROTATION_PERIOD instead of a duplicated hardcoded 1024
- Preserve the real cause when example_data.json fails to load
- Distinguish network errors from confirmed 404s in the URL scanner
- Rename getOwnerLoopUpLink to get_owner_lookup_link, fix its tuple type hint
- Extract the 3x-duplicated endpoint-state merge in scheduler.py into a helper
- Switch log stores to true append-only writes with amortized compaction
- Collapse config_store.save() into one locked device_store pass
- Move is_mcu_tracker/retrieve_identity_key into SpotApi, breaking the NovaApi<->SpotApi import cycle
- Split webui/routers/settings.py into a thin router plus settings_service.py
- Add test coverage for KeyBackup's pure-logic modules
- Pass httpx.request kwargs explicitly instead of an untyped **dict, fixing 11 mypy errors
- Make mypy blocking in CI now that webui/ is clean
- Add debug export button to Config page
- Support SEMANTIC Find My Network locations
- add missing py7zr to requirements.lock
- add lock-freshness CI job to catch missing lock updates
- expose is_semantic and semantic_name as forwarding template variables
- Add Firmware page: server-side ESP32 builder + in-browser WebSerial flasher
- add semantic readings to the filter by report type gate
- add changelog
- Revert "add changelog"
- show the build branch in the footer
- don't crash the whole device list on an unrecognized SpotDeviceType
- map SpotDeviceType 27 to luggage
- don't crash location decoding on an unrecognized Status value either
- firmware builder: custom device name, adv interval, TX power, tracking flag
- add type_id alongside device_type, same as status/status_id
- firmware builder is done, move it out of TODO into Features
- semantic mapping: add per-entry full/partial match toggle
- semantic mapping: make partial match case-insensitive
- firmware builder: fetch and install ESP-IDF on demand instead of requiring it preinstalled
- add ESP-IDF's actual Linux build prerequisites to the image
- stop running set-target for esp32, it was silently disabling BT
- let the register form customize the tracker identity sent to google
- add experimental toggle to stop corrupting the EIK sent to Google on registration
- verify connected chip matches built firmware before flashing
- add device console: reboot into bootloader or normal mode with live serial log
- expand css tokens: spacing/type scale, radius-lg, radius-pill, tint variables
- stop hardcoding error color and display:none, use existing classes
- pull the columns-menu popover style into a shared class
- group settings pages under one nav menu
- highlight the active nav item and open its group
- add a self-hosted svg icon sprite and icon macro
- swap device locate/sound icons and status glyphs to svg
- swap remove/close glyphs to svg across settings, config, and the device photo modal
- swap remaining warning/saved/construction glyphs to svg
- swap table sort arrows and column drag handle to svg icons
- make the unsaved-changes dot a real element instead of css content
- visual refresh: type scale, spacing, radii and shadows on shared components
- polish devices page layout
- polish firmware page layout
- polish settings page layout
- polish staleness page layout
- polish logs page layout
- polish config page layout
- update stale comments referencing the old x glyph as icon references
- remove the under-construction banner from the firmware page
- revert svg icons back to emoji, icons didn't size right in buttons
- let devices actions buttons wrap instead of overflowing
- de-collapse the settings nav menu back into flat links
- throttle device console log to one DOM write per frame
- add Connect button to device console
- add Disconnect button to device console
- add identity presets to the Register form
- add bootleg airtag joke preset to registration presets
- add build presets to the Advanced flash section
- filter the WebSerial port picker to known ESP32 USB-serial chips
- add keep track toggle and status panel to the Register form
- force a real cache check on the build-sha env layer
- self-heal interrupted dpkg state before installing the browser stack
- annotate status/extra in resolve_tracked_status for mypy
- kill apt-get install only when it goes quiet, not just slow
- log timing and full output around apt-get/dpkg steps
- Add demo mode (DEMO_MODE=1) for a public-showcase instance
- replace repeated is_logged_in guard with a login_required decorator
- share ProgressCallback/_no_progress between browser_stack and esp_idf_provisioning
- share url_origin between policy.py and debug_export.py's redaction
- share the columns-menu checkbox list between devices and logs tables
- trim config.py's per-env-var comments
- trim demo_network_guard.py, demo_mode.py, device_list_cache.py comments
- trim custom.py and policy.py comments
- trim semantic_map.py and latest_values_store.py comments
- trim settings_service.py comments
- trim debug_export.py's module docstring and browser_stack.py comments
- trim scheduler.py comments
- restart the FCM listener when it dies instead of hanging forever
- move firmware dir out of /data into /firmware, add auto-migration and cleanup
- treat TLS close race as transient so the push receiver stops killing itself
- make FcmReceiver singleton creation thread-safe
- stop the benign TLS close handler from busy-spinning during a concurrent reset
- retry nova requests on transient connection drops
- stop misreporting transient 502s as rejected sign-ins
- retry gpsoauth calls on transient connection drops
- add optional altitude to semantic location mapping

## v1.0.0 (2026-09-06)

### Fixes

- Fix
- Fix Protos
- Fix Location Proto
- Fix Location Proto #2
- Fix for Windows
- Fix instructions
- Fix comment
- Fix Protobuf Autocomplete
- Fix Auth if running for longer periods of time
- Fix missing requirements
- Fix Windows 11 Crash
- Fix derived keys
- Fix strings
- Fixes for errors
- Fix secrets volume mount and switch default port to 4321
- Fix crashes and races when the app is used before signing in
- Fix Chrome failing to launch from the tmpfs browser mount
- Fix shared key retrieval always returning the oldest vault epoch
- Fix the add endpoint button doing nothing
- Fix pytest not finding webui/tests packages in CI
- Fix settings save duplicating the page, add aliases, skip-if-close, send now
- Fix FCM push client crashing on unpadded base64 crypto-key/salt
- Fix crypto-key/encryption headers with extra ;-separated parameters
- Fix the image's baked-in GFMT_SECRETS_DIR default
- Fix FdrFJe extraction for live device info - it's a quoted string (#13)
- Fix live info long-poll: real deadline, incremental match check (#15)
- Fix the squashed nav logo and add a build-info footer
- Fix Unraid template to match the current Community Apps schema
- Fix FcmPushClient crash when stop() runs before start()
- Fix fieldset/legend overflow surviving the mobile responsive pass
- Fix thread-pool starvation from the query throttle
- Fix a race that could start two competing FCM listeners
- Fix unsaved-changes banner not clearing and add a Revert button
- Fix URL field highlight boxes drifting out of alignment with the text
- Fix ruff import block formatting in auth router
- Fix tests to match the URL field's textarea-to-div rework
- Fix misspelled NOVA_LIST_DEVICS_API_SCOPE constant
- Fix invalid tuple return type hints in foreign_tracker_cryptor.py
- Fix 6 mypy errors in browser_stack.py, auth_middleware.py, notify.py
- Fix 5 mypy errors in scheduler.py and device_location_store.py
- Fix the remaining 6 mypy errors - mypy now clean at 0 errors
- fix esp-idf provisioning: missing libusb breaks export, show clone progress
- fix idf.py falling back to the wrong tools path at build time
- fix idf.py env losing the system PATH entirely
- fix esp32c3 build: sdkconfig.defaults.esp32c3 wasn't actually applying
- fix stale-fix filter label and reorder the filters section
- fix webserial flash crash: pass flashSize keep to esptool-js
- fix webserial flash: enable compress so esptool-js doesn't hit its unimplemented non-compressed write path
- fix locate OOB swap replacing table cells with divs
- fix debug-export checkboxes and give clear-btn a reusable class
- fix import sorting in test_demo_mode
- fix mypy errors in demo mode data and network guard

### Docs

- Update README.md
- Update README with Chrome update warning
- Update README with SSL certificate error solution
- Document the shutdown-time cleanup timing and grace period
- Document SECRETS_ENCRYPTION_KEY backup and that /docs is auth-gated too
- Document the self-signed HTTPS option
- Add the logo to the README, web UI, and favicon
- Update README with screenshots
- Add a TODO section to the README
- Document and suppress the AES-ECB false positive in EID generation
- Update TODO list in README.md
- Update README to clarify Find My Device references
- Update TODO list in README.md
- Document the policy.py/scheduler.py private-function boundary with __all__

### Changes

- Create README.md
- Add beacon_state_decryptor.py and own_tracker_encryptor.py
- Extend Proto Files
- Refactoring
- Add support for arbitrary timestamps
- Add Application Key Decryption
- Add Shared Key Decryption
- Add Decryption of Owner Key, EIK, and Account Key
- Add Protobuf Sharing Info
- Add Device List Query
- Add Start/Stop Sound Action
- Add LocateTracker Action
- Add Auth for AAS and android_device_manager tokens
- Add automation for getting the AAS token
- Add Push Token Retrieval
- Add Ability to Query Encrypted Locations
- Update Libraries
- Create sample private.py
- Extend Protobuf
- Add ability to query locations from device list
- Add security domain request url + response parser
- Add shared key + owner key retrieval
- Update main function
- Add Location Decryption
- Remove wrong print statement
- More robust Grpc Parser
- Create CITATION.cff
- Update CITATION.cff
- Catch exception if Chrome not installed
- Create LICENSE
- Switch to playwright
- Revert
- Add decryption of own reports
- Parse canonicId also for Android phones
- Typo
- Less verbose logging output
- Prevent crash if time array and location array differ in length
- Add Support for Semantic Locations
- Add pyi files
- Add GetEidInfoForE2eeDevicesRequest Proto
- Cleanup
- Add ESP32 Firmware
- Renaming
- Merge
- Add custom version of firebase-messaging
- Less verbose prints
- Add Advertisement Comments
- Improve Gitignore
- add zephyr app
- rename zephyr firmware dir
- add github workflow for building zephyr app
- add hints to Zephyr firmware in Readmes and script
- add sudo to github workflow apt install
- Automatically announce advertisements for custom trackers
- Automatically retrieve email
- More type safety
- More info if EIK cannot be decrypted
- More info if Chrome cannot be found
- Add hint
- Improve prints
- Better Chrome detection
- Add hint for owner key version mismatch
- Limit announced advertisements to align with server
- Adding support for ESP32-C3 using nimble
- Adding support for ESP32-C3
- Adding a google maps link to location print for ease of use of seeing where your devices are
- Extend lskf_hasher.py
- Add sdkconfig for ESP32-C3, fix function return type
- Add documentation about secrets.json
- switch from nrf-connect to vanilla zephyr
- zephyr app: improve readme
- Update chrome_driver.py
- Update fcm_receiver.py
- Update location_request.py
- Enhance caution note about Chrome updates
- Add a SHA1 hash header to the FCM request
- Add local web UI with Traccar/PhoneTrack forwarding and Docker setup
- Collapse to a single container with an ephemeral browser stack
- Install Chrome's shared library deps for the ephemeral browser login
- Make sign-in status messages explicit about what happened
- Keep sign-in progress synced across refreshes and dropped sockets
- Show per-package progress while installing the X/VNC/Chrome stack
- Wire the missing E2EE shared-key login into the web sign-in flow
- Match the virtual display resolution to Chrome's actual window size
- Cache the X/VNC/Chrome install across sign-in attempts, not just the run
- Show E2EE confirmation status and fix locate crashing on stale owner key
- Surface locate failures in the UI instead of a blank result cell
- Add a Clear credentials button and per-key diagnostic status
- Refuse to clear credentials while a sign-in is in progress
- Request the specific owner key version a tracker needs
- Log the full shape of each vault key entry for diagnosis
- Fetch owner key blobs for every version via the real web app's API
- Give the web UI a modern look
- Support multiple cron-scheduled forwarding endpoints per device
- Hide the provision panel once sign-in finishes
- Consolidate default compose to one volume, drop shutdown apt purge
- Add a forwarding log page and make forwarder types pluggable
- Clean up import order, dead code and typing per ruff
- Add CI: ruff lint and a pytest suite covering every webui endpoint
- Only show the fields for the selected forwarding destination
- Throttle and queue every outgoing Google API request
- Send failure notifications through Apprise
- Move persisted config from JSON to YAML
- Replace WEBUI_PASSWORD with HTTP_USER/HTTP_PASSWORD
- Store the forwarding log as a plain .log file, not JSON
- Rename Account page to Config, add persisted throttle/Apprise settings
- Log the full location payload sent, not just the target summary
- Add an Edit as YAML toggle to Forwarding Settings and Config
- Raise on a failed Nova request instead of silently returning None
- Build a real logging framework: docker logs, Apprise, and a UI log page
- Skip data messages meant for a different app instead of decrypting them
- Add temporary diagnostics for the remaining Invalid EC key failures
- Persist the last locate result per device, from any source
- Add a skip-if-stale gate alongside skip-if-close
- Show each phone's last-seen time on the Devices page
- Show last-seen for tags too, from our own locate history
- Add opt-in live battery/WiFi info via Google's real-time push channel
- Drop the global env var gate for live device info
- Encrypt auth.yaml at rest when SECRETS_ENCRYPTION_KEY is set
- Rewrite README around the web app instead of the CLI scripts
- Remove leftover vault key field debug dump (#8)
- Fuse the forwarding log and system log into one Logs page (#9)
- Log app behavior at the right level instead of bare print() (#10)
- Harden browser provisioning against silent stalls (#11)
- Send a browser User-Agent for the live device info requests (#12)
- Handle chooseServer answering with plain JSON, not just base64 (#14)
- Remove the live battery/WiFi feature, it never worked (#17)
- Rework forwarding into a generic templated query builder (#18)
- Add device_alias and drop the per-endpoint device name override (#19)
- Wrap long log detail text instead of widening the whole table (#20)
- Warn against piping raw tokens from the CLI entrypoints
- Log rejected Basic Auth attempts
- Add a Docker HEALTHCHECK
- Publish arm64 images alongside amd64
- Add SECURITY.md
- Add a pre-commit config mirroring CI's ruff check
- Add CONTRIBUTING.md
- Add ARCHITECTURE.md
- Add a pip-audit CI job
- Measure test coverage in CI with an 80% floor on webui/
- Add an advisory mypy check for webui/
- Pin the Docker image's dependencies with a hash-checked lock file
- Escalate repeated forwarding failures instead of only logging each one
- Add a /metrics endpoint
- Add an end-to-end smoke test for the sign-in state machine
- Split forwarding policy out of the cron scheduler
- Split the browser process stack out of the sign-in state machine
- Add self-signed TLS certificate generation
- Wire HTTPS_ENABLED into the Docker entrypoint
- Make the healthcheck HTTPS-aware
- Trim README and add a screenshots section
- Note that shm_size/tmpfs can be commented out after initial sign-in
- Add Unraid Community Applications template
- Raise a clear error on BadAuthentication instead of a bare KeyError
- Move the account-wide throttle out of webui so the CLI gets it too
- Add an actionable hint for Chrome/chromedriver version mismatches
- Rename the app to GoogleFindMyToolsWebUi
- Ignore Auth/auth.yaml
- Make the schedule editor easier to use
- Show next poll time on the Devices page
- Serialize docker-publish.yml runs and switch to registry-based build cache
- Close FcmRegister's session even when checkin/register fails
- Stop cascading resets from a stale MCS reader in _listen()
- Make the web UI usable on phones
- Lay out endpoint request/variables/preview/schedule side by side on wide screens
- Rework the endpoint editor: layout, URL field, query params, presets, save confirmations
- Autosize the endpoint URL field to fit its content
- Add presets for PhoneTrack's other log endpoints
- Split device_name and device_alias into two real values
- Split fix_timestamp into google_timestamp and current_timestamp
- Warn in the logs when a template variable resolves empty
- Keep {{fix_timestamp}} resolving after the google_timestamp rename
- Rename the two Alias fields and fix a misplaced hint
- Clean up the forwarding settings page's YAML view and cron/URL editors
- Leave the device alias field blank until an alias is actually set
- Switch the URL field's highlight overlay to a monospace font
- Color map pins per location and seed them from the last known positions
- Show a loading overlay on the map and color/highlight each location dot
- Default the map link to OpenStreetMap and give it its own column
- Add a live countdown under the Devices table's Next poll time
- Rename the Devices table's "Last seen" column header
- Reword the locate timestamp line from "as of" to "Polled at"
- Add Alias and Endpoints columns to the Devices table
- Backfill map_links for locations saved before that field existed
- Track first-seen time on stored locations to skip re-forwarding duplicates
- Move "Polled at" into its own column, fix a stale-OOB-swap bug
- Make the already-seen forwarding skip a per-endpoint setting
- Add the missing device_list_cache module
- Add most-recent-only forwarding toggle and a Devices page display setting
- Make the Devices and Logs tables sortable and resizable
- Stop logging raw GPS coordinates on every location report
- Redact endpoint URLs in the forwarding failure-escalation log
- Rename _get_secrets_file to stop tripping the sensitive-log scanner
- Redact the webpush secret and push token from the verbose FCM log
- Guard the map marker bookkeeping against prototype pollution
- Escape the method/body-type badges in the endpoint live preview
- Add least-privilege permissions to the lint/test and firmware workflows
- Widescreen and mobile fixes across the whole app
- Give each device one hue and shade its locations by recency
- Drop the auth store path from two log messages entirely
- Switch the map marker bookkeeping from plain objects to Map
- Escape quotes too in escapeHtml, not just angle brackets and &
- Move the AES-ECB suppression comment to the line it needs to be on
- Quantize per-device hue to fixed 30° steps
- Let a blank device alias actually save as blank
- Make the device alias editable from the YAML view too
- Pin line-height on the URL highlight backdrop to match the textarea
- Turn /health into a real readiness check, not just liveness
- Shrink devices page action buttons to icons, fix sound button feedback
- Give the action icon buttons a translucent background
- Highlight URL template variables with text color, not a background tint
- Split endpoint Variables into fix-data vs app-data groups, trim hint copy
- Only save an endpoint's headers/body_type/body when actually set
- Show device type, photo, hardware info and sharing on the Devices page
- Rebuild the endpoint URL field as a real contenteditable, not a fake preview
- Keep {{var}} tokens literal in the URL field, color the fqdn purple
- Actually resolve {{tracker_id}} - it was never in the forwarder's context
- Add a full-size popup for device thumbnails on the Devices page
- Add manufacturer/model/type/image_url variables, plus label_* for the rest
- Let columns be hidden, resized and reordered on the Devices and Logs tables
- Expose status and own_report as forwarder variables
- Add a per-status filter for forwarding
- Add a filter to only forward a tracker's own GPS reports
- Add a minimum-accuracy filter for forwarding
- Hide the per-status filter behind a report type toggle
- Only offer label chips a device actually has data for
- Wire per-device label chips into the settings page
- Prefer real device data in the endpoint request preview
- Stop the report-type filter losing its selection across the YAML view
- Make the report-type filter follow the same rule as its siblings
- Show this device's label chips in the YAML editor too
- Move the accuracy filter up to third in the Filters list
- Stop a settings save from wiping google_name and device_meta
- Log the destination's actual response body for each forward
- Keep the device heading on the fixed Google name, not the alias
- Fill in PhoneTrack's useragent field on the phonetrack preset
- Match the phonetrack preset's useragent value to what's actually live
- Coalesce concurrent locate requests for the same device
- Add status_id forwarding variable with Google's numeric fix-status code
- Add a Staleness page to alert when a device stops reporting new fixes
- Add status_id to the Nextcloud PhoneTrack preset's sat param
- Rename secrets_file to store_path in token_cache._load
- Publish dev branch pushes as a dev-tagged image, not latest
- Generate a fresh request_uuid per call instead of once at import time
- Let key derivation failures raise instead of silently leaving keys as None
- Make spot_request raise on failure instead of silently returning empty bytes
- Remove dead start/stop_sound_request.py scripts
- Extract shared yaml_io helpers, fix non-atomic writes across the 4 YAML stores
- Extract shared line_log_io helpers, fix non-atomic writes across the 2 log stores
- Log the previously-silent exceptions in the VNC websocket relay
- Persist migrated device shapes on load instead of re-migrating forever
- Add test coverage for FMDNCrypto
- Fuse forwarding.yaml, device_locations.yaml and latest_values.yaml into devices.yaml
- Back off exponentially on repeated FCM registration failures
- Bound Apprise notification threads with a small worker pool
- Raise a clear error for a malformed vault byte-array shape
- Reuse ROTATION_PERIOD instead of a duplicated hardcoded 1024
- Preserve the real cause when example_data.json fails to load
- Distinguish network errors from confirmed 404s in the URL scanner
- Rename getOwnerLoopUpLink to get_owner_lookup_link, fix its tuple type hint
- Extract the 3x-duplicated endpoint-state merge in scheduler.py into a helper
- Switch log stores to true append-only writes with amortized compaction
- Collapse config_store.save() into one locked device_store pass
- Move is_mcu_tracker/retrieve_identity_key into SpotApi, breaking the NovaApi<->SpotApi import cycle
- Split webui/routers/settings.py into a thin router plus settings_service.py
- Add test coverage for KeyBackup's pure-logic modules
- Pass httpx.request kwargs explicitly instead of an untyped **dict, fixing 11 mypy errors
- Make mypy blocking in CI now that webui/ is clean
- Add debug export button to Config page
- Support SEMANTIC Find My Network locations
- add missing py7zr to requirements.lock
- add lock-freshness CI job to catch missing lock updates
- expose is_semantic and semantic_name as forwarding template variables
- Add Firmware page: server-side ESP32 builder + in-browser WebSerial flasher
- add semantic readings to the filter by report type gate
- add changelog
- Revert "add changelog"
- show the build branch in the footer
- don't crash the whole device list on an unrecognized SpotDeviceType
- map SpotDeviceType 27 to luggage
- don't crash location decoding on an unrecognized Status value either
- firmware builder: custom device name, adv interval, TX power, tracking flag
- add type_id alongside device_type, same as status/status_id
- firmware builder is done, move it out of TODO into Features
- semantic mapping: add per-entry full/partial match toggle
- semantic mapping: make partial match case-insensitive
- firmware builder: fetch and install ESP-IDF on demand instead of requiring it preinstalled
- add ESP-IDF's actual Linux build prerequisites to the image
- stop running set-target for esp32, it was silently disabling BT
- let the register form customize the tracker identity sent to google
- add experimental toggle to stop corrupting the EIK sent to Google on registration
- verify connected chip matches built firmware before flashing
- add device console: reboot into bootloader or normal mode with live serial log
- expand css tokens: spacing/type scale, radius-lg, radius-pill, tint variables
- stop hardcoding error color and display:none, use existing classes
- pull the columns-menu popover style into a shared class
- group settings pages under one nav menu
- highlight the active nav item and open its group
- add a self-hosted svg icon sprite and icon macro
- swap device locate/sound icons and status glyphs to svg
- swap remove/close glyphs to svg across settings, config, and the device photo modal
- swap remaining warning/saved/construction glyphs to svg
- swap table sort arrows and column drag handle to svg icons
- make the unsaved-changes dot a real element instead of css content
- visual refresh: type scale, spacing, radii and shadows on shared components
- polish devices page layout
- polish firmware page layout
- polish settings page layout
- polish staleness page layout
- polish logs page layout
- polish config page layout
- update stale comments referencing the old x glyph as icon references
- remove the under-construction banner from the firmware page
- revert svg icons back to emoji, icons didn't size right in buttons
- let devices actions buttons wrap instead of overflowing
- de-collapse the settings nav menu back into flat links
- throttle device console log to one DOM write per frame
- add Connect button to device console
- add Disconnect button to device console
- add identity presets to the Register form
- add bootleg airtag joke preset to registration presets
- add build presets to the Advanced flash section
- filter the WebSerial port picker to known ESP32 USB-serial chips
- add keep track toggle and status panel to the Register form
- force a real cache check on the build-sha env layer
- self-heal interrupted dpkg state before installing the browser stack
- annotate status/extra in resolve_tracked_status for mypy
- kill apt-get install only when it goes quiet, not just slow
- log timing and full output around apt-get/dpkg steps
- Add demo mode (DEMO_MODE=1) for a public-showcase instance

## v0.8.1 (2026-08-14)

### Changes

- Quantize per-device hue to fixed 30° steps

## v0.8.0 (2026-08-13)

### Fixes

- Fix unsaved-changes banner not clearing and add a Revert button
- Fix URL field highlight boxes drifting out of alignment with the text
- Fix ruff import block formatting in auth router

### Docs

- Document and suppress the AES-ECB false positive in EID generation

### Changes

- Autosize the endpoint URL field to fit its content
- Add presets for PhoneTrack's other log endpoints
- Split device_name and device_alias into two real values
- Split fix_timestamp into google_timestamp and current_timestamp
- Warn in the logs when a template variable resolves empty
- Keep {{fix_timestamp}} resolving after the google_timestamp rename
- Rename the two Alias fields and fix a misplaced hint
- Clean up the forwarding settings page's YAML view and cron/URL editors
- Leave the device alias field blank until an alias is actually set
- Switch the URL field's highlight overlay to a monospace font
- Color map pins per location and seed them from the last known positions
- Show a loading overlay on the map and color/highlight each location dot
- Default the map link to OpenStreetMap and give it its own column
- Add a live countdown under the Devices table's Next poll time
- Rename the Devices table's "Last seen" column header
- Reword the locate timestamp line from "as of" to "Polled at"
- Add Alias and Endpoints columns to the Devices table
- Backfill map_links for locations saved before that field existed
- Track first-seen time on stored locations to skip re-forwarding duplicates
- Move "Polled at" into its own column, fix a stale-OOB-swap bug
- Make the already-seen forwarding skip a per-endpoint setting
- Add the missing device_list_cache module
- Add most-recent-only forwarding toggle and a Devices page display setting
- Make the Devices and Logs tables sortable and resizable
- Stop logging raw GPS coordinates on every location report
- Redact endpoint URLs in the forwarding failure-escalation log
- Rename _get_secrets_file to stop tripping the sensitive-log scanner
- Redact the webpush secret and push token from the verbose FCM log
- Guard the map marker bookkeeping against prototype pollution
- Escape the method/body-type badges in the endpoint live preview
- Add least-privilege permissions to the lint/test and firmware workflows
- Widescreen and mobile fixes across the whole app
- Give each device one hue and shade its locations by recency
- Drop the auth store path from two log messages entirely
- Switch the map marker bookkeeping from plain objects to Map
- Escape quotes too in escapeHtml, not just angle brackets and &
- Move the AES-ECB suppression comment to the line it needs to be on

## v0.7.0 (2026-08-12)

### Fixes

- Fix FcmPushClient crash when stop() runs before start()
- Fix fieldset/legend overflow surviving the mobile responsive pass
- Fix thread-pool starvation from the query throttle
- Fix a race that could start two competing FCM listeners

### Changes

- Raise a clear error on BadAuthentication instead of a bare KeyError
- Move the account-wide throttle out of webui so the CLI gets it too
- Add an actionable hint for Chrome/chromedriver version mismatches
- Rename the app to GoogleFindMyToolsWebUi
- Ignore Auth/auth.yaml
- Make the schedule editor easier to use
- Show next poll time on the Devices page
- Serialize docker-publish.yml runs and switch to registry-based build cache
- Close FcmRegister's session even when checkin/register fails
- Stop cascading resets from a stale MCS reader in _listen()
- Make the web UI usable on phones
- Lay out endpoint request/variables/preview/schedule side by side on wide screens
- Rework the endpoint editor: layout, URL field, query params, presets, save confirmations

## v0.6.1 (2026-08-11)

### Fixes

- Fix Unraid template to match the current Community Apps schema

## v0.6.0 (2026-08-10)

### Fixes

- Fix the squashed nav logo and add a build-info footer

### Docs

- Document the self-signed HTTPS option
- Add the logo to the README, web UI, and favicon
- Update README with screenshots
- Add a TODO section to the README

### Changes

- Add self-signed TLS certificate generation
- Wire HTTPS_ENABLED into the Docker entrypoint
- Make the healthcheck HTTPS-aware
- Trim README and add a screenshots section
- Note that shm_size/tmpfs can be commented out after initial sign-in
- Add Unraid Community Applications template

## v0.5.0 (2026-08-09)

### Fixes

- Fix live info long-poll: real deadline, incremental match check (#15)

### Docs

- Document SECRETS_ENCRYPTION_KEY backup and that /docs is auth-gated too

### Changes

- Handle chooseServer answering with plain JSON, not just base64 (#14)
- Remove the live battery/WiFi feature, it never worked (#17)
- Rework forwarding into a generic templated query builder (#18)
- Add device_alias and drop the per-endpoint device name override (#19)
- Wrap long log detail text instead of widening the whole table (#20)
- Warn against piping raw tokens from the CLI entrypoints
- Log rejected Basic Auth attempts
- Add a Docker HEALTHCHECK
- Publish arm64 images alongside amd64
- Add SECURITY.md
- Add a pre-commit config mirroring CI's ruff check
- Add CONTRIBUTING.md
- Add ARCHITECTURE.md
- Add a pip-audit CI job
- Measure test coverage in CI with an 80% floor on webui/
- Add an advisory mypy check for webui/
- Pin the Docker image's dependencies with a hash-checked lock file
- Escalate repeated forwarding failures instead of only logging each one
- Add a /metrics endpoint
- Add an end-to-end smoke test for the sign-in state machine
- Split forwarding policy out of the cron scheduler
- Split the browser process stack out of the sign-in state machine

## v0.4.0 (2026-08-08)

### Fixes

- Fix the image's baked-in GFMT_SECRETS_DIR default
- Fix FdrFJe extraction for live device info - it's a quoted string (#13)

### Changes

- Add opt-in live battery/WiFi info via Google's real-time push channel
- Drop the global env var gate for live device info
- Encrypt auth.yaml at rest when SECRETS_ENCRYPTION_KEY is set
- Rewrite README around the web app instead of the CLI scripts
- Remove leftover vault key field debug dump (#8)
- Fuse the forwarding log and system log into one Logs page (#9)
- Log app behavior at the right level instead of bare print() (#10)
- Harden browser provisioning against silent stalls (#11)
- Send a browser User-Agent for the live device info requests (#12)

## v0.3.0 (2026-08-07)

### Fixes

- Fix pytest not finding webui/tests packages in CI
- Fix settings save duplicating the page, add aliases, skip-if-close, send now
- Fix FCM push client crashing on unpadded base64 crypto-key/salt
- Fix crypto-key/encryption headers with extra ;-separated parameters

### Changes

- Throttle and queue every outgoing Google API request
- Send failure notifications through Apprise
- Move persisted config from JSON to YAML
- Replace WEBUI_PASSWORD with HTTP_USER/HTTP_PASSWORD
- Store the forwarding log as a plain .log file, not JSON
- Rename Account page to Config, add persisted throttle/Apprise settings
- Log the full location payload sent, not just the target summary
- Add an Edit as YAML toggle to Forwarding Settings and Config
- Raise on a failed Nova request instead of silently returning None
- Build a real logging framework: docker logs, Apprise, and a UI log page
- Skip data messages meant for a different app instead of decrypting them
- Add temporary diagnostics for the remaining Invalid EC key failures
- Persist the last locate result per device, from any source
- Add a skip-if-stale gate alongside skip-if-close
- Show each phone's last-seen time on the Devices page
- Show last-seen for tags too, from our own locate history

## v0.2.0 (2026-08-06)

### Fixes

- Fix shared key retrieval always returning the oldest vault epoch
- Fix the add endpoint button doing nothing

### Changes

- Add a Clear credentials button and per-key diagnostic status
- Refuse to clear credentials while a sign-in is in progress
- Request the specific owner key version a tracker needs
- Log the full shape of each vault key entry for diagnosis
- Fetch owner key blobs for every version via the real web app's API
- Give the web UI a modern look
- Support multiple cron-scheduled forwarding endpoints per device
- Hide the provision panel once sign-in finishes
- Consolidate default compose to one volume, drop shutdown apt purge
- Add a forwarding log page and make forwarder types pluggable
- Clean up import order, dead code and typing per ruff
- Add CI: ruff lint and a pytest suite covering every webui endpoint
- Only show the fields for the selected forwarding destination

## v0.1.0 (2026-08-05)

### Fixes

- Fix Chrome failing to launch from the tmpfs browser mount

### Docs

- Document the shutdown-time cleanup timing and grace period

### Changes

- Install Chrome's shared library deps for the ephemeral browser login
- Make sign-in status messages explicit about what happened
- Keep sign-in progress synced across refreshes and dropped sockets
- Show per-package progress while installing the X/VNC/Chrome stack
- Wire the missing E2EE shared-key login into the web sign-in flow
- Match the virtual display resolution to Chrome's actual window size
- Cache the X/VNC/Chrome install across sign-in attempts, not just the run
- Show E2EE confirmation status and fix locate crashing on stale owner key
- Surface locate failures in the UI instead of a blank result cell

## v0.0.0 (2026-08-02)

Fork of [leonboe1/GoogleFindMyTools](https://github.com/leonboe1/GoogleFindMyTools) with a local web UI that forwards tracker locations to Traccar or PhoneTrack, in one Docker container.

