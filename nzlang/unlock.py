#!/usr/bin/env python3
"""Unlock the full menu-language list on Nikon Z-series bodies (EXPEED 6).

Writes ONE byte in the camera's configuration block and commits it. No firmware
is modified and no signature is bypassed.

Tested on: Nikon Z 50 C 2.60 (this project), Z 5 C 1.50, Z fc C 1.81.
Method from: https://github.com/summershrimp/NikonUnlock (Z6/Z7).

This is a cleaned, English-only rework of nikon-z-region-unlock/unlock.py
(MIT; see THIRD_PARTY_NOTICES.md). Behaviour and the CLI are unchanged; the only
addition is a write-counter line. We also dropped one thing upstream required:
the WinUSB/Zadig driver step it told Windows users to install — nzlang ships a
native WPD/MTP transport (nzlang/wpd.py), so on Windows no Zadig is needed at
all. Diagnostics go to stderr so stdout stays machine-readable for the GUI.

Requires Python 3.10+, pyusb and libusb. This is the libusb backend, used on
Linux/macOS; on Windows the nzlang app uses the native WPD transport instead.

Usage:
    python unlock.py info                 # model / firmware
    python unlock.py read  --out cfg.bin  # read the config block
    python unlock.py enable               # stage flag=1, no commit
    python unlock.py enable  --commit     # stage and commit
    python unlock.py disable --commit     # restore flag=0

Read README.md before running. Modifying camera configuration is at your own risk.
"""
from __future__ import annotations

import argparse
import pathlib
import struct
import sys

try:
    import usb.backend.libusb1
    import usb.core
    import usb.util
except ImportError:
    sys.exit("pyusb is missing: pip install pyusb libusb-package")

NIKON_VID = 0x04B0
ITEM8_SIZE = 0x1FFFC
FLAG_OFFSET = 16
COUNTER_OFFSET = 0x1FFF8


def _warn(message):
    """Send a diagnostic to stderr, keeping stdout machine-readable."""
    print(message, file=sys.stderr)


def backend():
    # Look for a libusb bundled by libusb-package (or dropped next to the script)
    # without importing that package, whose import can pull in optional
    # dependencies that are not always present.
    dll = {"win32": "libusb-1.0.dll", "darwin": "libusb-1.0.dylib"}.get(
        sys.platform, "libusb-1.0.so")
    here = pathlib.Path(__file__).resolve().parent
    for entry in [str(here), *sys.path]:
        for cand in (pathlib.Path(entry) / "libusb_package" / dll,
                     pathlib.Path(entry) / dll):
            if cand.is_file():
                return usb.backend.libusb1.get_backend(
                    find_library=lambda _, p=str(cand): p)
    return usb.backend.libusb1.get_backend()


def pkt_params(cmd, *args):
    if len(args) > 4:
        raise ValueError("at most four arguments")
    return [cmd, *args, *([0] * (4 - len(args)))]


class Camera:
    def __init__(self, dev, ep_out, ep_in):
        self.dev, self.ep_out, self.ep_in = dev, ep_out, ep_in
        self.tid = 1

    # -- transport -------------------------------------------------------
    def drain(self, rounds=8):
        for _ in range(rounds):
            try:
                self.dev.read(self.ep_in, 512, 200)
            except usb.core.USBError:
                return

    def _read(self, timeout=6000):
        buf = self.dev.read(self.ep_in, 512, timeout)
        total = struct.unpack_from("<I", buf, 0)[0]
        while len(buf) < total:
            buf += self.dev.read(self.ep_in, 512, timeout)
        return buf[:total]

    def command(self, code, params=(), data=None):
        tid = self.tid
        self.tid += 1
        head = struct.pack("<IHHI", 12 + 4 * len(params), 1, code, tid)
        head += b"".join(struct.pack("<I", p) for p in params)
        self.dev.write(self.ep_out, head, 6000)
        if data is not None:
            dpkt = struct.pack("<IHHI", 12 + len(data), 2, code, tid) + data
            self.dev.write(self.ep_out, dpkt, 6000)
        payload = b""
        while True:
            pkt = self._read()
            length, ptype, rcode, _ = struct.unpack_from("<IHHI", pkt, 0)
            if ptype == 2:
                payload += pkt[12:]
                continue
            if ptype == 3:
                n = (length - 12) // 4
                params_out = list(struct.unpack_from(f"<{n}I", pkt, 12)) if n else []
                return rcode, params_out, payload
            return 0x2000, [], payload

    # -- session ---------------------------------------------------------
    def open_session(self):
        rc, _, _ = self.command(0x1002, [1])
        if rc == 0x201E:
            raise RuntimeError(
                "camera reports an open session; unplug/replug or power-cycle it")
        if rc != 0x2001:
            raise RuntimeError(f"OpenSession failed: 0x{rc:04X}")

    def close_session(self):
        try:
            self.command(0x1003)
        except usb.core.USBError as exc:
            _warn(f"close_session ignored: {exc}")


def find_camera(pid=None):
    be = backend()
    devs = [d for d in usb.core.find(find_all=True, backend=be)
            if d.idVendor == NIKON_VID and (pid is None or d.idProduct == pid)]
    for dev in devs:
        try:
            cfg = dev.get_active_configuration()
            intf = next((i for i in cfg if i.bInterfaceClass == 6), cfg[(0, 0)])
            usb.util.claim_interface(dev, intf.bInterfaceNumber)
            ep_out = ep_in = None
            for ep in intf:
                bulk = (ep.bmAttributes & 3) == 2
                if bulk and ep.bEndpointAddress & 0x80 and ep_in is None:
                    ep_in = ep.bEndpointAddress
                elif bulk and not ep.bEndpointAddress & 0x80 and ep_out is None:
                    ep_out = ep.bEndpointAddress
            if ep_out and ep_in:
                return dev, ep_out, ep_in
        except usb.core.USBError as exc:
            _warn(f"skipping device: {exc}")
            continue
    return None, None, None


