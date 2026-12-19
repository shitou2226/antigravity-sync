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

    def test_language_roundtrip(self):
        new = fixture().replace(b"void 0", "中文".encode())
        entry = {"browser_download_url": "offline", "digest": "sha256:" + sync.sha(new)}
        with (
            patch.object(sync, "plan", return_value=entry),
            patch.object(sync, "get", side_effect=lambda _, p: p.write_bytes(new)),
        ):
            self.assertTrue(self.api.language("zh")["ok"])
        self.assertEqual(self.file.read_bytes(), new)
        self.assertTrue(self.api.language("en")["ok"])
        self.assertTrue(self.api.snapshot()["stay_en"])
        self.assertEqual(self.file.read_bytes(), fixture())
        with (
            patch.object(sys, "argv", ["sync", "watch"]),
            patch.object(sync, "plan") as plan,
        ):
            self.assertEqual(sync.main(), 0)
            plan.assert_not_called()

    def test_reject_localized_or_tampered_original(self):
        self.file.write_bytes(fixture().replace(b"void 0", "中文".encode()))
        sync.remember(self.file, "2.42.0")
        self.assertFalse(self.api.snapshot()["english"])
        self.file.write_bytes(fixture())
        sync.remember(self.file, "2.42.0")
        sync.original("2.42.0").write_bytes(b"bad")
        self.assertIn("error", self.api.language("en"))
        self.assertEqual(self.file.read_bytes(), fixture())

    def test_park_plugin(self):
        plugin = sync.PLUGINS / "agy-capsule"
        plugin.mkdir(parents=True)
        (plugin / "custom").write_text("keep")
        self.assertTrue(self.api.plugin("agy", plugin.name, "停用")["ok"])
        self.assertFalse(plugin.exists())
        self.assertTrue(self.api.plugin("agy", plugin.name, "启用")["ok"])
        self.assertEqual((plugin / "custom").read_text(), "keep")

    def test_reject_unknown(self):
        self.assertIn("error", self.api.plugin("agy", "../other", "安装"))
        self.assertIn("error", self.api.source("https://github.com.evil.test/a/b"))
        with patch.object(sync, "get") as get:
            self.assertIn("error", self.api.catalog("agy", "sk-example", True))
            get.assert_not_called()

    def test_market_offline(self):
        with patch.object(sync, "get", side_effect=OSError):
            data = self.api.catalog("agy", "capsule", True)
            self.assertTrue(data["warning"])
            self.assertEqual(data["rows"][0]["key"], "agy-capsule")

    def test_codex_cli_selection(self):
        import market

        key = "demo@sample"
        rows = [{key: {"installed": n}} for n in (False, True)]
        with (
            patch.object(market, "inventory", side_effect=rows),
            patch.object(market, "codex") as run,
        ):
            self.assertTrue(self.api.plugin("codex", key, "安装")["ok"])
            run.assert_called_once_with("add", key)

    def test_release_cache(self):
        from unittest.mock import Mock

        fetch = Mock(return_value={"tag_name": "v1"})
        get = gui.cached_releases(fetch)
        url = "https://api.github.com/repos/example/test/releases/latest"
        with patch.object(gui.time, "monotonic", side_effect=[0, 100, 181]):
            get(url)["pinned"] = "local"
            self.assertNotIn("pinned", get(url))
            self.assertEqual(fetch.call_count, 1)
            get(url)
            get(url, self.file)
            get("https://api.github.com/search/repositories")
            self.assertEqual(fetch.call_count, 4)
