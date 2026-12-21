from ProtoDecoders import Common_pb2 as _Common_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import Any as _Any, ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class DeviceType(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    UNKNOWN_DEVICE_TYPE: _ClassVar[DeviceType]
    ANDROID_DEVICE: _ClassVar[DeviceType]
    SPOT_DEVICE: _ClassVar[DeviceType]
    TEST_DEVICE_TYPE: _ClassVar[DeviceType]
    AUTO_DEVICE: _ClassVar[DeviceType]
    FASTPAIR_DEVICE: _ClassVar[DeviceType]
    SUPERVISED_ANDROID_DEVICE: _ClassVar[DeviceType]

class SpotContributorType(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    FMDN_DISABLED_DEFAULT: _ClassVar[SpotContributorType]
    FMDN_CONTRIBUTOR_HIGH_TRAFFIC: _ClassVar[SpotContributorType]
    FMDN_CONTRIBUTOR_ALL_LOCATIONS: _ClassVar[SpotContributorType]
    FMDN_HIGH_TRAFFIC: _ClassVar[SpotContributorType]
    FMDN_ALL_LOCATIONS: _ClassVar[SpotContributorType]

class DeviceComponent(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    DEVICE_COMPONENT_UNSPECIFIED: _ClassVar[DeviceComponent]
    DEVICE_COMPONENT_RIGHT: _ClassVar[DeviceComponent]
    DEVICE_COMPONENT_LEFT: _ClassVar[DeviceComponent]
    DEVICE_COMPONENT_CASE: _ClassVar[DeviceComponent]

class IdentifierInformationType(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    IDENTIFIER_UNKNOWN: _ClassVar[IdentifierInformationType]
    IDENTIFIER_ANDROID: _ClassVar[IdentifierInformationType]
    IDENTIFIER_SPOT: _ClassVar[IdentifierInformationType]
    IDENTIFIER_FASTPAIR: _ClassVar[IdentifierInformationType]

class SpotDeviceType(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    DEVICE_TYPE_UNKNOWN: _ClassVar[SpotDeviceType]
    DEVICE_TYPE_BEACON: _ClassVar[SpotDeviceType]
    DEVICE_TYPE_HEADPHONES: _ClassVar[SpotDeviceType]
    DEVICE_TYPE_KEYS: _ClassVar[SpotDeviceType]
    DEVICE_TYPE_WATCH: _ClassVar[SpotDeviceType]
    DEVICE_TYPE_WALLET: _ClassVar[SpotDeviceType]
    DEVICE_TYPE_BAG: _ClassVar[SpotDeviceType]
    DEVICE_TYPE_LAPTOP: _ClassVar[SpotDeviceType]
    DEVICE_TYPE_CAR: _ClassVar[SpotDeviceType]
    DEVICE_TYPE_REMOTE_CONTROL: _ClassVar[SpotDeviceType]
    DEVICE_TYPE_BADGE: _ClassVar[SpotDeviceType]
    DEVICE_TYPE_BIKE: _ClassVar[SpotDeviceType]
    DEVICE_TYPE_CAMERA: _ClassVar[SpotDeviceType]
    DEVICE_TYPE_CAT: _ClassVar[SpotDeviceType]
    DEVICE_TYPE_CHARGER: _ClassVar[SpotDeviceType]
    DEVICE_TYPE_CLOTHING: _ClassVar[SpotDeviceType]
    DEVICE_TYPE_DOG: _ClassVar[SpotDeviceType]
    DEVICE_TYPE_NOTEBOOK: _ClassVar[SpotDeviceType]
    DEVICE_TYPE_PASSPORT: _ClassVar[SpotDeviceType]
    DEVICE_TYPE_PHONE: _ClassVar[SpotDeviceType]
    DEVICE_TYPE_SPEAKER: _ClassVar[SpotDeviceType]
    DEVICE_TYPE_TABLET: _ClassVar[SpotDeviceType]
    DEVICE_TYPE_TOY: _ClassVar[SpotDeviceType]
    DEVICE_TYPE_UMBRELLA: _ClassVar[SpotDeviceType]
    DEVICE_TYPE_STYLUS: _ClassVar[SpotDeviceType]
    DEVICE_TYPE_EARBUDS: _ClassVar[SpotDeviceType]
    DEVICE_TYPE_LUGGAGE: _ClassVar[SpotDeviceType]
UNKNOWN_DEVICE_TYPE: DeviceType
ANDROID_DEVICE: DeviceType
SPOT_DEVICE: DeviceType
TEST_DEVICE_TYPE: DeviceType
AUTO_DEVICE: DeviceType
FASTPAIR_DEVICE: DeviceType
SUPERVISED_ANDROID_DEVICE: DeviceType
FMDN_DISABLED_DEFAULT: SpotContributorType
FMDN_CONTRIBUTOR_HIGH_TRAFFIC: SpotContributorType
FMDN_CONTRIBUTOR_ALL_LOCATIONS: SpotContributorType
FMDN_HIGH_TRAFFIC: SpotContributorType
FMDN_ALL_LOCATIONS: SpotContributorType
DEVICE_COMPONENT_UNSPECIFIED: DeviceComponent
DEVICE_COMPONENT_RIGHT: DeviceComponent
DEVICE_COMPONENT_LEFT: DeviceComponent
DEVICE_COMPONENT_CASE: DeviceComponent
IDENTIFIER_UNKNOWN: IdentifierInformationType
IDENTIFIER_ANDROID: IdentifierInformationType
IDENTIFIER_SPOT: IdentifierInformationType
IDENTIFIER_FASTPAIR: IdentifierInformationType
DEVICE_TYPE_UNKNOWN: SpotDeviceType
DEVICE_TYPE_BEACON: SpotDeviceType
DEVICE_TYPE_HEADPHONES: SpotDeviceType
DEVICE_TYPE_KEYS: SpotDeviceType
DEVICE_TYPE_WATCH: SpotDeviceType
DEVICE_TYPE_WALLET: SpotDeviceType
DEVICE_TYPE_BAG: SpotDeviceType
DEVICE_TYPE_LAPTOP: SpotDeviceType
DEVICE_TYPE_CAR: SpotDeviceType
DEVICE_TYPE_REMOTE_CONTROL: SpotDeviceType
DEVICE_TYPE_BADGE: SpotDeviceType
DEVICE_TYPE_BIKE: SpotDeviceType
DEVICE_TYPE_CAMERA: SpotDeviceType
DEVICE_TYPE_CAT: SpotDeviceType
DEVICE_TYPE_CHARGER: SpotDeviceType
DEVICE_TYPE_CLOTHING: SpotDeviceType
DEVICE_TYPE_DOG: SpotDeviceType
DEVICE_TYPE_NOTEBOOK: SpotDeviceType
DEVICE_TYPE_PASSPORT: SpotDeviceType
DEVICE_TYPE_PHONE: SpotDeviceType
DEVICE_TYPE_SPEAKER: SpotDeviceType
DEVICE_TYPE_TABLET: SpotDeviceType
DEVICE_TYPE_TOY: SpotDeviceType
DEVICE_TYPE_UMBRELLA: SpotDeviceType
DEVICE_TYPE_STYLUS: SpotDeviceType
DEVICE_TYPE_EARBUDS: SpotDeviceType
DEVICE_TYPE_LUGGAGE: SpotDeviceType

class GetEidInfoForE2eeDevicesResponse(_message.Message):
    __slots__ = ("encryptedOwnerKeyAndMetadata",)
    ENCRYPTEDOWNERKEYANDMETADATA_FIELD_NUMBER: _ClassVar[int]
    encryptedOwnerKeyAndMetadata: EncryptedOwnerKeyAndMetadata
    def __init__(self, encryptedOwnerKeyAndMetadata: _Optional[_Union[EncryptedOwnerKeyAndMetadata, _Mapping[_Any, _Any]]] = ...) -> None: ...

class EncryptedOwnerKeyAndMetadata(_message.Message):
    __slots__ = ("encryptedOwnerKey", "ownerKeyVersion", "securityDomain")
    ENCRYPTEDOWNERKEY_FIELD_NUMBER: _ClassVar[int]
    OWNERKEYVERSION_FIELD_NUMBER: _ClassVar[int]
    SECURITYDOMAIN_FIELD_NUMBER: _ClassVar[int]
    encryptedOwnerKey: bytes
    ownerKeyVersion: int
    securityDomain: str
    def __init__(self, encryptedOwnerKey: _Optional[bytes] = ..., ownerKeyVersion: _Optional[int] = ..., securityDomain: _Optional[str] = ...) -> None: ...

class DevicesList(_message.Message):
    __slots__ = ("deviceMetadata",)
    DEVICEMETADATA_FIELD_NUMBER: _ClassVar[int]
    deviceMetadata: _containers.RepeatedCompositeFieldContainer[DeviceMetadata]
    def __init__(self, deviceMetadata: _Optional[_Iterable[_Union[DeviceMetadata, _Mapping[_Any, _Any]]]] = ...) -> None: ...

class DevicesListRequest(_message.Message):
    __slots__ = ("deviceListRequestPayload",)
    DEVICELISTREQUESTPAYLOAD_FIELD_NUMBER: _ClassVar[int]
    deviceListRequestPayload: DevicesListRequestPayload
    def __init__(self, deviceListRequestPayload: _Optional[_Union[DevicesListRequestPayload, _Mapping[_Any, _Any]]] = ...) -> None: ...

class DevicesListRequestPayload(_message.Message):
    __slots__ = ("type", "id")
    TYPE_FIELD_NUMBER: _ClassVar[int]
    ID_FIELD_NUMBER: _ClassVar[int]
    type: DeviceType
    id: str
    def __init__(self, type: _Optional[_Union[DeviceType, str]] = ..., id: _Optional[str] = ...) -> None: ...

class ExecuteActionRequest(_message.Message):
    __slots__ = ("scope", "action", "requestMetadata")
    SCOPE_FIELD_NUMBER: _ClassVar[int]
    ACTION_FIELD_NUMBER: _ClassVar[int]
    REQUESTMETADATA_FIELD_NUMBER: _ClassVar[int]
    scope: ExecuteActionScope
    action: ExecuteActionType
    requestMetadata: ExecuteActionRequestMetadata
    def __init__(self, scope: _Optional[_Union[ExecuteActionScope, _Mapping[_Any, _Any]]] = ..., action: _Optional[_Union[ExecuteActionType, _Mapping[_Any, _Any]]] = ..., requestMetadata: _Optional[_Union[ExecuteActionRequestMetadata, _Mapping[_Any, _Any]]] = ...) -> None: ...

class ExecuteActionRequestMetadata(_message.Message):
    __slots__ = ("type", "requestUuid", "fmdClientUuid", "gcmRegistrationId", "unknown")
    TYPE_FIELD_NUMBER: _ClassVar[int]
    REQUESTUUID_FIELD_NUMBER: _ClassVar[int]
    FMDCLIENTUUID_FIELD_NUMBER: _ClassVar[int]
    GCMREGISTRATIONID_FIELD_NUMBER: _ClassVar[int]
    UNKNOWN_FIELD_NUMBER: _ClassVar[int]
    type: DeviceType
    requestUuid: str
    fmdClientUuid: str
    gcmRegistrationId: GcmCloudMessagingIdProtobuf
    unknown: bool
    def __init__(self, type: _Optional[_Union[DeviceType, str]] = ..., requestUuid: _Optional[str] = ..., fmdClientUuid: _Optional[str] = ..., gcmRegistrationId: _Optional[_Union[GcmCloudMessagingIdProtobuf, _Mapping[_Any, _Any]]] = ..., unknown: _Optional[bool] = ...) -> None: ...

class GcmCloudMessagingIdProtobuf(_message.Message):
    __slots__ = ("id",)
    ID_FIELD_NUMBER: _ClassVar[int]
    id: str
    def __init__(self, id: _Optional[str] = ...) -> None: ...

class ExecuteActionType(_message.Message):
    __slots__ = ("phoneRing", "phoneLocate", "phoneStopRing", "locateTracker", "startSound", "stopSound")
    PHONERING_FIELD_NUMBER: _ClassVar[int]
    PHONELOCATE_FIELD_NUMBER: _ClassVar[int]
    PHONESTOPRING_FIELD_NUMBER: _ClassVar[int]
    LOCATETRACKER_FIELD_NUMBER: _ClassVar[int]
    STARTSOUND_FIELD_NUMBER: _ClassVar[int]
    STOPSOUND_FIELD_NUMBER: _ClassVar[int]
    phoneRing: ExecuteActionPhoneAction
    phoneLocate: ExecuteActionPhoneLocate
    phoneStopRing: ExecuteActionPhoneAction
    locateTracker: ExecuteActionLocateTrackerType
    startSound: ExecuteActionSoundType
    stopSound: ExecuteActionSoundType
    def __init__(self, phoneRing: _Optional[_Union[ExecuteActionPhoneAction, _Mapping[_Any, _Any]]] = ..., phoneLocate: _Optional[_Union[ExecuteActionPhoneLocate, _Mapping[_Any, _Any]]] = ..., phoneStopRing: _Optional[_Union[ExecuteActionPhoneAction, _Mapping[_Any, _Any]]] = ..., locateTracker: _Optional[_Union[ExecuteActionLocateTrackerType, _Mapping[_Any, _Any]]] = ..., startSound: _Optional[_Union[ExecuteActionSoundType, _Mapping[_Any, _Any]]] = ..., stopSound: _Optional[_Union[ExecuteActionSoundType, _Mapping[_Any, _Any]]] = ...) -> None: ...

class ExecuteActionPhoneAction(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class ExecuteActionPhoneLocate(_message.Message):
    __slots__ = ("key",)
    KEY_FIELD_NUMBER: _ClassVar[int]
    key: bytes
    def __init__(self, key: _Optional[bytes] = ...) -> None: ...

class ExecuteActionLocateTrackerType(_message.Message):
    __slots__ = ("lastHighTrafficEnablingTime", "contributorType")
    LASTHIGHTRAFFICENABLINGTIME_FIELD_NUMBER: _ClassVar[int]
    CONTRIBUTORTYPE_FIELD_NUMBER: _ClassVar[int]
    lastHighTrafficEnablingTime: _Common_pb2.Time
    contributorType: SpotContributorType
    def __init__(self, lastHighTrafficEnablingTime: _Optional[_Union[_Common_pb2.Time, _Mapping[_Any, _Any]]] = ..., contributorType: _Optional[_Union[SpotContributorType, str]] = ...) -> None: ...

class ExecuteActionSoundType(_message.Message):
    __slots__ = ("component",)
    COMPONENT_FIELD_NUMBER: _ClassVar[int]
    component: DeviceComponent
    def __init__(self, component: _Optional[_Union[DeviceComponent, str]] = ...) -> None: ...

class ExecuteActionScope(_message.Message):
    __slots__ = ("phone", "type", "device")
    PHONE_FIELD_NUMBER: _ClassVar[int]
    TYPE_FIELD_NUMBER: _ClassVar[int]
    DEVICE_FIELD_NUMBER: _ClassVar[int]
    phone: PhoneInformation
    type: DeviceType
    device: ExecuteActionDeviceIdentifier
    def __init__(self, phone: _Optional[_Union[PhoneInformation, _Mapping[_Any, _Any]]] = ..., type: _Optional[_Union[DeviceType, str]] = ..., device: _Optional[_Union[ExecuteActionDeviceIdentifier, _Mapping[_Any, _Any]]] = ...) -> None: ...

class ExecuteActionDeviceIdentifier(_message.Message):
    __slots__ = ("canonicId",)
    CANONICID_FIELD_NUMBER: _ClassVar[int]
    canonicId: CanonicId
    def __init__(self, canonicId: _Optional[_Union[CanonicId, _Mapping[_Any, _Any]]] = ...) -> None: ...

class DeviceUpdate(_message.Message):
    __slots__ = ("fcmMetadata", "deviceMetadata", "requestMetadata")
    FCMMETADATA_FIELD_NUMBER: _ClassVar[int]
    DEVICEMETADATA_FIELD_NUMBER: _ClassVar[int]
    REQUESTMETADATA_FIELD_NUMBER: _ClassVar[int]
    fcmMetadata: ExecuteActionRequestMetadata
    deviceMetadata: DeviceMetadata
    requestMetadata: RequestMetadata
    def __init__(self, fcmMetadata: _Optional[_Union[ExecuteActionRequestMetadata, _Mapping[_Any, _Any]]] = ..., deviceMetadata: _Optional[_Union[DeviceMetadata, _Mapping[_Any, _Any]]] = ..., requestMetadata: _Optional[_Union[RequestMetadata, _Mapping[_Any, _Any]]] = ...) -> None: ...

class DeviceMetadata(_message.Message):
    __slots__ = ("identifierInformation", "supportedActions", "hardwareInfo", "information", "userDefinedDeviceName", "imageInformation", "fastPairInformation")
    IDENTIFIERINFORMATION_FIELD_NUMBER: _ClassVar[int]
    SUPPORTEDACTIONS_FIELD_NUMBER: _ClassVar[int]
    HARDWAREINFO_FIELD_NUMBER: _ClassVar[int]
    INFORMATION_FIELD_NUMBER: _ClassVar[int]
    USERDEFINEDDEVICENAME_FIELD_NUMBER: _ClassVar[int]
    IMAGEINFORMATION_FIELD_NUMBER: _ClassVar[int]
    FASTPAIRINFORMATION_FIELD_NUMBER: _ClassVar[int]
    identifierInformation: IdentitfierInformation
    supportedActions: _containers.RepeatedScalarFieldContainer[bytes]
    hardwareInfo: DeviceHardwareInfo
    information: DeviceInformation
    userDefinedDeviceName: str
    imageInformation: ImageInformation
    fastPairInformation: bytes
    def __init__(self, identifierInformation: _Optional[_Union[IdentitfierInformation, _Mapping[_Any, _Any]]] = ..., supportedActions: _Optional[_Iterable[bytes]] = ..., hardwareInfo: _Optional[_Union[DeviceHardwareInfo, _Mapping[_Any, _Any]]] = ..., information: _Optional[_Union[DeviceInformation, _Mapping[_Any, _Any]]] = ..., userDefinedDeviceName: _Optional[str] = ..., imageInformation: _Optional[_Union[ImageInformation, _Mapping[_Any, _Any]]] = ..., fastPairInformation: _Optional[bytes] = ...) -> None: ...

class FastPairRecord(_message.Message):
    __slots__ = ("information",)
    INFORMATION_FIELD_NUMBER: _ClassVar[int]
    information: DeviceInformation
    def __init__(self, information: _Optional[_Union[DeviceInformation, _Mapping[_Any, _Any]]] = ...) -> None: ...

class SupportedAction(_message.Message):
    __slots__ = ("type",)
    TYPE_FIELD_NUMBER: _ClassVar[int]
    type: bytes
    def __init__(self, type: _Optional[bytes] = ...) -> None: ...

class DeviceHardwareInfo(_message.Message):
    __slots__ = ("registrationTime", "model", "manufacturer", "codename", "carrier", "imei", "lastSeenTime", "wifi", "sim", "battery", "encryptedLocation")
    REGISTRATIONTIME_FIELD_NUMBER: _ClassVar[int]
    MODEL_FIELD_NUMBER: _ClassVar[int]
    MANUFACTURER_FIELD_NUMBER: _ClassVar[int]
    CODENAME_FIELD_NUMBER: _ClassVar[int]
    CARRIER_FIELD_NUMBER: _ClassVar[int]
    IMEI_FIELD_NUMBER: _ClassVar[int]
    LASTSEENTIME_FIELD_NUMBER: _ClassVar[int]
    WIFI_FIELD_NUMBER: _ClassVar[int]
    SIM_FIELD_NUMBER: _ClassVar[int]
    BATTERY_FIELD_NUMBER: _ClassVar[int]
    ENCRYPTEDLOCATION_FIELD_NUMBER: _ClassVar[int]
    registrationTime: _Common_pb2.Time
    model: str
    manufacturer: str
    codename: str
    carrier: str
    imei: str
    lastSeenTime: _Common_pb2.Time
    wifi: PhoneWifiInformation
    sim: PhoneSimInformation
    battery: PhoneBatteryInformation
    encryptedLocation: PhoneLocationEnvelope
    def __init__(self, registrationTime: _Optional[_Union[_Common_pb2.Time, _Mapping[_Any, _Any]]] = ..., model: _Optional[str] = ..., manufacturer: _Optional[str] = ..., codename: _Optional[str] = ..., carrier: _Optional[str] = ..., imei: _Optional[str] = ..., lastSeenTime: _Optional[_Union[_Common_pb2.Time, _Mapping[_Any, _Any]]] = ..., wifi: _Optional[_Union[PhoneWifiInformation, _Mapping[_Any, _Any]]] = ..., sim: _Optional[_Union[PhoneSimInformation, _Mapping[_Any, _Any]]] = ..., battery: _Optional[_Union[PhoneBatteryInformation, _Mapping[_Any, _Any]]] = ..., encryptedLocation: _Optional[_Union[PhoneLocationEnvelope, _Mapping[_Any, _Any]]] = ...) -> None: ...

class PhoneWifiInformation(_message.Message):
    __slots__ = ("ssid",)
    SSID_FIELD_NUMBER: _ClassVar[int]
    ssid: bytes
    def __init__(self, ssid: _Optional[bytes] = ...) -> None: ...

class PhoneSimInformation(_message.Message):
    __slots__ = ("displayName",)
    DISPLAYNAME_FIELD_NUMBER: _ClassVar[int]
    displayName: bytes
    def __init__(self, displayName: _Optional[bytes] = ...) -> None: ...

class PhoneBatteryInformation(_message.Message):
    __slots__ = ("level",)
    LEVEL_FIELD_NUMBER: _ClassVar[int]
    level: int
    def __init__(self, level: _Optional[int] = ...) -> None: ...

class PhoneLocationEnvelope(_message.Message):
    __slots__ = ("encrypted", "time")
    ENCRYPTED_FIELD_NUMBER: _ClassVar[int]
    TIME_FIELD_NUMBER: _ClassVar[int]
    encrypted: PhoneLocationCipher
    time: _Common_pb2.Time
    def __init__(self, encrypted: _Optional[_Union[PhoneLocationCipher, _Mapping[_Any, _Any]]] = ..., time: _Optional[_Union[_Common_pb2.Time, _Mapping[_Any, _Any]]] = ...) -> None: ...

class PhoneLocationCipher(_message.Message):
    __slots__ = ("ciphertext", "iv")
    CIPHERTEXT_FIELD_NUMBER: _ClassVar[int]
    IV_FIELD_NUMBER: _ClassVar[int]
    ciphertext: bytes
    iv: bytes
    def __init__(self, ciphertext: _Optional[bytes] = ..., iv: _Optional[bytes] = ...) -> None: ...

class PhoneLocationPlaintext(_message.Message):
    __slots__ = ("position", "accuracyMeters")
    POSITION_FIELD_NUMBER: _ClassVar[int]
    ACCURACYMETERS_FIELD_NUMBER: _ClassVar[int]
    position: PhoneLocationPosition
    accuracyMeters: float
    def __init__(self, position: _Optional[_Union[PhoneLocationPosition, _Mapping[_Any, _Any]]] = ..., accuracyMeters: _Optional[float] = ...) -> None: ...

class PhoneLocationPosition(_message.Message):
    __slots__ = ("latitude", "longitude")
    LATITUDE_FIELD_NUMBER: _ClassVar[int]
    LONGITUDE_FIELD_NUMBER: _ClassVar[int]
    latitude: float
    longitude: float
    def __init__(self, latitude: _Optional[float] = ..., longitude: _Optional[float] = ...) -> None: ...

class ImageInformation(_message.Message):
    __slots__ = ("imageUrl",)
    IMAGEURL_FIELD_NUMBER: _ClassVar[int]
    imageUrl: str
    def __init__(self, imageUrl: _Optional[str] = ...) -> None: ...

class IdentitfierInformation(_message.Message):
    __slots__ = ("phoneInformation", "type", "canonicIds", "fastPairInformation")
    PHONEINFORMATION_FIELD_NUMBER: _ClassVar[int]
    TYPE_FIELD_NUMBER: _ClassVar[int]
    CANONICIDS_FIELD_NUMBER: _ClassVar[int]
    FASTPAIRINFORMATION_FIELD_NUMBER: _ClassVar[int]
    phoneInformation: PhoneInformation
    type: IdentifierInformationType
    canonicIds: CanonicIds
    fastPairInformation: bytes
    def __init__(self, phoneInformation: _Optional[_Union[PhoneInformation, _Mapping[_Any, _Any]]] = ..., type: _Optional[_Union[IdentifierInformationType, str]] = ..., canonicIds: _Optional[_Union[CanonicIds, _Mapping[_Any, _Any]]] = ..., fastPairInformation: _Optional[bytes] = ...) -> None: ...

class FastPairIdentifier(_message.Message):
    __slots__ = ("canonicIds",)
    CANONICIDS_FIELD_NUMBER: _ClassVar[int]
    canonicIds: CanonicIds
    def __init__(self, canonicIds: _Optional[_Union[CanonicIds, _Mapping[_Any, _Any]]] = ...) -> None: ...

class PhoneInformation(_message.Message):
    __slots__ = ("androidId", "canonicIds")
    ANDROIDID_FIELD_NUMBER: _ClassVar[int]
    CANONICIDS_FIELD_NUMBER: _ClassVar[int]
    androidId: int
    canonicIds: CanonicIds
    def __init__(self, androidId: _Optional[int] = ..., canonicIds: _Optional[_Union[CanonicIds, _Mapping[_Any, _Any]]] = ...) -> None: ...

class CanonicIds(_message.Message):
    __slots__ = ("canonicId",)
    CANONICID_FIELD_NUMBER: _ClassVar[int]
    canonicId: _containers.RepeatedCompositeFieldContainer[CanonicId]
    def __init__(self, canonicId: _Optional[_Iterable[_Union[CanonicId, _Mapping[_Any, _Any]]]] = ...) -> None: ...

class CanonicId(_message.Message):
    __slots__ = ("id",)
    ID_FIELD_NUMBER: _ClassVar[int]
    id: str
    def __init__(self, id: _Optional[str] = ...) -> None: ...

class DeviceInformation(_message.Message):
    __slots__ = ("deviceRegistration", "locationInformation", "accessInformation")
    DEVICEREGISTRATION_FIELD_NUMBER: _ClassVar[int]
    LOCATIONINFORMATION_FIELD_NUMBER: _ClassVar[int]
    ACCESSINFORMATION_FIELD_NUMBER: _ClassVar[int]
    deviceRegistration: DeviceRegistration
    locationInformation: LocationInformation
    accessInformation: _containers.RepeatedCompositeFieldContainer[AccessInformation]
    def __init__(self, deviceRegistration: _Optional[_Union[DeviceRegistration, _Mapping[_Any, _Any]]] = ..., locationInformation: _Optional[_Union[LocationInformation, _Mapping[_Any, _Any]]] = ..., accessInformation: _Optional[_Iterable[_Union[AccessInformation, _Mapping[_Any, _Any]]]] = ...) -> None: ...

class DeviceTypeInformation(_message.Message):
    __slots__ = ("deviceType", "deviceComponentsInformation", "contactInfo", "ringingVolume", "componentDetails")
    DEVICETYPE_FIELD_NUMBER: _ClassVar[int]
    DEVICECOMPONENTSINFORMATION_FIELD_NUMBER: _ClassVar[int]
    CONTACTINFO_FIELD_NUMBER: _ClassVar[int]
    RINGINGVOLUME_FIELD_NUMBER: _ClassVar[int]
    COMPONENTDETAILS_FIELD_NUMBER: _ClassVar[int]
    deviceType: SpotDeviceType
    deviceComponentsInformation: _containers.RepeatedCompositeFieldContainer[DeviceComponentInformation]
    contactInfo: DeviceDescription.ContactInfo
    ringingVolume: DeviceDescription.RingingVolume
    componentDetails: _containers.RepeatedCompositeFieldContainer[DeviceComponentDetail]
    def __init__(self, deviceType: _Optional[_Union[SpotDeviceType, str]] = ..., deviceComponentsInformation: _Optional[_Iterable[_Union[DeviceComponentInformation, _Mapping[_Any, _Any]]]] = ..., contactInfo: _Optional[_Union[DeviceDescription.ContactInfo, _Mapping[_Any, _Any]]] = ..., ringingVolume: _Optional[_Union[DeviceDescription.RingingVolume, str]] = ..., componentDetails: _Optional[_Iterable[_Union[DeviceComponentDetail, _Mapping[_Any, _Any]]]] = ...) -> None: ...

class DeviceComponentDetail(_message.Message):
    __slots__ = ("component", "detail")
    COMPONENT_FIELD_NUMBER: _ClassVar[int]
    DETAIL_FIELD_NUMBER: _ClassVar[int]
    component: DeviceComponent
    detail: DeviceComponentInformation
    def __init__(self, component: _Optional[_Union[DeviceComponent, str]] = ..., detail: _Optional[_Union[DeviceComponentInformation, _Mapping[_Any, _Any]]] = ...) -> None: ...

class DeviceRegistration(_message.Message):
    __slots__ = ("deviceTypeInformation", "capabilities", "isShared", "encryptedUserSecrets", "manufacturer", "fastPairModelId", "pairDate", "ringKey", "recoveryKey", "unwantedTrackingKey", "keyRotationInformation", "lostModeInformation", "model")
    class KeyRotationInformation(_message.Message):
        __slots__ = ("rotatedEIKs", "keyRotationNeeded")
        class RotatedEIK(_message.Message):
            __slots__ = ("encryptedEIK", "creationDate", "rotationRequestDate")
            ENCRYPTEDEIK_FIELD_NUMBER: _ClassVar[int]
            CREATIONDATE_FIELD_NUMBER: _ClassVar[int]
            ROTATIONREQUESTDATE_FIELD_NUMBER: _ClassVar[int]
            encryptedEIK: bytes
            creationDate: _Common_pb2.Time
            rotationRequestDate: _Common_pb2.Time
            def __init__(self, encryptedEIK: _Optional[bytes] = ..., creationDate: _Optional[_Union[_Common_pb2.Time, _Mapping[_Any, _Any]]] = ..., rotationRequestDate: _Optional[_Union[_Common_pb2.Time, _Mapping[_Any, _Any]]] = ...) -> None: ...
        ROTATEDEIKS_FIELD_NUMBER: _ClassVar[int]
        KEYROTATIONNEEDED_FIELD_NUMBER: _ClassVar[int]
        rotatedEIKs: _containers.RepeatedCompositeFieldContainer[DeviceRegistration.KeyRotationInformation.RotatedEIK]
        keyRotationNeeded: bool
        def __init__(self, rotatedEIKs: _Optional[_Iterable[_Union[DeviceRegistration.KeyRotationInformation.RotatedEIK, _Mapping[_Any, _Any]]]] = ..., keyRotationNeeded: _Optional[bool] = ...) -> None: ...
    class LostModeInformation(_message.Message):
        __slots__ = ("lostModeEnabled",)
        LOSTMODEENABLED_FIELD_NUMBER: _ClassVar[int]
        lostModeEnabled: bool
        def __init__(self, lostModeEnabled: _Optional[bool] = ...) -> None: ...
    DEVICETYPEINFORMATION_FIELD_NUMBER: _ClassVar[int]
    CAPABILITIES_FIELD_NUMBER: _ClassVar[int]
    ISSHARED_FIELD_NUMBER: _ClassVar[int]
    ENCRYPTEDUSERSECRETS_FIELD_NUMBER: _ClassVar[int]
    MANUFACTURER_FIELD_NUMBER: _ClassVar[int]
    FASTPAIRMODELID_FIELD_NUMBER: _ClassVar[int]
    PAIRDATE_FIELD_NUMBER: _ClassVar[int]
    RINGKEY_FIELD_NUMBER: _ClassVar[int]
    RECOVERYKEY_FIELD_NUMBER: _ClassVar[int]
    UNWANTEDTRACKINGKEY_FIELD_NUMBER: _ClassVar[int]
    KEYROTATIONINFORMATION_FIELD_NUMBER: _ClassVar[int]
    LOSTMODEINFORMATION_FIELD_NUMBER: _ClassVar[int]
    MODEL_FIELD_NUMBER: _ClassVar[int]
    deviceTypeInformation: DeviceTypeInformation
    capabilities: DeviceCapabilities
    isShared: bool
    encryptedUserSecrets: EncryptedUserSecrets
    manufacturer: str
    fastPairModelId: str
    pairDate: int
    ringKey: bytes
    recoveryKey: bytes
    unwantedTrackingKey: bytes
    keyRotationInformation: DeviceRegistration.KeyRotationInformation
    lostModeInformation: DeviceRegistration.LostModeInformation
    model: str
    def __init__(self, deviceTypeInformation: _Optional[_Union[DeviceTypeInformation, _Mapping[_Any, _Any]]] = ..., capabilities: _Optional[_Union[DeviceCapabilities, _Mapping[_Any, _Any]]] = ..., isShared: _Optional[bool] = ..., encryptedUserSecrets: _Optional[_Union[EncryptedUserSecrets, _Mapping[_Any, _Any]]] = ..., manufacturer: _Optional[str] = ..., fastPairModelId: _Optional[str] = ..., pairDate: _Optional[int] = ..., ringKey: _Optional[bytes] = ..., recoveryKey: _Optional[bytes] = ..., unwantedTrackingKey: _Optional[bytes] = ..., keyRotationInformation: _Optional[_Union[DeviceRegistration.KeyRotationInformation, _Mapping[_Any, _Any]]] = ..., lostModeInformation: _Optional[_Union[DeviceRegistration.LostModeInformation, _Mapping[_Any, _Any]]] = ..., model: _Optional[str] = ...) -> None: ...

class EncryptedUserSecrets(_message.Message):
    __slots__ = ("encryptedIdentityKey", "ownerKeyVersion", "encryptedAccountKey", "creationDate", "encryptedSha256AccountKeyPublicAddress")
    ENCRYPTEDIDENTITYKEY_FIELD_NUMBER: _ClassVar[int]
    OWNERKEYVERSION_FIELD_NUMBER: _ClassVar[int]
    ENCRYPTEDACCOUNTKEY_FIELD_NUMBER: _ClassVar[int]
    CREATIONDATE_FIELD_NUMBER: _ClassVar[int]
    ENCRYPTEDSHA256ACCOUNTKEYPUBLICADDRESS_FIELD_NUMBER: _ClassVar[int]
    encryptedIdentityKey: bytes
    ownerKeyVersion: int
    encryptedAccountKey: bytes
    creationDate: _Common_pb2.Time
    encryptedSha256AccountKeyPublicAddress: bytes
    def __init__(self, encryptedIdentityKey: _Optional[bytes] = ..., ownerKeyVersion: _Optional[int] = ..., encryptedAccountKey: _Optional[bytes] = ..., creationDate: _Optional[_Union[_Common_pb2.Time, _Mapping[_Any, _Any]]] = ..., encryptedSha256AccountKeyPublicAddress: _Optional[bytes] = ...) -> None: ...

class LocationInformation(_message.Message):
    __slots__ = ("soundStarted", "soundStoppedOrFailed", "reports")
    SOUNDSTARTED_FIELD_NUMBER: _ClassVar[int]
    SOUNDSTOPPEDORFAILED_FIELD_NUMBER: _ClassVar[int]
    REPORTS_FIELD_NUMBER: _ClassVar[int]
    soundStarted: SoundActionStatus
    soundStoppedOrFailed: SoundActionStatus
    reports: LocationsAndTimestampsWrapper
    def __init__(self, soundStarted: _Optional[_Union[SoundActionStatus, _Mapping[_Any, _Any]]] = ..., soundStoppedOrFailed: _Optional[_Union[SoundActionStatus, _Mapping[_Any, _Any]]] = ..., reports: _Optional[_Union[LocationsAndTimestampsWrapper, _Mapping[_Any, _Any]]] = ...) -> None: ...

class SoundActionStatus(_message.Message):
    __slots__ = ("accepted", "failure", "executed")
    ACCEPTED_FIELD_NUMBER: _ClassVar[int]
    FAILURE_FIELD_NUMBER: _ClassVar[int]
    EXECUTED_FIELD_NUMBER: _ClassVar[int]
    accepted: bytes
    failure: bytes
    executed: bytes
    def __init__(self, accepted: _Optional[bytes] = ..., failure: _Optional[bytes] = ..., executed: _Optional[bytes] = ...) -> None: ...

class LocationsAndTimestampsWrapper(_message.Message):
    __slots__ = ("recentLocationAndNetworkLocations",)
    RECENTLOCATIONANDNETWORKLOCATIONS_FIELD_NUMBER: _ClassVar[int]
    recentLocationAndNetworkLocations: RecentLocationAndNetworkLocations
    def __init__(self, recentLocationAndNetworkLocations: _Optional[_Union[RecentLocationAndNetworkLocations, _Mapping[_Any, _Any]]] = ...) -> None: ...

class RecentLocationAndNetworkLocations(_message.Message):
    __slots__ = ("recentLocation", "recentLocationTimestamp", "networkLocations", "networkLocationTimestamps", "minLocationsNeededForAggregation")
    RECENTLOCATION_FIELD_NUMBER: _ClassVar[int]
    RECENTLOCATIONTIMESTAMP_FIELD_NUMBER: _ClassVar[int]
    NETWORKLOCATIONS_FIELD_NUMBER: _ClassVar[int]
    NETWORKLOCATIONTIMESTAMPS_FIELD_NUMBER: _ClassVar[int]
    MINLOCATIONSNEEDEDFORAGGREGATION_FIELD_NUMBER: _ClassVar[int]
    recentLocation: _Common_pb2.LocationReport
    recentLocationTimestamp: _Common_pb2.Time
    networkLocations: _containers.RepeatedCompositeFieldContainer[_Common_pb2.LocationReport]
    networkLocationTimestamps: _containers.RepeatedCompositeFieldContainer[_Common_pb2.Time]
    minLocationsNeededForAggregation: int
    def __init__(self, recentLocation: _Optional[_Union[_Common_pb2.LocationReport, _Mapping[_Any, _Any]]] = ..., recentLocationTimestamp: _Optional[_Union[_Common_pb2.Time, _Mapping[_Any, _Any]]] = ..., networkLocations: _Optional[_Iterable[_Union[_Common_pb2.LocationReport, _Mapping[_Any, _Any]]]] = ..., networkLocationTimestamps: _Optional[_Iterable[_Union[_Common_pb2.Time, _Mapping[_Any, _Any]]]] = ..., minLocationsNeededForAggregation: _Optional[int] = ...) -> None: ...

class AccessInformation(_message.Message):
    __slots__ = ("email", "hasAccess", "isOwner", "thisAccount")
    EMAIL_FIELD_NUMBER: _ClassVar[int]
    HASACCESS_FIELD_NUMBER: _ClassVar[int]
    ISOWNER_FIELD_NUMBER: _ClassVar[int]
    THISACCOUNT_FIELD_NUMBER: _ClassVar[int]
    email: str
    hasAccess: bool
    isOwner: bool
    thisAccount: bool
    def __init__(self, email: _Optional[str] = ..., hasAccess: _Optional[bool] = ..., isOwner: _Optional[bool] = ..., thisAccount: _Optional[bool] = ...) -> None: ...

class RequestMetadata(_message.Message):
    __slots__ = ("responseTime",)
    RESPONSETIME_FIELD_NUMBER: _ClassVar[int]
    responseTime: _Common_pb2.Time
    def __init__(self, responseTime: _Optional[_Union[_Common_pb2.Time, _Mapping[_Any, _Any]]] = ...) -> None: ...

class EncryptionUnlockRequestExtras(_message.Message):
    __slots__ = ("operation", "securityDomain", "sessionId")
    OPERATION_FIELD_NUMBER: _ClassVar[int]
    SECURITYDOMAIN_FIELD_NUMBER: _ClassVar[int]
    SESSIONID_FIELD_NUMBER: _ClassVar[int]
    operation: int
    securityDomain: SecurityDomain
    sessionId: str
    def __init__(self, operation: _Optional[int] = ..., securityDomain: _Optional[_Union[SecurityDomain, _Mapping[_Any, _Any]]] = ..., sessionId: _Optional[str] = ...) -> None: ...

class SecurityDomain(_message.Message):
    __slots__ = ("name", "unknown")
    NAME_FIELD_NUMBER: _ClassVar[int]
    UNKNOWN_FIELD_NUMBER: _ClassVar[int]
    name: str
    unknown: int
    def __init__(self, name: _Optional[str] = ..., unknown: _Optional[int] = ...) -> None: ...

class Location(_message.Message):
    __slots__ = ("latitude", "longitude", "altitude")
    LATITUDE_FIELD_NUMBER: _ClassVar[int]
    LONGITUDE_FIELD_NUMBER: _ClassVar[int]
    ALTITUDE_FIELD_NUMBER: _ClassVar[int]
    latitude: int
    longitude: int
    altitude: int
    def __init__(self, latitude: _Optional[int] = ..., longitude: _Optional[int] = ..., altitude: _Optional[int] = ...) -> None: ...

class RegisterBleDeviceRequest(_message.Message):
    __slots__ = ("fastPairModelId", "description", "capabilities", "e2eePublicKeyRegistration", "manufacturerName", "ringKey", "recoveryKey", "unwantedTrackingKey", "modelName")
    FASTPAIRMODELID_FIELD_NUMBER: _ClassVar[int]
    DESCRIPTION_FIELD_NUMBER: _ClassVar[int]
    CAPABILITIES_FIELD_NUMBER: _ClassVar[int]
    E2EEPUBLICKEYREGISTRATION_FIELD_NUMBER: _ClassVar[int]
    MANUFACTURERNAME_FIELD_NUMBER: _ClassVar[int]
    RINGKEY_FIELD_NUMBER: _ClassVar[int]
    RECOVERYKEY_FIELD_NUMBER: _ClassVar[int]
    UNWANTEDTRACKINGKEY_FIELD_NUMBER: _ClassVar[int]
    MODELNAME_FIELD_NUMBER: _ClassVar[int]
    fastPairModelId: str
    description: DeviceDescription
    capabilities: DeviceCapabilities
    e2eePublicKeyRegistration: E2EEPublicKeyRegistration
    manufacturerName: str
    ringKey: bytes
    recoveryKey: bytes
    unwantedTrackingKey: bytes
    modelName: str
    def __init__(self, fastPairModelId: _Optional[str] = ..., description: _Optional[_Union[DeviceDescription, _Mapping[_Any, _Any]]] = ..., capabilities: _Optional[_Union[DeviceCapabilities, _Mapping[_Any, _Any]]] = ..., e2eePublicKeyRegistration: _Optional[_Union[E2EEPublicKeyRegistration, _Mapping[_Any, _Any]]] = ..., manufacturerName: _Optional[str] = ..., ringKey: _Optional[bytes] = ..., recoveryKey: _Optional[bytes] = ..., unwantedTrackingKey: _Optional[bytes] = ..., modelName: _Optional[str] = ...) -> None: ...

class E2EEPublicKeyRegistration(_message.Message):
    __slots__ = ("rotationExponent", "encryptedUserSecrets", "publicKeyIdList", "pairingDate")
    ROTATIONEXPONENT_FIELD_NUMBER: _ClassVar[int]
    ENCRYPTEDUSERSECRETS_FIELD_NUMBER: _ClassVar[int]
    PUBLICKEYIDLIST_FIELD_NUMBER: _ClassVar[int]
    PAIRINGDATE_FIELD_NUMBER: _ClassVar[int]
    rotationExponent: int
    encryptedUserSecrets: EncryptedUserSecrets
    publicKeyIdList: PublicKeyIdList
    pairingDate: int
    def __init__(self, rotationExponent: _Optional[int] = ..., encryptedUserSecrets: _Optional[_Union[EncryptedUserSecrets, _Mapping[_Any, _Any]]] = ..., publicKeyIdList: _Optional[_Union[PublicKeyIdList, _Mapping[_Any, _Any]]] = ..., pairingDate: _Optional[int] = ...) -> None: ...

class PublicKeyIdList(_message.Message):
    __slots__ = ("publicKeyIdInfo",)
    class PublicKeyIdInfo(_message.Message):
        __slots__ = ("timestamp", "publicKeyId", "trackableComponent")
        TIMESTAMP_FIELD_NUMBER: _ClassVar[int]
        PUBLICKEYID_FIELD_NUMBER: _ClassVar[int]
        TRACKABLECOMPONENT_FIELD_NUMBER: _ClassVar[int]
        timestamp: _Common_pb2.Time
        publicKeyId: TruncatedEID
        trackableComponent: int
        def __init__(self, timestamp: _Optional[_Union[_Common_pb2.Time, _Mapping[_Any, _Any]]] = ..., publicKeyId: _Optional[_Union[TruncatedEID, _Mapping[_Any, _Any]]] = ..., trackableComponent: _Optional[int] = ...) -> None: ...
    PUBLICKEYIDINFO_FIELD_NUMBER: _ClassVar[int]
    publicKeyIdInfo: _containers.RepeatedCompositeFieldContainer[PublicKeyIdList.PublicKeyIdInfo]
    def __init__(self, publicKeyIdInfo: _Optional[_Iterable[_Union[PublicKeyIdList.PublicKeyIdInfo, _Mapping[_Any, _Any]]]] = ...) -> None: ...

class TruncatedEID(_message.Message):
    __slots__ = ("truncatedEid",)
    TRUNCATEDEID_FIELD_NUMBER: _ClassVar[int]
    truncatedEid: bytes
    def __init__(self, truncatedEid: _Optional[bytes] = ...) -> None: ...

class UploadPrecomputedPublicKeyIdsRequest(_message.Message):
    __slots__ = ("deviceEids",)
    class DevicePublicKeyIds(_message.Message):
        __slots__ = ("canonicId", "clientList", "pairDate")
        CANONICID_FIELD_NUMBER: _ClassVar[int]
        CLIENTLIST_FIELD_NUMBER: _ClassVar[int]
        PAIRDATE_FIELD_NUMBER: _ClassVar[int]
        canonicId: CanonicId
        clientList: PublicKeyIdList
        pairDate: int
        def __init__(self, canonicId: _Optional[_Union[CanonicId, _Mapping[_Any, _Any]]] = ..., clientList: _Optional[_Union[PublicKeyIdList, _Mapping[_Any, _Any]]] = ..., pairDate: _Optional[int] = ...) -> None: ...
    DEVICEEIDS_FIELD_NUMBER: _ClassVar[int]
    deviceEids: _containers.RepeatedCompositeFieldContainer[UploadPrecomputedPublicKeyIdsRequest.DevicePublicKeyIds]
    def __init__(self, deviceEids: _Optional[_Iterable[_Union[UploadPrecomputedPublicKeyIdsRequest.DevicePublicKeyIds, _Mapping[_Any, _Any]]]] = ...) -> None: ...

class DeviceCapabilities(_message.Message):
    __slots__ = ("isAdvertising", "ringingVolumeSupported", "capableComponents", "trackableComponents")
    ISADVERTISING_FIELD_NUMBER: _ClassVar[int]
    RINGINGVOLUMESUPPORTED_FIELD_NUMBER: _ClassVar[int]
    CAPABLECOMPONENTS_FIELD_NUMBER: _ClassVar[int]
    TRACKABLECOMPONENTS_FIELD_NUMBER: _ClassVar[int]
    isAdvertising: bool
    ringingVolumeSupported: bool
    capableComponents: int
    trackableComponents: int
    def __init__(self, isAdvertising: _Optional[bool] = ..., ringingVolumeSupported: _Optional[bool] = ..., capableComponents: _Optional[int] = ..., trackableComponents: _Optional[int] = ...) -> None: ...

class DeviceDescription(_message.Message):
    __slots__ = ("userDefinedName", "deviceType", "deviceComponentsInformation", "contactInfo", "ringingVolume")
    class RingingVolume(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        FACTORY_DEFAULT: _ClassVar[DeviceDescription.RingingVolume]
        LOW: _ClassVar[DeviceDescription.RingingVolume]
        MEDIUM: _ClassVar[DeviceDescription.RingingVolume]
        HIGH: _ClassVar[DeviceDescription.RingingVolume]
    FACTORY_DEFAULT: DeviceDescription.RingingVolume
    LOW: DeviceDescription.RingingVolume
    MEDIUM: DeviceDescription.RingingVolume
    HIGH: DeviceDescription.RingingVolume
    class ContactInfo(_message.Message):
        __slots__ = ("phoneNumber", "infoMessage", "email")
        PHONENUMBER_FIELD_NUMBER: _ClassVar[int]
        INFOMESSAGE_FIELD_NUMBER: _ClassVar[int]
        EMAIL_FIELD_NUMBER: _ClassVar[int]
        phoneNumber: str
        infoMessage: str
        email: str
        def __init__(self, phoneNumber: _Optional[str] = ..., infoMessage: _Optional[str] = ..., email: _Optional[str] = ...) -> None: ...
    USERDEFINEDNAME_FIELD_NUMBER: _ClassVar[int]
    DEVICETYPE_FIELD_NUMBER: _ClassVar[int]
    DEVICECOMPONENTSINFORMATION_FIELD_NUMBER: _ClassVar[int]
    CONTACTINFO_FIELD_NUMBER: _ClassVar[int]
    RINGINGVOLUME_FIELD_NUMBER: _ClassVar[int]
    userDefinedName: str
    deviceType: SpotDeviceType
    deviceComponentsInformation: _containers.RepeatedCompositeFieldContainer[DeviceComponentInformation]
    contactInfo: DeviceDescription.ContactInfo
    ringingVolume: DeviceDescription.RingingVolume
    def __init__(self, userDefinedName: _Optional[str] = ..., deviceType: _Optional[_Union[SpotDeviceType, str]] = ..., deviceComponentsInformation: _Optional[_Iterable[_Union[DeviceComponentInformation, _Mapping[_Any, _Any]]]] = ..., contactInfo: _Optional[_Union[DeviceDescription.ContactInfo, _Mapping[_Any, _Any]]] = ..., ringingVolume: _Optional[_Union[DeviceDescription.RingingVolume, str]] = ...) -> None: ...

class DeviceComponentInformation(_message.Message):
    __slots__ = ("imageUrl", "deviceComponent")
    IMAGEURL_FIELD_NUMBER: _ClassVar[int]
    DEVICECOMPONENT_FIELD_NUMBER: _ClassVar[int]
    imageUrl: str
    deviceComponent: DeviceComponent
    def __init__(self, imageUrl: _Optional[str] = ..., deviceComponent: _Optional[_Union[DeviceComponent, str]] = ...) -> None: ...

class UpdateBleDeviceRequest(_message.Message):
    __slots__ = ("value", "scope")
    class UpdateBleDeviceValue(_message.Message):
        __slots__ = ("canonicId", "description", "encryptedUserSecrets", "lostMode")
        class LostModeValue(_message.Message):
            __slots__ = ("enableLostMode",)
            ENABLELOSTMODE_FIELD_NUMBER: _ClassVar[int]
            enableLostMode: bool
            def __init__(self, enableLostMode: _Optional[bool] = ...) -> None: ...
        CANONICID_FIELD_NUMBER: _ClassVar[int]
        DESCRIPTION_FIELD_NUMBER: _ClassVar[int]
        ENCRYPTEDUSERSECRETS_FIELD_NUMBER: _ClassVar[int]
        LOSTMODE_FIELD_NUMBER: _ClassVar[int]
        canonicId: CanonicId
        description: DeviceDescription
        encryptedUserSecrets: EncryptedUserSecrets
        lostMode: UpdateBleDeviceRequest.UpdateBleDeviceValue.LostModeValue
        def __init__(self, canonicId: _Optional[_Union[CanonicId, _Mapping[_Any, _Any]]] = ..., description: _Optional[_Union[DeviceDescription, _Mapping[_Any, _Any]]] = ..., encryptedUserSecrets: _Optional[_Union[EncryptedUserSecrets, _Mapping[_Any, _Any]]] = ..., lostMode: _Optional[_Union[UpdateBleDeviceRequest.UpdateBleDeviceValue.LostModeValue, _Mapping[_Any, _Any]]] = ...) -> None: ...
    class UpdateBleDeviceScope(_message.Message):
        __slots__ = ("scope",)
        SCOPE_FIELD_NUMBER: _ClassVar[int]
        scope: str
        def __init__(self, scope: _Optional[str] = ...) -> None: ...
    VALUE_FIELD_NUMBER: _ClassVar[int]
    SCOPE_FIELD_NUMBER: _ClassVar[int]
    value: UpdateBleDeviceRequest.UpdateBleDeviceValue
    scope: UpdateBleDeviceRequest.UpdateBleDeviceScope
    def __init__(self, value: _Optional[_Union[UpdateBleDeviceRequest.UpdateBleDeviceValue, _Mapping[_Any, _Any]]] = ..., scope: _Optional[_Union[UpdateBleDeviceRequest.UpdateBleDeviceScope, _Mapping[_Any, _Any]]] = ...) -> None: ...

class DeleteBleDeviceRequest(_message.Message):
    __slots__ = ("deviceToBeDeleted",)
    DEVICETOBEDELETED_FIELD_NUMBER: _ClassVar[int]
    deviceToBeDeleted: CanonicId
    def __init__(self, deviceToBeDeleted: _Optional[_Union[CanonicId, _Mapping[_Any, _Any]]] = ...) -> None: ...

class TrackerIdentifier(_message.Message):
    __slots__ = ("truncatedEid", "canonicDeviceId")
    TRUNCATEDEID_FIELD_NUMBER: _ClassVar[int]
    CANONICDEVICEID_FIELD_NUMBER: _ClassVar[int]
    truncatedEid: bytes
    canonicDeviceId: bytes
    def __init__(self, truncatedEid: _Optional[bytes] = ..., canonicDeviceId: _Optional[bytes] = ...) -> None: ...

class GetScannedDeviceInfoRequest(_message.Message):
    __slots__ = ("identifier", "languageTag")
    IDENTIFIER_FIELD_NUMBER: _ClassVar[int]
    LANGUAGETAG_FIELD_NUMBER: _ClassVar[int]
    identifier: TrackerIdentifier
    languageTag: str
    def __init__(self, identifier: _Optional[_Union[TrackerIdentifier, _Mapping[_Any, _Any]]] = ..., languageTag: _Optional[str] = ...) -> None: ...

class GetScannedDeviceInfoResponse(_message.Message):
    __slots__ = ("trackableComponent", "manufacturerName", "deviceComponentsInformation", "modelName", "disableTrackerInstructionsUrl", "enableOwnerInformationModeInstructions")
    TRACKABLECOMPONENT_FIELD_NUMBER: _ClassVar[int]
    MANUFACTURERNAME_FIELD_NUMBER: _ClassVar[int]
    DEVICECOMPONENTSINFORMATION_FIELD_NUMBER: _ClassVar[int]
    MODELNAME_FIELD_NUMBER: _ClassVar[int]
    DISABLETRACKERINSTRUCTIONSURL_FIELD_NUMBER: _ClassVar[int]
    ENABLEOWNERINFORMATIONMODEINSTRUCTIONS_FIELD_NUMBER: _ClassVar[int]
    trackableComponent: int
    manufacturerName: str
    deviceComponentsInformation: _containers.RepeatedCompositeFieldContainer[DeviceComponentInformation]
    modelName: str
    disableTrackerInstructionsUrl: str
    enableOwnerInformationModeInstructions: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, trackableComponent: _Optional[int] = ..., manufacturerName: _Optional[str] = ..., deviceComponentsInformation: _Optional[_Iterable[_Union[DeviceComponentInformation, _Mapping[_Any, _Any]]]] = ..., modelName: _Optional[str] = ..., disableTrackerInstructionsUrl: _Optional[str] = ..., enableOwnerInformationModeInstructions: _Optional[_Iterable[str]] = ...) -> None: ...

class RotateBleDeviceKeysRequest(_message.Message):
    __slots__ = ("canonicId", "rotatedUserSecrets")
    class RotatedUserSecrets(_message.Message):
        __slots__ = ("encryptedUserSecrets", "publicKeyIdList", "pairDate", "ringKey", "recoveryKey", "unwantedTrackingKey")
        ENCRYPTEDUSERSECRETS_FIELD_NUMBER: _ClassVar[int]
        PUBLICKEYIDLIST_FIELD_NUMBER: _ClassVar[int]
        PAIRDATE_FIELD_NUMBER: _ClassVar[int]
        RINGKEY_FIELD_NUMBER: _ClassVar[int]
        RECOVERYKEY_FIELD_NUMBER: _ClassVar[int]
        UNWANTEDTRACKINGKEY_FIELD_NUMBER: _ClassVar[int]
        encryptedUserSecrets: EncryptedUserSecrets
        publicKeyIdList: PublicKeyIdList
        pairDate: int
        ringKey: bytes
        recoveryKey: bytes
        unwantedTrackingKey: bytes
        def __init__(self, encryptedUserSecrets: _Optional[_Union[EncryptedUserSecrets, _Mapping[_Any, _Any]]] = ..., publicKeyIdList: _Optional[_Union[PublicKeyIdList, _Mapping[_Any, _Any]]] = ..., pairDate: _Optional[int] = ..., ringKey: _Optional[bytes] = ..., recoveryKey: _Optional[bytes] = ..., unwantedTrackingKey: _Optional[bytes] = ...) -> None: ...
    CANONICID_FIELD_NUMBER: _ClassVar[int]
    ROTATEDUSERSECRETS_FIELD_NUMBER: _ClassVar[int]
    canonicId: CanonicId
    rotatedUserSecrets: RotateBleDeviceKeysRequest.RotatedUserSecrets
    def __init__(self, canonicId: _Optional[_Union[CanonicId, _Mapping[_Any, _Any]]] = ..., rotatedUserSecrets: _Optional[_Union[RotateBleDeviceKeysRequest.RotatedUserSecrets, _Mapping[_Any, _Any]]] = ...) -> None: ...

class GooglePublicKeys(_message.Message):
    __slots__ = ("eciesAeadHkdfPublicKeys",)
    class EciesAeadHkdfPublicKeys(_message.Message):
        __slots__ = ("keys",)
        class EciesAeadHkdfPublicKey(_message.Message):
            __slots__ = ("keyInformation", "keyIdentifier")
            class KeyInformation(_message.Message):
                __slots__ = ("name", "material")
                class KeyMaterial(_message.Message):
                    __slots__ = ("x", "y")
                    X_FIELD_NUMBER: _ClassVar[int]
                    Y_FIELD_NUMBER: _ClassVar[int]
                    x: bytes
                    y: bytes
                    def __init__(self, x: _Optional[bytes] = ..., y: _Optional[bytes] = ...) -> None: ...
                NAME_FIELD_NUMBER: _ClassVar[int]
                MATERIAL_FIELD_NUMBER: _ClassVar[int]
                name: str
                material: GooglePublicKeys.EciesAeadHkdfPublicKeys.EciesAeadHkdfPublicKey.KeyInformation.KeyMaterial
                def __init__(self, name: _Optional[str] = ..., material: _Optional[_Union[GooglePublicKeys.EciesAeadHkdfPublicKeys.EciesAeadHkdfPublicKey.KeyInformation.KeyMaterial, _Mapping[_Any, _Any]]] = ...) -> None: ...
            KEYINFORMATION_FIELD_NUMBER: _ClassVar[int]
            KEYIDENTIFIER_FIELD_NUMBER: _ClassVar[int]
            keyInformation: GooglePublicKeys.EciesAeadHkdfPublicKeys.EciesAeadHkdfPublicKey.KeyInformation
            keyIdentifier: int
            def __init__(self, keyInformation: _Optional[_Union[GooglePublicKeys.EciesAeadHkdfPublicKeys.EciesAeadHkdfPublicKey.KeyInformation, _Mapping[_Any, _Any]]] = ..., keyIdentifier: _Optional[int] = ...) -> None: ...
        KEYS_FIELD_NUMBER: _ClassVar[int]
        keys: _containers.RepeatedCompositeFieldContainer[GooglePublicKeys.EciesAeadHkdfPublicKeys.EciesAeadHkdfPublicKey]
        def __init__(self, keys: _Optional[_Iterable[_Union[GooglePublicKeys.EciesAeadHkdfPublicKeys.EciesAeadHkdfPublicKey, _Mapping[_Any, _Any]]]] = ...) -> None: ...
    ECIESAEADHKDFPUBLICKEYS_FIELD_NUMBER: _ClassVar[int]
    eciesAeadHkdfPublicKeys: GooglePublicKeys.EciesAeadHkdfPublicKeys
    def __init__(self, eciesAeadHkdfPublicKeys: _Optional[_Union[GooglePublicKeys.EciesAeadHkdfPublicKeys, _Mapping[_Any, _Any]]] = ...) -> None: ...

class UploadScansRequest(_message.Message):
    __slots__ = ("reportsEncryptedWithServerKey", "droidGuardResults")
    REPORTSENCRYPTEDWITHSERVERKEY_FIELD_NUMBER: _ClassVar[int]
    DROIDGUARDRESULTS_FIELD_NUMBER: _ClassVar[int]
    reportsEncryptedWithServerKey: bytes
    droidGuardResults: str
    def __init__(self, reportsEncryptedWithServerKey: _Optional[bytes] = ..., droidGuardResults: _Optional[str] = ...) -> None: ...
