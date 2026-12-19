#!/usr/bin/env python3
"""Nikon Z Language Unlock - cross-platform terminal UI (Textual).

Talks to the camera through backend.py, which picks the transport: WPD (the native
Windows driver, no Zadig) when usable, otherwise USB/libusb. The firmware is never
touched; only the one setting that reveals the full language menu.

    nzlang                                         # run against a real camera
    nzlang --allow-commit                          # permit Commit / Revert writes
    nzlang --demo [--state unlocked|staged|locked|asleep|notfound]
    nzlang --screenshot out.svg [--state ...] [--tab status|langs|details|help]
"""
from __future__ import annotations

import argparse
from pathlib import Path

from textual import work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import (
    Button,
    Checkbox,
    Footer,
    Header,
    Label,
    RichLog,
    Static,
    TabbedContent,
    TabPane,
)

from . import __version__, backend, regiondata, z50data

# Tab ids in cycle order (F1 steps through them).
_TAB_ORDER = ["tab-status", "tab-langs", "tab-details", "tab-help"]

_BUTTON_TIPS = {
    "read": "Save the camera's current settings to backup.bin before you change anything.",
    "enable": "Preview the full menu - staged only, nothing is written until you Unlock.",
    "commit": ("Unlock: save the full language menu to the camera permanently "
               "(needs --allow-commit)."),
    "revert": ("Lock: save the camera back to its region-only languages, permanently "
               "(needs --allow-commit)."),
    "refresh": "Read the camera again.",
}

