"""Bounded subprocess helper. Does not pair or open backup/restore services."""
from __future__ import annotations

import asyncio
import contextlib
import json
import sys
import tempfile
from pathlib import Path


async def inspect_phone(udid: str) -> dict:
    from pymobiledevice3.lockdown import create_using_usbmux
    from pymobiledevice3.services.installation_proxy import InstallationProxyService

    # Library SSL/cache scratch stays temporary; existing records are read through usbmuxd.
    with tempfile.TemporaryDirectory(prefix="wamigrate-probe-") as cache:
        lockdown = await asyncio.wait_for(create_using_usbmux(
            serial=udid, autopair=False, connection_type="USB", pairing_records_cache_folder=Path(cache)), 7)
        try:
            if not lockdown.paired:
                return {"pairing": "unvalidated"}

            async def value(domain: str | None, key: str):
                try:
                    return await asyncio.wait_for(lockdown.get_value(domain=domain, key=key), 2)
                except Exception:
                    return None

            data = lockdown.all_values
            result = {"pairing": "validated", "model": data.get("ProductType"),
                      "device_class": data.get("DeviceClass"), "ios_version": data.get("ProductVersion"),
                      "ios_build": data.get("BuildVersion"), "supervised": data.get("IsSupervised")}
            result["find_my"] = await value("com.apple.fmip", "IsAssociated")
            result["backup_encrypted"] = await value("com.apple.mobile.backup", "WillEncrypt")
            usage = await value("com.apple.disk_usage", "TotalDataCapacity")
            available = await value("com.apple.disk_usage", "TotalDataAvailable")
            result["used_bytes"] = usage - available if isinstance(usage, int) and isinstance(available, int) and usage >= available else None
            result["whatsapp_installed"] = None
            result["whatsapp_version"] = None
            result["whatsapp_build"] = None
            try:
                async def app_lookup():
                    async with InstallationProxyService(lockdown) as service:
                        return await service.lookup({"BundleIDs": ["net.whatsapp.WhatsApp"], "ReturnAttributes": [
                            "CFBundleIdentifier", "CFBundleShortVersionString", "CFBundleVersion"]})
                apps = await asyncio.wait_for(app_lookup(), 5)
                if isinstance(apps, dict):
                    app = apps.get("net.whatsapp.WhatsApp")
                    result["whatsapp_installed"] = isinstance(app, dict)
                    if isinstance(app, dict):
                        result["whatsapp_version"] = app.get("CFBundleShortVersionString")
                        result["whatsapp_build"] = app.get("CFBundleVersion")
            except Exception:
                pass
            return result
        finally:
            with contextlib.suppress(Exception):
                await asyncio.wait_for(lockdown.close(), 2)


def main():
    try:
        result = asyncio.run(inspect_phone(sys.argv[1]))
    except Exception:
        result = {"pairing": "unvalidated"}
    # Never serialize the client, its pair records, exceptions or all_values.
    print(json.dumps(result))


if __name__ == "__main__":
    main()
