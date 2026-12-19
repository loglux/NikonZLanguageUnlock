#!/usr/bin/env python3
"""Nikon Z Language Unlock - cross-platform terminal UI (Textual).

Talks to the camera through backend.py, which picks the transport: WPD (the native
Windows driver, no Zadig) when usable, otherwise USB/libusb. The firmware is never
touched; only the language flag at config-block offset 16.

    nzlang                                         # run against a real camera
    nzlang --allow-commit                          # permit Commit / Revert writes
    nzlang --demo [--state unlocked|staged|locked|asleep|notfound]
    nzlang --screenshot out.svg [--state ...]
"""
from __future__ import annotations

import argparse
from pathlib import Path

from textual import work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Footer, Header, Label, RichLog, Static

from . import __version__, backend, regiondata, z50data


# ---------------------------------------------------------------------------
#  Status (a plain dict) - from backend.read_status(), or synthesised for demo
# ---------------------------------------------------------------------------
def demo_status(state: str) -> dict:
    if state == "notfound":
        return {"connected": False}
    if state == "asleep":
        return {"connected": True, "asleep": True, "model": "Z 50", "firmware": "V2.60"}
    s = {
        "connected": True, "model": "Z 50", "firmware": "V2.60", "usb": "04B0:0444",
        "block_size": z50data.BLOCK_SIZE, "flag": 0, "counter": 1,
        "staged": False, "backup": True, "battery": 85,
        "transport": "MTP (native driver)", "region": 0,
    }
    if state == "staged":
        s["staged"] = True
    elif state == "unlocked":
        s["flag"] = 1
        s["counter"] = 2
    return s


# ---------------------------------------------------------------------------
#  Widgets
# ---------------------------------------------------------------------------
class Confirm(ModalScreen[bool]):
    """A yes/no modal for the writing actions."""

    def __init__(self, message: str) -> None:
        super().__init__()
        self._message = message

    def compose(self) -> ComposeResult:
        with Vertical(id="dialog"):
            yield Label(self._message, id="dialog-msg")
            with Horizontal(id="dialog-buttons"):
                yield Button("Cancel", id="no")
                yield Button("Yes, write", variant="error", id="yes")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "yes")