def device_info(cam):
    rc, _, data = cam.command(0x1001)
    if rc != 0x2001 or len(data) < 12:
        return {}
    pos = 0

    def take(n):
        nonlocal pos
        v = data[pos:pos + n]
        pos += n
        return v

    def string():
        n = take(1)[0]
        return take(n * 2).decode("utf-16-le", "replace").rstrip("\x00") if n else ""

    take(8)
    string()
    take(2)
    for _ in range(5):
        n = struct.unpack("<I", take(4))[0]
        take(n * 2)
    return dict(zip(("manufacturer", "model", "version", "serial"),
                    (string() for _ in range(4)), strict=False))


def enter_service(cam):
    rc, p, _ = cam.command(0x94FD, pkt_params(0xF001))
    if rc != 0x2001 or not p or p[0] != 0x2001:
        raise RuntimeError(f"cannot enter service mode (rc=0x{rc:04X}, {p})")


def exit_service(cam):
    try:
        cam.command(0x94FD, pkt_params(0xF002))
    except usb.core.USBError as exc:
        _warn(f"exit_service ignored: {exc}")


def read_config(cam):
    rc, p, data = cam.command(0x94FF, pkt_params(0xF02D, 0, ITEM8_SIZE))
    if rc != 0x2001 or not p or p[0] != 0x2001:
        raise RuntimeError(f"config read failed (rc=0x{rc:04X}, {p})")
    if len(data) < FLAG_OFFSET + 1:
        raise RuntimeError(f"short config read: {len(data)} bytes")
    return data


def read_region(cam):
    """Read the camera region/destination byte (service sub-command 0xF006).

    Read-only and optional: returns the region code (int) or None if the camera
    does not answer. The byte comes back in the response data (first byte).
    """
    try:
        rc, p, data = cam.command(0x94FF, pkt_params(0xF006))
    except usb.core.USBError:
        return None
    if rc != 0x2001:
        return None
    if data:
        return data[0]
    if len(p) >= 2:
        return p[1] & 0xFF
    return None


def write_flag(cam, value):
    rc, p, _ = cam.command(0x94FE, pkt_params(0xF02E, FLAG_OFFSET, 1),
                           bytes([value]))
    if rc != 0x2001 or len(p) < 2 or p[1] != 1:
        raise RuntimeError(f"write not acknowledged (rc=0x{rc:04X}, {p})")


def commit(cam):
    rc, p, _ = cam.command(0x94FD, pkt_params(0xF030))
    if rc != 0x2001 or (p and p[0] != 0x2001):
        raise RuntimeError(f"commit failed (rc=0x{rc:04X}, {p})")


def _report_block(before):
    print(f"config block: {len(before)} bytes, flag[16]=0x{before[FLAG_OFFSET]:02X}")
    if len(before) >= ITEM8_SIZE:
        counter = struct.unpack_from("<I", before, COUNTER_OFFSET)[0]
        print(f"write counter at 0x1FFF8 = {counter}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=("info", "read", "enable", "disable"))
    ap.add_argument("--out", default="config-backup.bin")
    ap.add_argument("--commit", action="store_true",
                    help="actually persist the change")
    ap.add_argument("--pid", type=lambda x: int(x, 0), default=None,
                    help="select camera by USB product id, e.g. 0x0448")
    args = ap.parse_args()

    dev, ep_out, ep_in = find_camera(args.pid)
    if dev is None:
        sys.exit("no Nikon camera found over libusb; is it connected and switched on? "
                 "(on Windows, run the nzlang app, which uses the native WPD driver)")

    cam = Camera(dev, ep_out, ep_in)
    cam.drain()
    cam.open_session()
    try:
        ident = device_info(cam)
        serial = (ident.get("serial") or "").strip("\x00 \t\r\n")
        # Some states mask the serial as all zeros; hide it rather than print a
        # confusing placeholder.
        tail = f"  serial {serial}" if serial.strip("0") else ""
        print(f"{ident.get('model', '?')}  firmware {ident.get('version', '?')}{tail}")

        if args.action == "info":
            return 0

        enter_service(cam)
        try:
            before = read_config(cam)
            _report_block(before)

            if args.action == "read":
                pathlib.Path(args.out).write_bytes(before)
                print(f"saved to {args.out}")
                return 0

            target = 1 if args.action == "enable" else 0
            write_flag(cam, target)
            staged = read_config(cam)
            if staged[FLAG_OFFSET] != target:
                sys.exit("readback mismatch after write; nothing committed")
            print(f"staged flag[16]=0x{staged[FLAG_OFFSET]:02X}")

            if not args.commit:
                print("\nNOT committed. Power-cycle to discard. "
                      "Re-run with --commit to persist.")
                return 0

            commit(cam)
            after = read_config(cam)
            if after[FLAG_OFFSET] != target:
                sys.exit("post-commit readback mismatch")
            print("\nCOMMITTED. Power the camera off and on, then check the "
                  "language menu.")
        finally:
            exit_service(cam)
    finally:
        cam.close_session()
    return 0


if __name__ == "__main__":
    sys.exit(main())
