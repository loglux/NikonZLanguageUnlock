"""The connection watcher must not cry "no camera" while a Z50 is only switching
on or off (it drops off USB for 3-8 s), but must say so when it stays gone."""
import asyncio
import time

from nzlang import backend, tui


def _run(scenario):
    async def main():
        app = tui.UnlockTUI(demo="unlocked")   # demo: no real watcher thread
        app._GONE_AFTER = 0.3
        async with app.run_test(size=(118, 30)) as pilot:
            await pilot.pause()
            await scenario(app, pilot)
    asyncio.run(main())


def _bar(app) -> str:
    return str(app.query_one("#status").render())


def test_brief_drop_shows_checking_not_no_camera(monkeypatch):
    monkeypatch.setattr(backend, "read_status",
                        lambda: {"connected": True, "asleep": True, "model": "Z 50"})
    monkeypatch.setattr(tui.time, "sleep", lambda s: None)

    async def scenario(app, pilot):
        app._on_presence(True)          # baseline: camera on USB
        app._on_presence(False)         # switched off: drops off USB
        await pilot.pause()
        assert "CHECKING" in _bar(app)
        assert "NO CAMERA" not in _bar(app)
        app._on_presence(True)          # back within the grace period
        await app.workers.wait_for_complete()
        await pilot.pause()
        assert "CAMERA OFF" in _bar(app)
    _run(scenario)


def test_long_absence_says_check_cable():
    async def scenario(app, pilot):
        app._on_presence(True)
        app._on_presence(False)
        time.sleep(0.4)                 # longer than the (shortened) grace period
        app._on_presence(False)         # next poll, still gone
        await pilot.pause()
        assert "NO CAMERA" in _bar(app)
        assert "cable" in _bar(app)
    _run(scenario)
