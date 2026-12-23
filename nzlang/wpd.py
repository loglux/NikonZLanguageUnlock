"""Windows WPD (native-driver) PTP transport for Nikon Z cameras.

On Windows the camera can be driven through its normal WPD/MTP driver — no WinUSB,
no Zadig, no INF, no admin. This talks MTP vendor commands over the Windows
Portable Devices COM API, so plugging the camera in is enough.

The WpdCamera transport is ported from summershrimp/NikonUnlock's wpd_transport.py
(MIT; see THIRD_PARTY_NOTICES.md). The high-level ops at the bottom are this
project's, mirroring nzlang/unlock.py.

Verified on a real Z 50 (V2.60) over the native driver: device info, service mode,
config-block read and battery. The write path (Commit/Revert) uses the same service
channel but was not re-run on hardware (the test camera was already unlocked); the USB
(pyusb) backend remains the fallback.

Requires comtypes (Windows only).
"""
from __future__ import annotations

import ctypes as C
import os
import re
import struct
import time

from . import z50data

MTPEXT = "{4D545058-1A2E-4106-A357-771E0819FC56}"
COMMON = "{F0422A9C-5DC8-4440-B5BD-5DF28835658A}"
MAX_TRANSFER = 4 * 1024 * 1024

ITEM8_SIZE = z50data.BLOCK_SIZE          # 0x1FFFC
FLAG_OFFSET = z50data.FLAG_OFFSET        # 16


def pkt_params(cmd, *args):
    if len(args) > 4:
        raise ValueError("at most four arguments")
    return [cmd, *args, *([0] * (4 - len(args)))]