class UnlockTUI(App):
    TITLE = f"Nikon Z Language Unlock  -  nzlang {__version__}"
    SUB_TITLE = "EXPEED 6 bodies  -  China-region -> full menu languages"

    # Function keys: work on any keyboard layout. Actions are also clickable.
    BINDINGS = [
        Binding("f1", "info", "Info"),
        Binding("f2", "read", "Read backup"),
        Binding("f3", "enable", "Enable"),
        Binding("f4", "commit", "Commit"),
        Binding("f6", "revert", "Revert"),
        Binding("f5", "refresh", "Refresh"),
        Binding("f10", "quit", "Quit"),
    ]

    CSS = """
    Screen { background: $surface; }
    #status {
        height: 3; content-align: left middle; padding: 0 2;
        text-style: bold; margin: 1 1 0 1;
    }
    #status.locked   { background: #e08a1e; color: #1a1205; }
    #status.staged   { background: #3b82f6; color: #07152e; }
    #status.unlocked { background: #2ec96b; color: #06230f; }
    #status.off      { background: #4b5563; color: #ffffff; }
    #cols { height: 1fr; }
    .panel { border: round $panel-lighten-2; padding: 0 1; margin: 1 1 0 1; }
    #left { width: 1fr; } #right { width: 1fr; }
    #actions { height: auto; padding: 1 1 0 1; }
    #actions Button { margin: 0 1 0 0; }
    #log { height: 6; border: round $panel-lighten-1; margin: 1 1 0 1; }
    #dialog { width: 60; height: auto; padding: 1 2; background: $panel; border: round #d64545; }
    #dialog-buttons { height: auto; align: right middle; padding-top: 1; }
    #dialog-buttons Button { margin: 0 0 0 2; }
    """

    def __init__(self, demo: str | None = None, allow_commit: bool = False) -> None:
        super().__init__()
        self._demo = demo
        self._allow = allow_commit
        self._status: dict = {}

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static("", id="status")
        with Horizontal(id="cols"):
            with Vertical(id="left"):
                yield Static(id="analysis", classes="panel")
                yield Static(id="camera", classes="panel")
                yield Static(id="config", classes="panel")
            with Vertical(id="right"):
                yield Static(id="languages", classes="panel")
        with Horizontal(id="actions"):
            yield Button("Info", id="info")
            yield Button("Read backup", id="read")
            yield Button("Enable (stage)", variant="success", id="enable")
            yield Button("Commit", variant="error", id="commit")
            yield Button("Revert", id="revert")
            yield Button("Refresh", variant="primary", id="refresh")
        yield RichLog(id="log", markup=True)
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#analysis", Static).border_title = "Analysis  (why this verdict)"
        self.query_one("#camera", Static).border_title = "Camera  (device)"
        self.query_one("#config", Static).border_title = "Config block"
        self.query_one("#languages", Static).border_title = "Menu languages  (exposed by the flag)"
        self.query_one("#read", Button).tooltip = (
            "Saves the config block to backup.bin in the folder you launched from")
        if self._demo:
            mode = f"demo ({self._demo})"
        else:
            commits = "allowed" if self._allow else "locked (--allow-commit off)"
            mode = f"backend: {backend.backend_name()} - commits {commits}"
        self.log_line(f"[dim]{mode}[/]")
        self.action_refresh()

    # -- helpers ---------------------------------------------------------
    def log_line(self, text: str) -> None:
        self.query_one("#log", RichLog).write(text)

    def render_status(self, s: dict) -> None:
        self._status = s
        status = self.query_one("#status", Static)
        status.remove_class("locked", "staged", "unlocked", "off")

        def step(ok, name, detail):
            glyph = {"ok": "[#2ec96b]✓[/]", "no": "[#ff6b6b]✗[/]"}.get(ok, "[#f0b429]~[/]")
            return f"{glyph} [b]{name}[/]  [dim]{detail}[/]"

        def dim_all():
            for wid in ("analysis", "camera", "config", "languages"):
                self.query_one(f"#{wid}", Static).update("[dim]-[/]")

        if not s.get("connected"):
            status.add_class("off")
            status.update("●  CAMERA NOT FOUND  -  connect it over USB and switch it on")
            dim_all()
            return

        if s.get("asleep"):
            status.add_class("off")
            status.update("●  CAMERA IS OFF OR ASLEEP  -  switch it on, then press F5")
            self.query_one("#analysis", Static).update(
                f"[#2ec96b]✓[/] [b]Camera detected[/]  [dim]{s.get('model', '?')} on USB[/]\n\n"
                "[#f0b429]The camera is off or asleep, so its settings can't be read.[/]\n"
                "Switch the camera on, then press [b]F5[/] to refresh.")
            self.query_one("#camera", Static).update(
                f"Model       [b]{s.get('model', '?')}[/]\n"
                f"Firmware    [b]{s.get('firmware', '?')}[/]\n"
                f"Mode        {s.get('transport', '-')}")
            self.query_one("#config", Static).update("[dim]-[/]")
            self.query_one("#languages", Static).update("[dim]-[/]")
            return

        flag, staged = int(s.get("flag", 0)), bool(s.get("staged"))
        if flag == 1:
            status.add_class("unlocked")
            status.update("●  UNLOCKED  -  full language set is active")
        elif staged:
            status.add_class("staged")
            status.update("●  STAGED  -  previewable; Commit to keep")
        else:
            status.add_class("locked")
            status.update("●  LOCKED  -  only Chinese + English; press Enable")

        flag_step = ("ok", "unlocked (0x01)") if flag == 1 else (
            ("wait", "staged 0x01 - not saved") if staged else ("no", "locked (0x00)"))
        block_ok = "ok" if s.get("block_size") == z50data.BLOCK_SIZE else "wait"
        self.query_one("#analysis", Static).update("\n".join([
            step("ok", "Camera connected", "Nikon USB device present"),
            step("ok", "Model / firmware", f"{s.get('model', '?')}  {s.get('firmware', '?')}"),
            step(block_ok, "Config block read", f"{s.get('block_size', '-')} bytes"),
            step(flag_step[0], "Language flag [16]", flag_step[1]),
            step("ok" if s.get("backup") else "no", "Backup saved",
                 "backup.bin present" if s.get("backup") else "none yet - press Read backup"),
        ]))
        bat = s.get("battery")
        if bat is None:
            bat_txt = "-"
        elif bat < 20:
            bat_txt = f"[#f0b429]{bat}%  (low)[/]"   # camera runs on USB power while connected
        else:
            bat_txt = f"{bat}%"
        self.query_one("#camera", Static).update(
            f"Model       [b]{s.get('model', '?')}[/]\n"
            f"Firmware    [b]{s.get('firmware', '?')}[/]\n"
            f"Mode        {s.get('transport', '-')}\n"
            f"USB id      {s.get('usb') or '-'}\n"
            f"Battery     {bat_txt}")
        rd = regiondata.describe(s.get("model"), flag, s.get("region"))
        region = s.get("region")
        if region is None:
            region_txt = "[dim]-[/]"
        else:
            mk = rd.get("market")
            region_txt = f"[b]{region}[/]" + (f"  ({mk})" if mk else "")
            if not rd.get("supported"):
                region_txt += "  [dim](сырой - модель не в таблице)[/]"
        self.query_one("#config", Static).update(
            f"Block size     {s.get('block_size', '-')} bytes\n"
            f"Flag [16]      [b]0x{flag:02X}[/]  ({'unlocked' if flag == 1 else 'locked'})\n"
            f"Region         {region_txt}\n"
            f"Write counter  {s.get('counter', '-')}")

        # Languages panel: full set when unlocked/staged; the region's own set when
        # locked and the model/region is known; else the generic fallback.
        if flag == 1 or staged:
            langs = z50data.language_set(flag, staged)
            cap = f"{len(langs)} languages (+ others)"
        elif rd.get("languages"):
            langs = rd["languages"]
            cap = f"region {region} set ({len(langs)})"
        else:
            langs = z50data.language_set(flag, staged)
            cap = f"{len(langs)} languages"
        note = "   [dim]staged, not saved[/]" if (staged and flag != 1) else ""
        self.query_one("#languages", Static).update(
            "   ".join(langs) + f"\n\n[dim]{cap}[/]{note}")

    # -- actions ---------------------------------------------------------
    def action_refresh(self) -> None:
        if self._demo:
            self.render_status(demo_status(self._demo))
            return
        self.log_line("reading camera ...")
        self._do_read()

    @work(thread=True)
    def _do_read(self) -> None:
        s = backend.read_status()
        self.call_from_thread(self.render_status, s)
        if s.get("error"):
            self.call_from_thread(self.log_line, f"[#ff6b6b]{s['error']}[/]")

    def action_info(self) -> None:
        s = self._status
        self.log_line(f"{s.get('model', '?')}  firmware {s.get('firmware', '?')}"
                      if s.get("connected") else "no camera")

    def action_read(self) -> None:
        if self._demo:
            self.log_line(f"demo: backup -> {Path('backup.bin').resolve()} (131068 bytes)")
            return
        self._run_write(backend.save_backup, refresh=True)

    def action_enable(self) -> None:
        if self._demo:
            self._demo = "staged"
            self.render_status(demo_status(self._demo))
            self.log_line("demo: staged flag[16]=0x01 (NOT committed)")
            return
        self._run_write(lambda: backend.apply_flag(1, commit=False), refresh=True)

    def action_commit(self) -> None:
        self._guarded_write(
            "Commit flag[16]=0x01 permanently to the camera?\n"
            "This increments the write counter.",
            lambda: backend.apply_flag(1, commit=True),
            demo_state="unlocked", demo_msg="demo: COMMITTED flag[16]=0x01")

    def action_revert(self) -> None:
        self._guarded_write(
            "Revert flag[16]=0x00 (locked: Chinese + English)?\n"
            "This increments the write counter.",
            lambda: backend.apply_flag(0, commit=True),
            demo_state="locked", demo_msg="demo: reverted flag[16]=0x00")

    def _guarded_write(self, message, fn, demo_state, demo_msg) -> None:
        if self._demo:
            self._confirm_demo(message, demo_state, demo_msg)
            return

        def after(ok: bool) -> None:
            if not ok:
                return
            if not self._allow:
                self.log_line("[#f0b429]refused: pass --allow-commit to permit a write[/]")
                return
            self._run_write(fn, refresh=True)

        self.push_screen(Confirm(message), after)

    def _confirm_demo(self, message, demo_state, demo_msg) -> None:
        def after(ok: bool) -> None:
            if ok:
                self._demo = demo_state
                self.render_status(demo_status(self._demo))
                self.log_line(demo_msg)

        self.push_screen(Confirm(message), after)

    @work(thread=True)
    def _run_write(self, fn, refresh: bool = False) -> None:
        try:
            msg = fn()
        except Exception as exc:  # noqa: BLE001 - surface any device error in the log
            msg = f"error: {exc}"
        self.call_from_thread(self.log_line, msg)
        if refresh:
            s = backend.read_status()
            self.call_from_thread(self.render_status, s)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        action = {"info": self.action_info, "read": self.action_read, "enable": self.action_enable,
                  "commit": self.action_commit, "revert": self.action_revert,
                  "refresh": self.action_refresh}.get(event.button.id)
        if action:
            action()


def _screenshot(path: str, state: str) -> None:
    import asyncio

    app = UnlockTUI(demo=state)

    async def run() -> None:
        async with app.run_test(size=(118, 40)) as pilot:
            await pilot.pause()
            app.save_screenshot(path)

    asyncio.run(run())


def main() -> None:
    ap = argparse.ArgumentParser(description="Nikon Z Language Unlock (TUI)")
    ap.add_argument("--version", action="version", version=f"nzlang {__version__}")
    ap.add_argument("--demo", action="store_true", help="run with sample data, no camera")
    ap.add_argument("--state", default="unlocked",
                    choices=("locked", "staged", "unlocked", "asleep", "notfound"))
    ap.add_argument("--allow-commit", action="store_true", help="permit Commit/Revert writes")
    ap.add_argument("--screenshot", help="render a screenshot (SVG) and exit")
    args = ap.parse_args()
    if args.screenshot:
        _screenshot(args.screenshot, args.state)
        return
    UnlockTUI(demo=args.state if args.demo else None, allow_commit=args.allow_commit).run()


if __name__ == "__main__":
    main()
