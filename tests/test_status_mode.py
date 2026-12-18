"""Operation-mode decoding from real status frames (no bleak or Home Assistant).

The mode in the status frame is a 5-bit number, not a set of flags. Reading it as flags
showed single-setpoint auto as fan only or heat.

    pytest tests/test_status_mode.py
"""

import importlib.util
import os
import sys
import types

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
_BT = os.path.join(_HERE, "..", "custom_components", "mitsubishi_matouch", "btmatouch")

_pkg = types.ModuleType("btmode")
_pkg.__path__ = [_BT]
sys.modules["btmode"] = _pkg


def _load(name):
    spec = importlib.util.spec_from_file_location(f"btmode.{name}", os.path.join(_BT, f"{name}.py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[f"btmode.{name}"] = mod
    spec.loader.exec_module(mod)
    return mod


_load("_adapters")
C = _load("const")
_load("_structures")
Status = _load("models").Status

Op = C.MAOperationMode
Unit = C.MAUnitMode

# Captured live.
AUTO_HEATING = "0500020000002200039001800270018002900100039001800270013002300230023002300240000000000000250201001004"
AUTO_WAITING = "0500020000009a00039001800270018002900100039001800270012502250225022502250240000000000400300201005004"
DUAL_AUTO = "0500020000007a1003600185020001100360010000000000000000400220029001000000004006000000000025020100080430500220024002"


def _status(frame: str, mode_byte: int | None = None):
    data = bytearray.fromhex(frame)
    if mode_byte is not None:
        data[6] = mode_byte
    return Status._from_bytes(bytes(data))


def test_single_setpoint_auto_heating():
    # Used to decode as FAN.
    status = _status(AUTO_HEATING)
    assert status.operation_mode is Op.AUTO
    assert status.unit_mode == Unit.AUTO_HEATING
    assert status.auto_setpoint == 23.0
    assert status.room_temperature == 22.5


def test_single_setpoint_auto_waiting_for_outdoor_unit():
    # Used to decode as HEAT.
    status = _status(AUTO_WAITING)
    assert status.operation_mode is Op.AUTO
    assert status.unit_mode == Unit.AUTO
    assert status.auto_setpoint == 22.5
    assert status.unit_state == 4


def test_two_setpoint_auto():
    status = _status(DUAL_AUTO)
    assert status.operation_mode is Op.AUTO
    assert status.unit_mode == Unit.DUAL_AUTO
    assert (status.heat_setpoint, status.cool_setpoint) == (22.0, 24.0)


@pytest.mark.parametrize(
    ("unit_mode", "expected"),
    [
        (Unit.FAN, Op.FAN),
        (Unit.COOLING, Op.COOL),
        (Unit.HEATING, Op.HEAT),
        (Unit.AUTO_COOLING, Op.AUTO),
        (Unit.AUTO_HEATING, Op.AUTO),
        (Unit.DRY, Op.DRY),
        (Unit.BURNING_HEATING, Op.HEAT),
        (Unit.SETBACK, Op.AUTO),
        (Unit.DUAL_AUTO, Op.AUTO),
        (Unit.AUTO, Op.AUTO),
    ],
)
def test_every_known_mode(unit_mode, expected):
    powered_on = (unit_mode << 3) | 0x02
    assert _status(AUTO_HEATING, powered_on).operation_mode is expected
    # Bit 0 (mstate) is not part of the mode.
    assert _status(AUTO_HEATING, powered_on | 0x01).operation_mode is expected


@pytest.mark.parametrize("unit_mode", list(Unit))
def test_power_off_wins_over_the_mode(unit_mode):
    assert _status(AUTO_HEATING, unit_mode << 3).operation_mode is Op.OFF


def test_unknown_mode_is_not_reported_as_fan():
    status = _status(AUTO_HEATING, (9 << 3) | 0x02)
    assert status.operation_mode is None
    assert status.unit_mode == 9