class WpdCamera:
    def __init__(self, device_id=None):
        self._load()
        ids = self.devices()
        candidates = [x for x in ids if "vid_04b0" in x.lower()]
        if device_id is None:
            if len(candidates) != 1:
                raise RuntimeError(f"Select exactly one Nikon. Available: {ids}")
            device_id = candidates[0]
        elif device_id not in candidates:
            raise RuntimeError("Selected device is absent or is not a Nikon USB device")
        self.device_id = device_id
        self.dev = self.client.CreateObject(self.api.PortableDevice)
        self.dev.Open(device_id, self.values())

    @classmethod
    def _load(cls):
        if hasattr(cls, "client"):
            return
        if os.name != "nt":
            raise RuntimeError("WPD requires Windows")
        import comtypes
        import comtypes.client
        cls.comtypes, cls.client = comtypes, comtypes.client
        system = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
        cls.api = cls.client.GetModule(os.path.join(system, "PortableDeviceApi.dll"))
        cls.typ = cls.client.GetModule(os.path.join(system, "PortableDeviceTypes.dll"))
        cls.ole = C.OleDLL("ole32")
        cls.ole.PropVariantClear.argtypes = [C.c_void_p]
        cls.ole.CoTaskMemFree.argtypes = [C.c_void_p]
        cls.ole.CoTaskMemFree.restype = None

    @classmethod
    def devices(cls):
        cls._load()
        manager = cls.client.CreateObject(cls.api.PortableDeviceManager)
        count = C.c_ulong(0)
        cls.call(manager, 3, [C.c_void_p, C.POINTER(C.c_ulong)], None, C.byref(count))
        pointers = (C.c_void_p * count.value)()
        cls.call(manager, 3, [C.c_void_p, C.POINTER(C.c_ulong)], pointers, C.byref(count))
        result = []
        for p in pointers[:count.value]:
            if p:
                try:
                    result.append(C.wstring_at(p))
                finally:
                    cls.ole.CoTaskMemFree(p)
        return result

    @staticmethod
    def call(obj, slot, argtypes, *args):
        pointer = C.cast(obj, C.c_void_p)
        table = C.cast(pointer, C.POINTER(C.POINTER(C.c_void_p)))[0]
        fn = C.WINFUNCTYPE(C.c_long, C.c_void_p, *argtypes)(table[slot])
        hr = fn(pointer, *args)
        if hr < 0:
            raise OSError(f"COM slot {slot}: HRESULT 0x{hr & 0xffffffff:08X}")

    def key(self, pid, category=MTPEXT):
        key = self.typ._tagpropertykey()
        names = [x[0] for x in key._fields_]
        setattr(key, names[0], self.comtypes.GUID(category))
        setattr(key, names[1], pid)
        return key

    def values(self):
        return self.client.CreateObject(self.typ.PortableDeviceValues)

    def command(self, command, opcode=None, params=()):
        value = self.values()
        value.SetGuidValue(self.key(1001, COMMON), self.comtypes.GUID(MTPEXT))
        value.SetUnsignedIntegerValue(self.key(1002, COMMON), command)
        if opcode is not None:
            value.SetUnsignedIntegerValue(self.key(1001), opcode)
            collection = self.client.CreateObject(self.typ.PortableDevicePropVariantCollection)
            for p in params:
                variant = self.typ.tag_inner_PROPVARIANT()
                variant.vt = 19
                getattr(variant, variant._fields_[4][0]).ulVal = p
                collection.Add(C.pointer(variant))
            value.SetIPortableDevicePropVariantCollectionValue(self.key(1002), collection)
        return value

    def decode_variant(self, buf):
        kind = C.c_ushort.from_buffer(buf).value
        if kind in (19, 10):
            return C.c_uint32.from_buffer(buf, 8).value
        if kind == 21:
            return C.c_uint64.from_buffer(buf, 8).value
        if kind == 31:
            pointer = C.c_void_p.from_buffer(buf, 8).value
            return C.wstring_at(pointer) if pointer else ""
        if kind == (0x1000 | 17):
            class Vector(C.Structure):
                _fields_ = [("count", C.c_uint32), ("data", C.c_void_p)]
            vector = Vector.from_buffer(buf, 8)
            if vector.count > MAX_TRANSFER:
                raise RuntimeError("Unreasonable WPD buffer size")
            return C.string_at(vector.data, vector.count) if vector.count else b""
        if kind == 13:
            pointer = C.c_void_p(C.c_void_p.from_buffer(buf, 8).value)
            count = C.c_ulong()
            self.call(pointer, 3, [C.POINTER(C.c_ulong)], C.byref(count))
            if count.value > 10000:
                raise RuntimeError("Unreasonable WPD collection size")
            result = []
            for i in range(count.value):
                child = C.create_string_buffer(32)
                try:
                    self.call(pointer, 4, [C.c_ulong, C.c_void_p], i, C.byref(child))
                    result.append(self.decode_variant(child))
                finally:
                    self.ole.PropVariantClear(C.byref(child))
            return result
        if kind == 0:
            return None
        raise RuntimeError(f"Unexpected PROPVARIANT type {kind}")

    def execute(self, values):
        response = self.dev.SendCommand(0, values)
        count = C.c_ulong()
        self.call(response, 3, [C.POINTER(C.c_ulong)], C.byref(count))
        result = {}
        for i in range(count.value):
            key = self.typ._tagpropertykey()
            buf = C.create_string_buffer(32)
            try:
                self.call(response, 4, [C.c_ulong, C.c_void_p, C.c_void_p],
                          i, C.byref(key), C.byref(buf))
                names = [x[0] for x in key._fields_]
                category = str(getattr(key, names[0])).lower()
                pid = int(getattr(key, names[1]))
                if category == MTPEXT.lower() or (category == COMMON.lower() and pid == 1003):
                    result[(category, pid)] = self.decode_variant(buf)
            finally:
                self.ole.PropVariantClear(C.byref(buf))
        error = result.get((COMMON.lower(), 1003), 0)
        if error & 0x80000000:
            raise OSError(f"WPD command HRESULT 0x{error:08X}")
        return {pid: val for (category, pid), val in result.items() if category == MTPEXT.lower()}

    @staticmethod
    def response(result):
        return result.get(1003), result.get(1004, [])

    def send(self, opcode, params):
        return self.response(self.execute(self.command(12, opcode, params)))

    def end(self, context):
        value = self.command(17)
        value.SetStringValue(self.key(1006), context)
        return self.response(self.execute(value))

    def read(self, opcode, params):
        begin = self.execute(self.command(13, opcode, params))
        if 1006 not in begin:
            return b"", self.response(begin)
        context = begin[1006]
        total = begin.get(1007)
        if total is None or total < 0 or total > MAX_TRANSFER:
            self.end(context)
            raise RuntimeError(f"Unsupported/unknown transfer size {total!r}")
        chunk_size = min(begin.get(1013, 65536), 65536)
        if chunk_size <= 0:
            self.end(context)
            raise RuntimeError("Invalid transfer buffer size")
        data = bytearray()
        try:
            while len(data) < total:
                length = min(chunk_size, total - len(data))
                value = self.command(15)
                value.SetStringValue(self.key(1006), context)
                value.SetUnsignedIntegerValue(self.key(1008), length)
                buffer = (C.c_ubyte * length)()
                value.SetBufferValue(self.key(1012), buffer, length)
                result = self.execute(value)
                received, payload = result.get(1009), result.get(1012)
                if (not isinstance(payload, bytes) or received != len(payload)
                        or not 0 < received <= length):
                    raise RuntimeError("Invalid/short WPD data read")
                data.extend(payload)
        finally:
            response = self.end(context)
        return bytes(data), response

    def write(self, opcode, params, data):
        if not data or len(data) > MAX_TRANSFER:
            raise ValueError("Invalid data length")
        value = self.command(14, opcode, params)
        value.SetUnsignedLargeIntegerValue(self.key(1007), len(data))
        begin = self.execute(value)
        if 1006 not in begin:
            raise RuntimeError(f"Write transfer context missing: {begin}")
        context = begin[1006]
        chunk_size = min(begin.get(1013, 65536), 65536)
        if chunk_size <= 0:
            self.end(context)
            raise RuntimeError("Invalid transfer buffer size")
        try:
            for start in range(0, len(data), chunk_size):
                block = data[start:start + chunk_size]
                value = self.command(16)
                value.SetStringValue(self.key(1006), context)
                value.SetUnsignedIntegerValue(self.key(1010), len(block))
                buffer = (C.c_ubyte * len(block)).from_buffer_copy(block)
                value.SetBufferValue(self.key(1012), buffer, len(block))
                result = self.execute(value)
                if result.get(1011) != len(block):
                    raise RuntimeError("Short WPD write; do not retry blindly")
        finally:
            response = self.end(context)
        return response

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.dev.Close()


