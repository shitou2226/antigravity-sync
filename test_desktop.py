"""Exercise the real desktop bridge with disposable app and plugin directories."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import desktop_app as gui
import sync
from test_sync import fixture


@unittest.skipUnless(sys.platform == "win32", "Windows file locking")
class DesktopTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = self.root = Path(tmp.name)
        self.file = root / "app.asar"
        self.file.write_bytes(fixture())
        exe = root / "Antigravity.exe"
        exe.touch()
        self.api = gui.Bridge()
        for context in (
            patch.multiple(
                sync,
                HOME=root,
                APP=root,
                EXE=exe,
                ASAR=self.file,
                PLUGINS=root / "plugins",
                version=lambda: "2.42.0",
                running=lambda: False,
            ),
            patch.multiple(
                gui, HOME=root, PREF=root / "desktop.json", task_state=lambda: "off"
            ),
        ):
            context.start()
            self.addCleanup(context.stop)

    def test_dashboard(self):
        rows = self.api.snapshot()["rows"]
        self.assertEqual(len(rows), len(sync.SOURCES))
        self.assertEqual([r["id"] for r in rows if r["installed"]], ["zh"])
        self.assertIn("nearRing", gui.markup())

    def test_manual_apply_and_restore(self):
        new = fixture().replace(b"void 0", b"void 1")
        entry = {"browser_download_url": "offline", "digest": "sha256:" + sync.sha(new)}
        with (
            patch.object(sync, "plan", return_value=entry),
            patch.object(sync, "get", side_effect=lambda _, p: p.write_bytes(new)),
        ):
            self.assertEqual(self.api.check()["results"]["zh"][0], "available")
            self.assertEqual(self.api.apply(["zh"])["results"]["zh"][0], "current")
        self.assertEqual(self.file.read_bytes(), new)
        point = self.api.snapshot()["backups"][0]
        self.assertTrue(self.api.restore(point)["ok"])
        self.assertEqual(self.file.read_bytes(), fixture())

    def test_no_write_while_running(self):
        with (
            patch.object(sync, "running", return_value=True),
            patch.object(sync, "apply") as apply,
        ):
            self.assertIn("error", self.api.apply(["zh"]))
            apply.assert_not_called()

    def test_invalid_targets(self):
        self.assertIn("error", self.api.apply(["../other"]))
        self.assertIn("error", self.api.restore("../other"))

    def test_external_task_is_preserved(self):
        with (
            patch.object(gui, "task_state", return_value="legacy"),
            patch.object(sync, "run") as run,
        ):
            self.assertIn("error", self.api.schedule(["zh"], True))
            run.assert_not_called()

    def test_background_selection(self):
        with (
            patch.object(gui, "register") as register,
            patch.object(sync, "main", return_value=0),
            patch.object(sys, "argv", ["desktop"]),
        ):
            self.assertTrue(self.api.schedule(["agent-skills"], True)["ok"])
            register.assert_called_with(True)
            self.assertEqual(gui.watch(), 0)
            self.assertEqual(
                sys.argv[1:], ["watch", "--no-zh", "--plugins", "agent-skills"]
            )
            self.assertTrue(self.api.schedule([], False)["ok"])
            self.assertFalse(gui.prefs()["enabled"])

    def test_corrupt_backup(self):
        point = self.root / "backups" / "20260101-120000-123456-2.42.0"
        point.mkdir(parents=True)
        (point / "app.asar").write_bytes(b"broken")
        self.assertIn("error", self.api.restore(point.name))
        self.assertEqual(self.file.read_bytes(), fixture())
