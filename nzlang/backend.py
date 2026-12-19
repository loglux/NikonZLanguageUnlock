"""Transport selection for the camera.

Picks WPD (the native Windows driver, no Zadig) when it is usable, otherwise the
USB/libusb path (nzlang/unlock.py). Exposes a small uniform API the TUI calls:
read_status(), apply_flag(value, commit), save_backup(path), backend_name().
"""
from __future__ import annotations

import struct
from pathlib import Path

from . import z50data

try:
    from . import unlock as _usb  # pyusb / libusb backend (Linux/macOS)
except SystemExit:
    _usb = None  # pyusb missing

BACKUP = "backup.bin"


def _wpd_module():
    """Return the wpd module if WPD is usable and a Nikon is attached, else None."""
    try:
        from . import wpd
    except Exception:
        return None
    try:
        return wpd if wpd.nikon_present() else None
    except Exception:
        return None


def backend_name() -> str:
    if _wpd_module():
        return "WPD (native Windows driver)"
    if _usb is not None:
        return "USB (libusb)"
    return "no backend"


# ---- USB (pyusb) branch, unchanged logic from the proven unlock.py -----------
def _usb_status() -> dict:
    if _usb is None:
        return {"connected": False, "error": "pyusb not available"}
    dev, ep_out, ep_in = _usb.find_camera()
    if dev is None:
        return {"connected": False}
    cam = _usb.Camera(dev, ep_out, ep_in)
    cam.drain()
    cam.open_session()
    try:
        ident = _usb.device_info(cam)
        s = {"connected": True, "model": ident.get("model"),
             "firmware": ident.get("version"), "usb": None, "staged": False}
        try:
            rc_b, _, payload = cam.command(0x1015, [0x5001])  # GetDevicePropValue(BatteryLevel)
            if rc_b == 0x2001 and payload:
                s["battery"] = payload[0]
        except Exception:  # noqa: BLE001 - battery is optional
            pass
        _usb.enter_service(cam)
        try:
            data = _usb.read_config(cam)
            s["block_size"] = len(data)
            s["flag"] = data[_usb.FLAG_OFFSET]
            if len(data) >= z50data.BLOCK_SIZE:
                s["counter"] = struct.unpack_from("<I", data, z50data.COUNTER_OFFSET)[0]
            s["region"] = _usb.read_region(cam)
        finally:
            _usb.exit_service(cam)
    finally:
        cam.close_session()
    return s


def _usb_apply(value: int, commit: bool) -> str:
    if _usb is None:
        return "no backend available"
    dev, ep_out, ep_in = _usb.find_camera()
    if dev is None:
        return "no camera found"
    cam = _usb.Camera(dev, ep_out, ep_in)
    cam.drain()
    cam.open_session()
    try:
        _usb.enter_service(cam)
        try:
            _usb.write_flag(cam, value)
            if commit:
                _usb.commit(cam)
                return ("Unlocked - power-cycle the camera to see every language."
                        if value == 1 else
                        "Locked back to region languages - power-cycle the camera.")
            return ("Previewing all languages (not saved yet)."
                    if value == 1 else
                    "Previewing the region-only set (not saved).")
        finally:
            _usb.exit_service(cam)
    finally:
        cam.close_session()


def _usb_backup(path: str) -> str:
    if _usb is None:
        return "no backend available"
    dev, ep_out, ep_in = _usb.find_camera()
    if dev is None:
        return "no camera found"
    cam = _usb.Camera(dev, ep_out, ep_in)
    cam.drain()
    cam.open_session()
    try:
        _usb.enter_service(cam)
        try:
            data = _usb.read_config(cam)
            dest = Path(path).resolve()
            dest.write_bytes(data)
            return f"Backup saved to {dest}"
        finally:
            _usb.exit_service(cam)
    finally:
        cam.close_session()


def camera_present() -> bool:
    """Cheap presence check: is a Nikon enumerated right now? Sends nothing to
    the camera (does not wake it or claim it), so it is safe to poll."""
    try:
        from . import wpd
        if wpd.nikon_present():
            return True
    except Exception:  # noqa: BLE001 - WPD unusable here; try USB
        pass
    if _usb is not None:
        try:
            devs = _usb.usb.core.find(find_all=True, idVendor=_usb.NIKON_VID,
                                      backend=_usb.backend())
            return any(True for _ in (devs or ()))
        except Exception:  # noqa: BLE001 - no libusb backend etc.
            return False
    return False


# ---- Uniform API: prefer WPD, fall back to USB ------------------------------
def read_status() -> dict:
    w = _wpd_module()
    if w:
        try:
            s = w.read_status()
            if s.get("connected"):
                s.setdefault("transport", "MTP (native driver)")
        except Exception as exc:  # noqa: BLE001 - surface it in the status
            s = {"connected": False, "error": f"WPD: {exc}"}
    else:
        s = _usb_status()
        if s.get("connected"):
            s["transport"] = "USB (libusb)"
    if s.get("connected"):
        s["backup"] = Path(BACKUP).exists()
    return s


def apply_flag(value: int, commit: bool) -> str:
    w = _wpd_module()
    if w:
        return w.write_flag(value, commit)
    return _usb_apply(value, commit)


def save_backup(path: str = BACKUP) -> str:
    w = _wpd_module()
    if w:
        return w.save_backup(path)
    return _usb_backup(path)