# ---------------------------------------------------------------------------
#  High-level ops (this project) — mirror nzlang/unlock.py, over the WPD transport.
#  WPD handles the MTP session itself, so there is no OpenSession/CloseSession.
#  Vendor opcodes: 0x94FD command, 0x94FE command+data, 0x94FF command+read.
#  Service exit (F002) goes through 0x94FE, as in the upstream WPD code.
# ---------------------------------------------------------------------------
def _ok(resp):
    rc, params = resp
    return rc == 0x2001 and (not params or params[0] == 0x2001)


def _run_sta(func):
    """Ensure COM is initialised on the calling thread, then run func.

    Textual runs backend I/O on a worker thread where comtypes does not auto-init
    COM, so WPD calls fail there unless we CoInitialize first. We do not
    CoUninitialize: tearing COM down from these worker threads crashed the process,
    and leaving it initialised for the thread's life is harmless.
    """
    import comtypes
    try:
        comtypes.CoInitialize()
    except OSError:
        pass  # already initialised on this thread
    return func()


def nikon_present():
    """True if the WPD stack is usable and a Nikon device is attached."""
    if os.name != "nt":
        return False
    try:
        ids = _run_sta(WpdCamera.devices)
    except Exception:
        return False
    return any("vid_04b0" in x.lower() for x in ids)


