"""Constants for the btmatouch library."""

from enum import IntEnum, StrEnum, auto

from construct_typed import EnumBase, FlagsEnumBase

__all__ = [
    "MA_MIN_TEMP",
    "MA_MAX_TEMP",
    "DEFAULT_MAX_CONNECT_RETRIES",
    "DEFAULT_COMMAND_TIMEOUT",
    "MAOperationMode",
    "MAUnitMode",
    "MAFanMode",
    "MAVaneMode",
    "MAVentMode",
    "MARightLeftMode",
    "MAMoveEyeMode",
]


"""The minimum temperature that can be set in degrees Celsius."""
MA_MIN_TEMP = 16.0

"""The maximum temperature that can be set in degrees Celsius."""
MA_MAX_TEMP = 31.0

"""The default maximum connect retries."""
DEFAULT_MAX_CONNECT_RETRIES = 3

"""The default command timeout in seconds."""
DEFAULT_COMMAND_TIMEOUT = 5

"""The default response wait timeout in seconds."""
DEFAULT_RESPONSE_TIMEOUT = 5

"""Keepalive read interval in seconds. Must be < the device's ~16s idle-disconnect."""
DEFAULT_KEEPALIVE_INTERVAL = 10


class MAOperationMode(IntEnum):
    """Operation mode enumeration."""

    OFF = auto()
    AUTO = auto()
    HEAT = auto()
    COOL = auto()
    DRY = auto()
    FAN = auto()


class MAFanMode(EnumBase):
    """Fan mode enumeration."""

    NONE = 0x00
    QUIET = 0 << 4
    LOW = 1 << 4
    MEDIUM = 2 << 4
    HIGH = 3 << 4
    AUTO = 4 << 4


class MAVaneMode(EnumBase):
    """Vane mode enumeration."""

    NONE = 0x00
    AUTO = 6
    STEP_1 = 3
    STEP_2 = 5
    STEP_3 = 2
    STEP_4 = 1
    STEP_5 = 0
    SWING = 7


# --- additional control axes (wire values, from the MELRemo SDK) ---
# These ride in the two trailing bytes of the control frame (see _MAControlRequest):
#   louver_vent      byte = (vent << 4) | louver
#   hold_rl_move_eye byte = (move_eye << 4) | (right_left << 1) | hold
# with the change-flag in flags_c (louver 0x04, vent 0x08, hold 0x10,
# right_left 0x20, move_eye 0x40). Support is capability-gated per unit.


class MAVentMode(IntEnum):
    """Ventilation (Lossnay) mode — wire values."""

    OFF = 0
    LOW = 1
    HIGH = 2


class MARightLeftMode(IntEnum):
    """Left/right (horizontal) vane position — wire values."""

    CENTER = 0
    SWING = 1
    AUTO = 2
    LEFT = 3
    LEFT_CENTER = 4
    RIGHT_CENTER = 5
    RIGHT = 6


class MAMoveEyeMode(IntEnum):
    """Move-Eye (i-see occupancy airflow) mode — wire values."""

    OFF = 0
    DIRECT = 1
    INDIRECT = 2
    AREA = 3
    AUTO = 4


class _MACharacteristic(StrEnum):
    """Characteristics enumeration."""
    
    FIRMWARE_VERSION = "799e3b22-e797-11e6-bf01-fe55135034f3"
    SOFTWARE_VERSION = "def9382a-e795-11e6-bf01-fe55135034f3"
    WRITE = "e48c1528-e795-11e6-bf01-fe55135034f3"
    NOTIFY = "ea1ea690-e795-11e6-bf01-fe55135034f3"


class _MAMessageType(EnumBase):
    """Command enumeration."""

    LOGIN_REQUEST = 0x0001 # login
    UNKNOWN_1 = 0x0003 # used during early connection steps, theory: begin session?
    UNKNOWN_2 = 0x0401 # used during early connection steps
    UNKNOWN_3 = 0x0403 # used during teardown steps
    UNKNOWN_4 = 0x0101 # used during teardown steps, theory: logout?
    UNKNOWN_5 = 0x0103 # used during teardown steps, theory: end session?
    STATUS_REQUEST = 0x0205 # request thermostat status
    CONTROL_REQUEST = 0x0105 # control the thermostat
    # Device-info / capability fetch (RE'd from MELRemo). The capability blob is a
    # data frame (0x0005 = L2 phase "data" 0x05 + L3 a(0,0)) sent INSIDE a session_type-3
    # session, so it must be wrapped: begin-session-3 (with PIN) -> 0x0005 -> end-session-3.
    BEGIN_SESSION_3 = 0x0301 # L2 phase "begin" 0x01 + session_type 3
    DEVICE_INFO_REQUEST = 0x0005 # L2 phase "data" 0x05 + L3 a(0,0)
    END_SESSION_3 = 0x0303 # L2 phase "end" 0x03 + session_type 3


class _MAResult(EnumBase):
    """Result enumeration (response/result byte).

    Values confirmed against the decompiled MELRemo SDK response table
    (controller/i.java). NOTE a historical mislabel that this corrects: 0x02 is
    NOT a bad PIN — it is the device asking the client to RESTART the job (a
    transient state / out-of-order-session rejection). The real invalid-password
    code is 0x0A. The old `BAD_PIN = 0x02` mapping raised false invalid-PIN
    Repairs notices whenever the device legitimately returned 0x02.
    """

    SUCCESS = 0x00
    # Transient: "restart the job / session" (e.g. a session begun out of order,
    # or a second session-begin on a link that already holds an open session).
    # Treat as a retryable link error and reconnect — never as a wrong PIN.
    RESTART_JOB = 0x02
    RETRY = 0x08
    IN_MENUS = 0x09  # observed live on control responses (user is in the device's menus)
    BAD_PIN = 0x0a   # the real INVALID_PASSWORD (was named UNKNOWN_3_BAD_PIN)


class MAUnitMode(IntEnum):
    """Mode reported in the status frame (SDK unitmode_mb) — wire values.

    This is a 5-bit NUMBER in bits 3-7 of the status mode byte, not a set of flags:
    AUTO_HEATING (4) and AUTO (19) share bits with DRY and HEAT without meaning either.
    Single-setpoint auto is reported as AUTO, or as AUTO_COOLING / AUTO_HEATING once the
    unit has picked a direction. Two-setpoint auto is reported as DUAL_AUTO.
    """

    FAN = 0
    COOLING = 1
    HEATING = 2
    AUTO_COOLING = 3
    AUTO_HEATING = 4
    DRY = 6
    BURNING_HEATING = 7
    SETBACK = 14
    DUAL_AUTO = 15
    AUTO = 19


class _MAOperationModeFlags(FlagsEnumBase):
    """Operation mode byte of a control request."""

    NONE = 0x00
    POWER = 1 << 0
    FAN = 1 << 1
    COOL = 1 << 3
    HEAT = 1 << 4
    DRY = 1 << 5
    AUTO = 1 << 6


class _MAOtherFlags(FlagsEnumBase):
    """Other flags."""

    TEMP_RESTRICT = 1 << 2
    POWER = 1 << 4
