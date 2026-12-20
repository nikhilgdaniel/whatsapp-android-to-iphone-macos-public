from __future__ import annotations

import asyncio

import pytest

from wamigrate.iphone.probe import inspect_phone


@pytest.mark.parametrize("paired", [False, True])
def test_probe_never_requests_pairing_or_backup_services(monkeypatch, paired):
    lockdown_module = pytest.importorskip("pymobiledevice3.lockdown")
    installation = pytest.importorskip("pymobiledevice3.services.installation_proxy")
    calls = []

    class Client:
        all_values = {"ProductType": "Synthetic", "DeviceClass": "iPhone", "ProductVersion": "26.0",
                      "UniqueDeviceID": "must-not-leak", "DeviceName": "private name"}

        def __init__(self):
            self.paired = paired

        async def get_value(self, domain, key):
            calls.append((domain, key))
            return None

        async def close(self):
            calls.append("close")

    async def connect(**kwargs):
        assert kwargs["autopair"] is False
        assert kwargs["connection_type"] == "USB"
        assert kwargs["pairing_records_cache_folder"].is_dir()
        calls.append("connect")
        return Client()

    class Apps:
        def __init__(self, client):
            assert client.paired

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def lookup(self, options):
            assert options["BundleIDs"] == ["net.whatsapp.WhatsApp"]
            return {"net.whatsapp.WhatsApp": {"CFBundleShortVersionString": "26.test", "CFBundleVersion": "999"}}

    monkeypatch.setattr(lockdown_module, "create_using_usbmux", connect)
    monkeypatch.setattr(installation, "InstallationProxyService", Apps)
    result = asyncio.run(inspect_phone("synthetic"))
    assert "must-not-leak" not in str(result) and "private name" not in str(result)
    assert calls[-1] == "close"
    if paired:
        assert result["whatsapp_version"] == "26.test"
    else:
        assert result == {"pairing": "unvalidated"}
        assert calls == ["connect", "close"]
