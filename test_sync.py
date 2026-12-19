import io
import json
import struct
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import sync


def fixture():
    pkg = b'{"version":"2.42.0"}'
    chunks = [pkg, b"void 0"]
    meta = {
        "files": {
            "package.json": {"offset": "0", "size": len(pkg)},
            "dist": {
                "files": {
                    "preload.js": {"offset": str(len(pkg)), "size": len(chunks[1])}
                }
            },
        }
    }
    header = json.dumps(meta).encode()
    n = len(header)
    return struct.pack("<4I", 4, n + 8, n + 4, n) + header + b"".join(chunks)


class SyncTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.app = self.root / "app.asar"
        self.app.write_bytes(fixture())

    def test_archive(self):
        sync.verify_asar(self.app, sync.sha(fixture()), "2.42.0")

    def test_bad_digest(self):
        with self.assertRaisesRegex(ValueError, "SHA"):
            sync.verify_asar(self.app, "0" * 64, "2.42.0")

    def test_wrong_client(self):
        with self.assertRaisesRegex(ValueError, "version"):
            sync.verify_asar(self.app, sync.sha(fixture()), "2.43.0")

    def test_zip_traversal(self):
        archive = self.root / "payload.zip"
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr("../escape", "x")
        with self.assertRaises(ValueError):
            sync.unpack_plugin(archive, "codex-supervisor", self.root / "out")
        self.assertFalse((self.root / "escape").exists())

    def test_failed_swap_preserves_old_copy(self):
        with self.assertRaises(OSError):
            sync.swap(self.root / "missing", self.app, self.root / "backup")
        self.assertEqual(self.app.read_bytes(), fixture())

    def test_version_and_retry(self):
        state = {"signature": [1], "targets": ["zh"], "retry": 100}
        self.assertFalse(sync.due(state, [1], ["zh"], 99))
        self.assertTrue(sync.due(state, [2], ["zh"], 99))
        self.assertTrue(sync.due(state, [1], ["zh"], 100))
        self.assertTrue(sync.due(state, [1], ["superpowers"], 1))

    def test_app_open(self):
        with (
            patch.object(sync, "version", return_value="2.42.0"),
            patch.object(sync, "running", return_value=True),
            self.assertRaises(ValueError),
        ):
            sync.guard("2.42.0")

    def test_backup_and_install(self):
        self.app.write_bytes(fixture().replace(b"void 0", b"void 1"))

        def download(_, path):
            path.write_bytes(fixture())

        with patch.multiple(
            sync,
            HOME=self.root,
            ASAR=self.app,
            get=download,
            version=lambda: "2.42.0",
            running=lambda: False,
        ):
            backup = sync.apply(
                "zh",
                {
                    "browser_download_url": "offline",
                    "digest": "sha256:" + sync.sha(fixture()),
                },
                "2.42.0",
            )
        self.assertEqual(
            (backup / "app.asar").read_bytes(), fixture().replace(b"void 0", b"void 1")
        )
        self.assertEqual(self.app.read_bytes(), fixture())

    def test_plugin_upgrade(self):
        target = self.root / "codex-supervisor"
        target.mkdir()
        (target / "old").touch()
        archive = self.root / "release.zip"
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr("plugin.json", '{"name":"codex-supervisor","version":"1.2.0"}')
        meta = {
            "tag_name": "v1.2.0",
            "assets": [
                {
                    "name": "codex-supervisor.zip",
                    "digest": "sha256:" + sync.sha(archive.read_bytes()),
                    "browser_download_url": "offline",
                }
            ],
        }
        with patch.multiple(
            sync,
            HOME=self.root,
            PLUGINS=self.root,
            get=lambda _, p: p.write_bytes(archive.read_bytes()),
            version=lambda: "2.42.0",
            running=lambda: False,
        ):
            backup = sync.apply("codex-supervisor", meta, "2.42.0")
        self.assertTrue((backup / target.name / "old").exists())
        self.assertEqual(sync.load(target / "plugin.json")["version"], "1.2.0")

    def test_native_release_layouts(self):
        for name, repo in sync.NATIVE.items():
            with self.subTest(name=name):
                archive = self.root / (name + ".tgz")
                meta = {
                    "name": name,
                    "version": "2.0.0",
                    "repository": "https://github.com/" + repo,
                }
                runtime = (
                    "dist/mcp-server.mjs"
                    if name == "agy-fast"
                    else "skills/example/SKILL.md"
                )
                with tarfile.open(archive, "w:gz") as tar:
                    for path, content in [
                        ("plugin.json", json.dumps(meta).encode()),
                        (runtime, b"fixture"),
                    ]:
                        info = tarfile.TarInfo(repo.split("/")[-1] + "-2.0.0/" + path)
                        info.size = len(content)
                        tar.addfile(info, io.BytesIO(content))
                dest = self.root / name
                dest.mkdir()
                sync.save(dest / "plugin.json", dict(meta, version="1.0.0"))

                def fetch(url, path=None, archive=archive):
                    if path is None:
                        return {"tag_name": "v2.0.0", "sha": "a" * 40}
                    path.write_bytes(archive.read_bytes())

                with patch.multiple(
                    sync,
                    HOME=self.root,
                    PLUGINS=self.root,
                    get=fetch,
                    version=lambda: "2.42.0",
                    running=lambda: False,
                ):
                    sync.apply(name, sync.plan(name, "2.42.0"), "2.42.0")
                self.assertTrue((dest / runtime).exists())

    def test_corrupt_state_and_source(self):
        path = self.root / "state.json"
        path.write_text("{")
        self.assertEqual(sync.load_state(path), {})
        self.assertEqual(
            sync.source_url(
                {"repository": {"url": "git+https://github.com/Example/Repo.git"}}
            ),
            "https://github.com/example/repo",
        )

    @unittest.skipUnless(sync.sys.platform == "win32", "Windows scheduler")
    def test_watch_schedules_and_defers(self):
        with (
            patch.multiple(
                sync,
                HOME=self.root,
                EXE=self.app,
                ASAR=self.app,
                version=lambda: "2.42.0",
                running=lambda: False,
            ),
            patch.object(
                sync.sys, "argv", ["sync.py", "watch", "--no-zh", "--plugins", "egm"]
            ),
            patch.object(sync, "plan", return_value=None) as mock_plan,
        ):
            self.assertEqual(sync.main(), 0)
            state = sync.load_state(self.root / "state.json")
            self.assertGreater(state["retry"], sync.time.time() + 21500)
            self.assertEqual(sync.main(), 0)
            mock_plan.assert_called_once()
            (self.root / "state.json").write_text("{")
            mock_plan.side_effect = sync.ClientChanged("started")
            self.assertEqual(sync.main(), 0)
            self.assertEqual(mock_plan.call_count, 2)
            self.assertEqual(sync.load_state(self.root / "state.json"), {})

    def test_wrong_repository(self):
        dest = self.root / "egm"
        dest.mkdir()
        sync.save(dest / "plugin.json", {"name": "egm", "repository": "example.org"})
        with (
            patch.object(sync, "PLUGINS", self.root),
            self.assertRaisesRegex(ValueError, "source"),
        ):
            sync.plan("egm", "2.42.0")

    def test_missing_plugin_is_not_installed(self):
        with patch.object(sync, "PLUGINS", self.root):
            self.assertEqual(sync.plan("agy-capsule", "2.42.0"), "not installed")


if __name__ == "__main__":
    unittest.main()