_HELP = """\
[b]What this does[/]
  Reveals every menu language on a Nikon Z camera that shipped with only a
  few. It changes one camera setting - never the firmware - and it is reversible.

[b]Turn all languages on - 3 steps[/]
  1.  [b]Read backup[/]  (F2)    Saves backup.bin. Do this first.
  2.  [b]Preview[/]      (F3)    Stages the full menu so you can check it - not saved yet.
  3.  [b]Unlock[/]       (F4)    Saves it to the camera for good.
      Unlock only works if you start the app with  --allow-commit .

[b]Undo[/]
  [b]Lock[/]  (F6)   Writes the camera back to its region-only languages (permanent).
             Or restore the backup.bin you saved.

[b]A note on writes[/]
  Unlock and Lock both write to the camera, and its write counter rises by
  one each time and never resets - so don't toggle them for fun.

[b]Other keys[/]
  [b]Refresh[/] (F5) reads the camera again  ·  [b]F1[/] switches tabs  ·  [b]F10[/] quits.

[b]Good to know[/]
  Only two bytes change, and the camera works normally afterwards.
  The [b]Details[/] tab explains every value this screen shows.
"""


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
        "transport": "MTP (native driver)", "region": 1,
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
    SUB_TITLE = "reveal every menu language on region-locked Nikon Z bodies"

    # Function keys: work on any keyboard layout. Actions are also clickable,
    # and the tab bar can be clicked or walked with the arrow keys.
    BINDINGS = [
        Binding("f1", "cycle_tab", "Switch tab"),
        Binding("f2", "read", "Read backup"),
        Binding("f3", "enable", "Preview"),
        Binding("f4", "commit", "Unlock"),
        Binding("f6", "revert", "Lock"),
        Binding("f5", "refresh", "Refresh"),
        Binding("f10", "quit", "Quit"),
    ]

    # A calm GitHub-dark palette; the verdict bar carries the one strong colour.
    CSS = """
    Screen { background: #0d1117; }
    Header { background: #161b22; }
    Footer { background: #161b22; }
    #status {
        height: 3; content-align: left middle; padding: 0 2;
        text-style: bold; margin: 1 1 0 1;
    }
    #status.locked   { background: #bb8009; color: #fff8e6; }
    #status.staged   { background: #1f6feb; color: #eaf2ff; }
    #status.unlocked { background: #238636; color: #eafff0; }
    #status.off      { background: #545d68; color: #ffffff; }
    #hint { height: 1; color: #7d8590; padding: 0 2; margin: 1 1 1 1; }
    #tabs { height: 1fr; margin: 0 1; }
    Tabs { background: #161b22; }
    Tab { padding: 0 2; color: #8b949e; }
    Tab.-active { background: #1f6feb; color: #ffffff; text-style: bold; }
    #cols { height: 1fr; }
    .panel { border: round #30363d; padding: 1 2; height: 1fr; background: #0d1117; }
    #analysis { width: 1fr; margin-right: 1; }
    #camera { width: 1fr; }
    #actions { height: auto; padding: 0 1 0 1; }
    #actions Button { margin: 0 1 0 0; }
    #logchk { margin: 1 0 0 1; height: auto; background: transparent; color: #9aa7b4; }
    #log { height: 5; border: round #30363d; margin: 0 1 0 1; }
    #dialog { width: 62; height: auto; padding: 1 2; background: #161b22; border: round #bb8009; }
    #dialog-buttons { height: auto; align: right middle; padding-top: 1; }
    #dialog-buttons Button { margin: 0 0 0 2; }
    """

    def __init__(self, demo: str | None = None, allow_commit: bool = False,
                 logfile: str | None = None) -> None:
        super().__init__()
        self._demo = demo
        self._allow = allow_commit
        self._logfile = logfile
        self._logpath = logfile or "nzlang.log"
        self._status: dict = {}
        self._backend_name = "demo" if demo else ""

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static("", id="status")
        yield Static(
            "Four tabs below - click one, or press F1 to cycle through them.",
            id="hint")
        with TabbedContent(id="tabs"):
            with TabPane("Status", id="tab-status"):
                with Horizontal(id="cols"):
                    yield Static(id="analysis", classes="panel")
                    yield Static(id="camera", classes="panel")
            with TabPane("Languages", id="tab-langs"):
                yield Static(id="languages", classes="panel")
            with TabPane("Details", id="tab-details"):
                yield Static(id="config", classes="panel")
                yield Checkbox("Save a log file (nzlang.log)",
                               value=bool(self._logfile), id="logchk")
            with TabPane("Help", id="tab-help"):
                yield Static(_HELP, id="help", classes="panel")
        with Horizontal(id="actions"):
            yield Button("Read backup", id="read")
            yield Button("Preview", variant="success", id="enable")
            yield Button("Unlock", variant="error", id="commit")
            yield Button("Lock", variant="warning", id="revert")
            yield Button("Refresh", variant="primary", id="refresh")
        yield RichLog(id="log", markup=True)
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#analysis", Static).border_title = "At a glance"
        self.query_one("#camera", Static).border_title = "Camera"
        self.query_one("#config", Static).border_title = "Technical details"
        self.query_one("#languages", Static).border_title = "Menu languages"
        self.query_one("#help", Static).border_title = "Help"
        for btn_id, tip in _BUTTON_TIPS.items():
            self.query_one(f"#{btn_id}", Button).tooltip = tip
        if self._demo:
            mode = f"demo ({self._demo})"
        else:
            self._backend_name = backend.backend_name()
            commits = "allowed" if self._allow else "off (pass --allow-commit)"
            mode = f"backend: {self._backend_name} · commits {commits}"
        self.log_line(f"[dim]{mode}[/]")
        self.action_refresh()

    # -- helpers ---------------------------------------------------------
    def log_line(self, text: str) -> None:
        """Write one feedback line to the bottom log pane, and - when the Details
        'Save a log file' box is ticked - append it (without markup) to the file."""
        self.query_one("#log", RichLog).write(text)
        if self._logfile:
            try:
                import datetime
                import re
                plain = re.sub(r"\[/?[^\]]*\]", "", text)
                stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                with open(self._logfile, "a", encoding="utf-8") as fh:
                    fh.write(f"{stamp}  {plain}\n")
            except OSError:
                pass

    def action_cycle_tab(self) -> None:
        tabs = self.query_one("#tabs", TabbedContent)
        try:
            i = (_TAB_ORDER.index(tabs.active) + 1) % len(_TAB_ORDER)
        except ValueError:
            i = 0
        tabs.active = _TAB_ORDER[i]

    def render_status(self, s: dict) -> None:
        self._status = s
        status = self.query_one("#status", Static)
        status.remove_class("locked", "staged", "unlocked", "off")

        def step(ok, name, detail):
            glyph = {"ok": "[#3fb950]✓[/]", "no": "[#ff7b72]✗[/]"}.get(ok, "[#e3b341]~[/]")
            return f"{glyph} [b]{name}[/]  [dim]{detail}[/]"

        def dim_all():
            for wid in ("analysis", "camera", "config", "languages"):
                self.query_one(f"#{wid}", Static).update("[dim]-[/]")

        if not s.get("connected"):
            status.add_class("off")
            status.update("●  NO CAMERA  -  connect it over USB and switch it on")
            dim_all()
            return

        if s.get("asleep"):
            status.add_class("off")
            status.update("●  CAMERA ASLEEP  -  switch it on, then press F5")
            self.query_one("#analysis", Static).update(
                f"[#3fb950]✓[/] [b]Camera detected[/]  [dim]{s.get('model', '?')} on USB[/]\n\n"
                "[#e3b341]It is off or asleep, so its settings can't be read.[/]\n"
                "Switch the camera on, then press [b]F5[/] to refresh.")
            gen = regiondata.expeed_generation(s.get("model"))
            gen_sfx = f"  [dim]({gen})[/]" if gen else ""
            self.query_one("#camera", Static).update(
                f"Model      [b]{s.get('model', '?')}[/]{gen_sfx}\n"
                f"Firmware   [b]{s.get('firmware', '?')}[/]\n"
                f"Mode       {s.get('transport', '-')}")
            self.query_one("#config", Static).update("[dim]-[/]")
            self.query_one("#languages", Static).update("[dim]-[/]")
            return

        flag, staged = int(s.get("flag", 0)), bool(s.get("staged"))
        if flag == 1:
            status.add_class("unlocked")
            status.update("●  ALL LANGUAGES  -  every menu language is available")
        elif staged:
            status.add_class("staged")
            status.update("●  PREVIEW  -  all languages staged; press Unlock to keep")
        else:
            status.add_class("locked")
            status.update("●  REGION-LOCKED  -  only your region's languages; "
                          "press Preview, then Unlock")

        lang_state = ("ok", "ON - all languages") if flag == 1 else (
            ("wait", "staged - not saved") if staged else ("no", "OFF - region set only"))
        block_ok = "ok" if s.get("block_size") == z50data.BLOCK_SIZE else "wait"
        self.query_one("#analysis", Static).update("\n".join([
            step("ok", "Camera connected", "Nikon USB device present"),
            step("ok", "Model / firmware", f"{s.get('model', '?')}  {s.get('firmware', '?')}"),
            step(block_ok, "Settings read", f"{s.get('block_size', '-')} bytes"),
            step(lang_state[0], "All menu languages", lang_state[1]),
            step("ok" if s.get("backup") else "no", "Backup saved",
                 "backup.bin present" if s.get("backup") else "none yet - press Read backup"),
        ]))

        region = s.get("region")
        market = regiondata.region_market(region) if region is not None else None
        if region is None:
            region_txt = "[dim]not read[/]"
        else:
            region_txt = f"[b]{region}[/]" + (f"   {market}" if market else "")

        # Languages line: the plain answer to "what can I pick in the menu?"
        if staged:
            lang_txt = "[#e3b341]All - preview, not saved yet[/]"
        elif flag == 1:
            lang_txt = "[#3fb950]All available (unlocked)[/]"
        elif flag == 0:
            names = regiondata.region_language_names(region) if region is not None else None
            lang_txt = "[#f0b429]Locked to region[/]" + (
                f"   {', '.join(names)}" if names else "")
        else:
            lang_txt = "[dim]not read[/]"

        bat = s.get("battery")
        if bat is None:
            bat_txt = "-"
        elif bat < 20:
            bat_txt = f"[#e3b341]{bat}%  (low)[/]"   # camera runs on USB power while connected
        else:
            bat_txt = f"{bat}%"
        gen = regiondata.expeed_generation(s.get("model"))
        gen_sfx = f"  [dim]({gen})[/]" if gen else ""
        self.query_one("#camera", Static).update(
            f"Model      [b]{s.get('model', '?')}[/]{gen_sfx}\n"
            f"Firmware   [b]{s.get('firmware', '?')}[/]\n"
            f"Region     {region_txt}\n"
            f"Languages  {lang_txt}\n"
            f"Mode       {s.get('transport', '-')}\n"
            f"USB id     {s.get('usb') or '-'}\n"
            f"Battery    {bat_txt}")

        # Technical details tab: each value with a plain-language line under it.
        lang_on = "ON" if flag == 1 else ("staged" if staged else "OFF")
        backup_txt = "backup.bin present" if s.get("backup") else "none yet"
        self.query_one("#config", Static).update("\n".join([
            f"[b]All menu languages[/]   {lang_on}",
            "  [dim]The one setting this tool changes. ON = every language, "
            "OFF = your region's only. (stored at offset 16)[/]",
            f"[b]Region code[/]          {region_txt}",
            "  [dim]The camera's market / destination. While locked, it decides which "
            "languages appear.[/]",
            f"[b]Write counter[/]        {s.get('counter', '-')}",
            "  [dim]How many times settings were saved to the camera - rises by one on "
            "each Commit or Re-lock, and never resets.[/]",
            f"[b]Settings block[/]       {s.get('block_size', '-')} bytes",
            "  [dim]Size of the settings area read back; a check that the read worked.[/]",
            f"[b]Transport[/]            {s.get('transport', '-')}   [dim]·[/]   "
            f"[b]backend[/] {self._backend_name or '-'}",
            "  [dim]How the tool talks to the camera over USB.[/]",
            f"[b]Backup file[/]          {backup_txt}",
            "  [dim]A saved copy of the settings, in the folder you launched from.[/]",
        ]))

        # Languages tab: the full set when on/staged; otherwise the region's own
        # set when we can name it, else the full set shown as what Enable exposes.
        if flag == 1 or staged:
            langs = z50data.LANG_FULL
            head = f"[b]All menu languages - {len(langs)}[/]"
            note = "  [#e3b341](preview, not saved)[/]" if (staged and flag != 1) else ""
            sub = "Every language above is available in the camera menu."
        else:
            region_langs = (regiondata.region_language_names(region)
                            if region is not None else None)
            note = ""
            if region_langs:
                langs = region_langs
                where = f"Region {region}" + (f" - {market}" if market else "")
                head = f"[b]{where}: {len(langs)} languages[/]"
                sub = "This is what the camera shows now. Press Enable to get all of them."
            else:
                langs = z50data.LANG_FULL
                head = f"[b]Locked - press Enable for all {len(langs)}[/]"
                sub = "The list above is the full set that unlocking exposes."
        body = "   ".join(langs)
        self.query_one("#languages", Static).update(f"{head}{note}\n\n{body}\n\n[dim]{sub}[/]")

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

    def action_read(self) -> None:
        if self._demo:
            self.log_line(f"demo: backup would be saved to {Path('backup.bin').resolve()}")
            return
        self._run_write(backend.save_backup, refresh=True)

    def action_enable(self) -> None:
        if self._demo:
            self._demo = "staged"
            self.render_status(demo_status(self._demo))
            self.log_line("demo: previewing all languages (not saved yet)")
            return
        self._run_write(lambda: backend.apply_flag(1, commit=False), refresh=True)

    def action_commit(self) -> None:
        self._guarded_write(
            "Unlock all menu languages on the camera, permanently?\n"
            "This writes to the camera: the write counter rises by one and never "
            "resets, so avoid toggling needlessly.",
            lambda: backend.apply_flag(1, commit=True),
            demo_state="unlocked", demo_msg="demo: unlocked - all languages ON")

    def action_revert(self) -> None:
        self._guarded_write(
            "Lock the camera back to its region-only languages, permanently?\n"
            "This writes to the camera: the write counter rises by one and never "
            "resets, so avoid toggling needlessly.",
            lambda: backend.apply_flag(0, commit=True),
            demo_state="locked", demo_msg="demo: locked back to region")

    def _guarded_write(self, message, fn, demo_state, demo_msg) -> None:
        if self._demo:
            self._confirm_demo(message, demo_state, demo_msg)
            return

        def after(ok: bool) -> None:
            if not ok:
                return
            if not self._allow:
                self.log_line("[#f0b429]Writing is off - start the app with --allow-commit.[/]")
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
        except Exception as exc:  # noqa: BLE001 - surface any device error as a toast
            msg = f"error: {exc}"
        shown = f"[#ff6b6b]{msg}[/]" if msg.lower().startswith("error") else msg
        self.call_from_thread(self.log_line, shown)
        if refresh:
            s = backend.read_status()
            self.call_from_thread(self.render_status, s)

    def on_checkbox_changed(self, event: Checkbox.Changed) -> None:
        if event.checkbox.id == "logchk":
            self._logfile = self._logpath if event.value else None
            self.log_line(f"[dim]saving a log to {self._logpath}[/]" if event.value
                          else "[dim]log file off[/]")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        action = {"read": self.action_read, "enable": self.action_enable,
                  "commit": self.action_commit, "revert": self.action_revert,
                  "refresh": self.action_refresh}.get(event.button.id)
        if action:
            action()