def _enter_service(cam):
    try:
        cam.send(0x1002, [1])  # ensure an MTP session; 0x201E (already open) is fine
    except OSError:
        pass
    for attempt in range(2):
        if _ok(cam.send(0x94FD, pkt_params(0xF001))):
            return
        if attempt == 0:
            time.sleep(0.4)
    raise RuntimeError("cannot enter service mode (WPD) - is the camera on and awake?")


def _exit_service(cam):
    try:
        cam.send(0x94FE, pkt_params(0xF002))
    except OSError:
        pass


def _read_block(cam):
    data, resp = cam.read(0x94FF, pkt_params(0xF02D, 0, ITEM8_SIZE))
    if not _ok(resp) or len(data) < FLAG_OFFSET + 1:
        raise RuntimeError("config read failed (WPD)")
    return data


def _read_region(cam):
    """Region/destination byte via service sub-command 0xF006; None if unanswered."""
    try:
        data, resp = cam.read(0x94FF, pkt_params(0xF006))
    except OSError:
        return None
    if not _ok(resp) or not data:
        return None
    return data[0]


def _read_status_impl():
    """Return the same status dict the TUI uses, read over WPD."""
    with WpdCamera() as cam:
        info, _ = cam.read(0x1001, [])
        ident = z50data.parse_device_info(info)
        s = {"connected": True, "model": ident.get("model"),
             "firmware": ident.get("version"), "usb": None, "staged": False}
        m = re.search(r"vid_([0-9a-f]{4})&pid_([0-9a-f]{4})", cam.device_id, re.I)
        if m:
            s["usb"] = f"{m.group(1).upper()}:{m.group(2).upper()}"
        try:
            bat, _ = cam.read(0x1015, [0x5001])  # GetDevicePropValue(BatteryLevel)
            s["battery"] = bat[0] if bat else None
        except OSError:
            pass
        try:
            _enter_service(cam)
        except RuntimeError:
            s["asleep"] = True   # device present but off/asleep (service mode denied)
            return s
        try:
            block = _read_block(cam)
            s["block_size"] = len(block)
            s["flag"] = block[FLAG_OFFSET]
            if len(block) >= ITEM8_SIZE:
                s["counter"] = struct.unpack_from("<I", block, z50data.COUNTER_OFFSET)[0]
            s["region"] = _read_region(cam)
        finally:
            _exit_service(cam)
    return s


def _write_flag_impl(value, commit):
    with WpdCamera() as cam:
        _enter_service(cam)
        try:
            rc, p = cam.write(0x94FE, pkt_params(0xF02E, FLAG_OFFSET, 1), bytes([value]))
            if rc != 0x2001 or len(p) < 2 or p[1] != 1:
                raise RuntimeError("write not acknowledged (WPD)")
            if _read_block(cam)[FLAG_OFFSET] != value:
                raise RuntimeError("readback mismatch after write; nothing committed (WPD)")
            if commit:
                if not _ok(cam.send(0x94FD, pkt_params(0xF030))):
                    raise RuntimeError("commit failed (WPD)")
                return ("Unlocked - power-cycle the camera to see every language."
                        if value == 1 else
                        "Locked back to region languages - power-cycle the camera.")
            return ("Previewing all languages (not saved yet)."
                    if value == 1 else
                    "Previewing the region-only set (not saved).")
        finally:
            _exit_service(cam)


def _save_backup_impl(path):
    with WpdCamera() as cam:
        _enter_service(cam)
        try:
            block = _read_block(cam)
        finally:
            _exit_service(cam)
    from pathlib import Path
    dest = Path(path).resolve()
    dest.write_bytes(block)
    return f"Backup saved to {dest}"


# Public entry points — always run the WPD work on a clean STA thread.
def read_status():
    return _run_sta(_read_status_impl)


def write_flag(value, commit):
    return _run_sta(lambda: _write_flag_impl(value, commit))


def save_backup(path):
    return _run_sta(lambda: _save_backup_impl(path))
