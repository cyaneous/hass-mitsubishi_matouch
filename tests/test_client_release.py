"""Every BleakClient the Thermostat creates gets disconnect() before it is dropped.

With the BlueZ backend each BleakClient owns a D-Bus connection that only
disconnect() closes, even after the link is down, so a client that is replaced or
dropped without it leaks a D-Bus connection. Needs bleak and bleak-retry-connector
(no Home Assistant).

    pytest tests/test_client_release.py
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

_pkg = types.ModuleType("btrel")
_pkg.__path__ = [_BT]
sys.modules["btrel"] = _pkg


def _load(name):
    spec = importlib.util.spec_from_file_location(f"btrel.{name}", os.path.join(_BT, f"{name}.py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[f"btrel.{name}"] = mod
    spec.loader.exec_module(mod)
    return mod


thermostat = _load("thermostat")
exceptions = sys.modules["btrel.exceptions"]


class FakeClient:
    """Stands in for a BleakClient: tracks whether disconnect() was called."""

    def __init__(self, fail_notify: bool = False) -> None:
        self.is_connected = True
        self.disconnect_calls = 0
        self._fail_notify = fail_notify

    async def start_notify(self, *_args) -> None:
        if self._fail_notify:
            self.is_connected = False
            raise BleakError("link dropped during setup")

    async def read_gatt_char(self, *_args) -> bytearray:
        return bytearray(b"1.0")

    async def disconnect(self) -> None:
        self.disconnect_calls += 1
        self.is_connected = False


def _thermostat(monkeypatch, clients):
    created = iter(clients)

    async def fake_establish_connection(*_args, **_kwargs):
        return next(created)

    monkeypatch.setattr(thermostat, "establish_connection", fake_establish_connection)
    return thermostat.Thermostat(pin=0, address="00:00:00:00:00:00", ble_device=object(), keepalive_interval=0)


def test_failed_setup_disconnects_the_new_client(monkeypatch):
    client = FakeClient(fail_notify=True)
    t = _thermostat(monkeypatch, [client])

    with pytest.raises(exceptions.MAConnectionException):
        asyncio.run(t.async_connect())

    assert client.disconnect_calls == 1
    assert t._conn is None


def test_reconnect_disconnects_the_dropped_client(monkeypatch):
    old, new = FakeClient(), FakeClient()
    t = _thermostat(monkeypatch, [old, new])

    async def run():
        await t.async_connect()
        old.is_connected = False  # the device dropped the link
        await t.async_connect()

    asyncio.run(run())

    assert old.disconnect_calls == 1
    assert new.disconnect_calls == 0
    assert t._conn is new


def test_close_disconnects_a_client_whose_link_is_down(monkeypatch):
    client = FakeClient()
    t = _thermostat(monkeypatch, [client])

    async def run():
        await t.async_connect()
        client.is_connected = False
        await t.async_close()

    asyncio.run(run())

    assert client.disconnect_calls == 1
    assert t._conn is None


def test_disconnect_releases_a_client_whose_link_is_down(monkeypatch):
    client = FakeClient()
    t = _thermostat(monkeypatch, [client])

    async def run():
        await t.async_connect()
        client.is_connected = False
        await t.async_disconnect()

    asyncio.run(run())

    assert client.disconnect_calls == 1
    assert t._conn is None