def _screenshot(path: str, state: str, tab: str = "status") -> None:
    import asyncio

    app = UnlockTUI(demo=state)

    async def run() -> None:
        async with app.run_test(size=(118, 40)) as pilot:
            await pilot.pause()
            app.query_one("#tabs", TabbedContent).active = f"tab-{tab}"
            await pilot.pause()
            app.save_screenshot(path)

    asyncio.run(run())


def main() -> None:
    ap = argparse.ArgumentParser(description="Nikon Z Language Unlock (TUI)")
    ap.add_argument("--version", action="version", version=f"nzlang {__version__}")
    ap.add_argument("--demo", action="store_true", help="run with sample data, no camera")
    ap.add_argument("--state", default="unlocked",
                    choices=("locked", "staged", "unlocked", "asleep", "notfound"))
    ap.add_argument("--allow-commit", action="store_true", help="permit Unlock/Lock writes")
    ap.add_argument("--log", nargs="?", const="nzlang.log", default=None,
                    help="also append action results and errors to a log file "
                         "(default nzlang.log in the current folder)")
    ap.add_argument("--screenshot", help="render a screenshot (SVG) and exit")
    ap.add_argument("--tab", default="status", choices=("status", "langs", "details", "help"),
                    help="which tab to show in the screenshot")
    args = ap.parse_args()
    if args.screenshot:
        _screenshot(args.screenshot, args.state, args.tab)
        return
    UnlockTUI(demo=args.state if args.demo else None, allow_commit=args.allow_commit,
              logfile=args.log).run()


if __name__ == "__main__":
    main()
