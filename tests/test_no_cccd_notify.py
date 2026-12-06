"""NOTIFY subscription when the controller exposes no CCCD (old CT01MA firmware).

bleak-esphome raises when the characteristic has no CCCD; the thermostat then
registers the notify on the ESPHome proxy directly. Needs bleak and
bleak-retry-connector (no Home Assistant).

    pytest tests/test_no_cccd_notify.py
"""

import asyncio
import importlib.util
import os
import sys
import types

import pytest
from bleak.exc import BleakError

_HERE = os.path.dirname(os.path.abspath(__file__))
_BT = os.path.join(_HERE, "..", "custom_components", "mitsubishi_matouch", "btmatouch")

_pkg = types.ModuleType("btnocccd")
_pkg.__path__ = [_BT]
sys.modules["btnocccd"] = _pkg


def _load(name):
    spec = importlib.util.spec_from_file_location(f"btnocccd.{name}", os.path.join(_BT, f"{name}.py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[f"btnocccd.{name}"] = mod
    spec.loader.exec_module(mod)
    return mod


thermostat = _load("thermostat")

NO_CCCD = (
    "bt-proxy [AA:BB:CC:DD:EE:FF]: M/R_CT01MA_TEST - 58:52:8A:00:00:01: Characteristic "
    "ea1ea690-e795-11e6-bf01-fe55135034f3 does not have a characteristic client config descriptor."
)


class FakeChar:
    handle = 42


class FakeServices:
    def get_characteristic(self, _uuid):
        return FakeChar()


class FakeApi:
    def __init__(self):
        self.calls = []
        self.callback = None

    async def bluetooth_gatt_start_notify(self, address, handle, callback, timeout=10.0):
        self.calls.append((address, handle))
        self.callback = callback

        async def stop():
            pass

        return stop, lambda: None


class FakeBackend:
    def __init__(self):
        self._client = FakeApi()
        self._address_as_int = 0x58528A000001
        self._notify_cancels = {}


class FakeClient:
    def __init__(self, error: str, backend=None):
        self._error = error
        self._backend = backend
        self.services = FakeServices()

    async def start_notify(self, *_args):
        raise BleakError(self._error)


def _thermostat(client):
    t = thermostat.Thermostat(pin=1234, address="58:52:8A:00:00:01")
    t._conn = client
    return t


def test_no_cccd_on_esphome_registers_raw_notify():
    async def run():
        backend = FakeBackend()
        t = _thermostat(FakeClient(NO_CCCD, backend))
        received = []

        async def on_msg(_char, data):
            received.append(bytes(data))

        t._on_message_received = on_msg
        await t._async_start_notify()

        assert backend._client.calls == [(0x58528A000001, 42)]
        assert 42 in backend._notify_cancels
        backend._client.callback(42, bytearray(b"\x07\x00"))
        await asyncio.sleep(0)
        assert received == [b"\x07\x00"]

    asyncio.run(run())


def test_no_cccd_without_esphome_backend_reraises():
    async def run():
        t = _thermostat(FakeClient(NO_CCCD, backend=object()))
        with pytest.raises(BleakError):
            await t._async_start_notify()

    asyncio.run(run())


def test_other_bleak_errors_reraise():
    async def run():
        backend = FakeBackend()
        t = _thermostat(FakeClient("link dropped during setup", backend))
        with pytest.raises(BleakError):
            await t._async_start_notify()
        assert backend._client.calls == []

    asyncio.run(run())
