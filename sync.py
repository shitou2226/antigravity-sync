"""Antigravity Sync • Windows. No external Python dependencies."""

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import struct
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile
from datetime import datetime
from pathlib import Path

LOCAL = Path(os.environ.get("LOCALAPPDATA", Path.home()))
HOME = LOCAL / "AntigravitySync"
APP = Path(os.environ.get("ANTIGRAVITY_DIR", LOCAL / "Programs/antigravity"))
PLUGINS = Path.home() / ".gemini/config/plugins"
EXE = APP / "Antigravity.exe"
ASAR = APP / "resources/app.asar"
SOURCES = {
    "zh": "antigravity-cn-community/Antigravity-Chinese-Localization",
    "agy-capsule": "Lumidarin/agy-capsule",
    "codex-supervisor": "cxgit12138/codex-supervisor",
    "superpowers": "obra/superpowers",
    "plc-programming": "SmailG/plc-programming",
}
GIT = {"superpowers", "plc-programming"}
# Native plugin IDs can differ from repository names (notably Google's EGM).
NATIVE = {
    "agent-skills": "addyosmani/agent-skills",
    "scientific-agent-skills": "K-Dense-AI/scientific-agent-skills",
    "egm": "google/elephant-goldfish-model",
    "agy-fast": "INK-Q/agy-fast",
}
SOURCES.update(NATIVE)


def checkout(name):
    return name in GIT or (name in NATIVE and (PLUGINS / name / ".git").exists())


SYSTEM = Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32"
PS = SYSTEM / "WindowsPowerShell/v1.0/powershell.exe"


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def load(f):
    return json.loads(f.read_text(encoding="utf-8-sig"))


def save(f, obj):
    t = f.with_suffix(".tmp")
    t.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf8")
    t.replace(f)


def run(*args, cwd=None, timeout=180):
    env = os.environ.copy()
    for key in list(env):
        if key.upper().startswith(("GIT_", "GH_", "GITHUB_")):
            del env[key]
    env.update(
        GIT_TERMINAL_PROMPT="0", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="NUL"
    )
    p = subprocess.run(
        args,
        check=False,
        cwd=cwd,
        capture_output=True,
        timeout=timeout,
        env=env,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if p.returncode:
        raise RuntimeError(f"{Path(args[0]).name} exited {p.returncode}")
    return p.stdout.decode("utf8", errors="replace").strip()


def version():
    require(EXE.is_file(), "Antigravity.exe missing. Set ANTIGRAVITY_DIR.")
    text = run(
        PS,
        "-NoProfile",
        "-NonInteractive",
        "-Command",
        "(Get-Item -LiteralPath './Antigravity.exe').VersionInfo.ProductVersion",
        cwd=APP,
    )
    require(re.fullmatch(r"\d+\.\d+\.\d+(?:\.0)?", text), "Unknown app version")
    return ".".join(text.split(".")[:3])


def running():
    return (
        "antigravity.exe"
        in run(
            SYSTEM / "tasklist.exe",
            "/FI",
            "IMAGENAME eq Antigravity.exe",
            "/FO",
            "CSV",
            "/NH",
        ).lower()
    )


def get(url, dest=None):
    args = [
        SYSTEM / "curl.exe",
        "-q",
        "--proto",
        "=https",
        "-fsSL",
        "--max-time",
        "90",
        url,
    ]
    if dest:
        run(*args, "-o", dest)
    else:
        return json.loads(run(*args))


def verify_asar(path, expected, ver):
    data = path.read_bytes()
    require(sha(data) == expected, "SHA-256 mismatch")
    a, b, c, n = struct.unpack_from("<4I", data)
    require(
        a == 4 and b == c + 4 and n + 4 <= c and b + 8 <= len(data),
        "Invalid ASAR header",
    )
    root = json.loads(data[16 : 16 + n])["files"]

    def file(*parts):
        node = {"files": root}
        for key in parts:
            node = node["files"][key]
        pos = int(node["offset"]) + 8 + b
        blob = data[pos : pos + node["size"]]
        require(
            pos >= 8 + b and len(blob) == node["size"] and blob, "Invalid ASAR entry"
        )
        if "integrity" in node:
            require(sha(blob) == node["integrity"]["hash"], "Bad entry hash")
        return blob

    require(
        json.loads(file("package.json"))["version"] == ver, "Client version mismatch"
    )
    return file("dist", "preload.js")


def original(ver):
    return HOME / "originals" / ver / "app.asar"


def remember(path, ver):
    dest = original(ver)
    if dest.exists():
        return
    digest = sha(path.read_bytes())
    if not english(path, digest, ver):
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".new")
    shutil.copy2(path, tmp)
    require(sha(tmp.read_bytes()) == digest, "Bad backup digest")
    save(dest.with_suffix(".json"), {"sha": digest})
    tmp.replace(dest)


def english(path, digest, ver):
    script = verify_asar(path, digest, ver).decode("utf8")
    return "Chinese Localization" not in script and not re.search("[一-鿿]", script)


def restore_english(ver):
    dest = original(ver)
    require(
        dest.is_file() and dest.with_suffix(".json").is_file(),
        "没有同版本英文备份，请用官方安装包修复后再汉化。",
    )
    digest = load(dest.with_suffix(".json"))["sha"]
    require(english(dest, digest, ver), "备份包含汉化内容")
    guard(ver)
    if sha(ASAR.read_bytes()) != digest:
        backup = (
            HOME / "backups" / (datetime.now().strftime("%Y%m%d-%H%M%S-%f") + "-" + ver)
        )
        backup.mkdir(parents=True)
        shutil.copy2(ASAR, backup / "app.asar")
        with tempfile.TemporaryDirectory(dir=ASAR.parent) as folder:
            local = Path(folder) / "original.asar"
            shutil.copy2(dest, local)
            verify_asar(local, digest, ver)
            guard(ver)
            local.replace(ASAR)
    save(HOME / "language.json", {"mode": "en"})


def semver(s):
    require(re.fullmatch(r"\d+\.\d+\.\d+", s), "Expected a stable version")
    return tuple(map(int, s.split(".")))


def git(name, *args):
    return run(
        "git",
        "-c",
        "credential.helper=",
        "-c",
        "http.extraHeader=",
        "-c",
        "core.hooksPath=NUL",
        *args,
        cwd=PLUGINS / name,
    )


def source_url(plugin):
    url = plugin.get("repository", "")
    if isinstance(url, dict):
        url = url.get("url", "")
    require(isinstance(url, str), "Invalid repository field")
    return url.removeprefix("git+").removesuffix(".git").lower()


def plan(name, ver):
    base = "https://api.github.com/repos/" + SOURCES[name]
    if name == "zh":
        j = get(base + "/releases/tags/v" + ver)
        require(j["tag_name"] == "v" + ver, "Wrong release tag")
        asset = next(x for x in j["assets"] if x["name"] == "app.asar")
        require(
            re.fullmatch("sha256:[a-f0-9]{64}", asset.get("digest") or ""),
            "Missing release digest",
        )
        if sha(ASAR.read_bytes()) != asset["digest"][7:]:
            return asset
        return None
    dest = PLUGINS / name
    if not dest.is_dir():
        return "not installed"
    if checkout(name):
        if not (dest / ".git").exists():
            return "not a Git checkout"
        origin = git(name, "remote", "get-url", "origin").removesuffix(".git")
        require(
            origin.lower() == "https://github.com/" + SOURCES[name].lower(),
            "Unexpected origin",
        )
        require(not git(name, "status", "--porcelain"), "Local edits detected")
        rev = get(base + "/commits/HEAD")["sha"]
        require(re.fullmatch("[0-9a-f]{40}", rev), "Invalid revision")
        if git(name, "rev-parse", "HEAD") != rev:
            return {"sha": rev}
        return None
    require(
        not dest.is_symlink()
        and not (
            getattr(dest.lstat(), "st_file_attributes", 0)
            & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ),
        "Linked release directory; skipped",
    )
    plugin = load(dest / "plugin.json")
    require(plugin["name"] == name, "Plugin identity mismatch")
    if name in NATIVE:
        require(
            source_url(plugin) == "https://github.com/" + SOURCES[name].lower(),
            "Unexpected plugin source",
        )
    j = get(base + "/releases/latest")
    if semver(j["tag_name"].removeprefix("v")) > semver(plugin["version"]):
        return pinned(name, j)
    return None


def pinned(name, j):
    require(
        name in NATIVE or name in ("agy-capsule", "codex-supervisor"),
        "Unsupported plugin",
    )
    semver(j["tag_name"].removeprefix("v"))
    base = "https://api.github.com/repos/" + SOURCES[name]
    if name == "codex-supervisor":
        asset = next(a for a in j["assets"] if a["name"] == "codex-supervisor.zip")
        require(
            re.fullmatch("sha256:[a-f0-9]{64}", asset.get("digest") or ""),
            "Missing ZIP digest",
        )
    else:
        commit = get(base + "/commits/" + j["tag_name"])["sha"]
        require(re.fullmatch("[a-f0-9]{40}", commit), "Invalid release commit")
        j["pinned"] = commit
    return j


def unpack_plugin(archive, name, tree):
    """Only regular files, with Windows-safe paths and bounded output."""

    remaining = 512 * 1024 * 1024 if name != "codex-supervisor" else 256 * 1024 * 1024

    def put(member, stream):
        nonlocal remaining
        rel = Path(member)
        require(
            member
            and not rel.is_absolute()
            and not rel.drive
            and not any(x in member for x in (":", "\\", ".."))
            and not any(
                p.endswith((".", " ")) or Path(p).is_reserved() for p in rel.parts
            ),
            "Unsafe archive path",
        )
        dst = tree / rel
        require(dst.resolve().is_relative_to(tree.resolve()), "Archive escapes staging")
        dst.parent.mkdir(parents=True, exist_ok=True)
        with dst.open("xb") as out:
            while chunk := stream.read(1024 * 1024):
                remaining -= len(chunk)
                require(remaining >= 0, "Unpacked archive too large")
                out.write(chunk)

    if name == "agy-capsule" or name in NATIVE:
        with tarfile.open(archive) as arc:
            require(sum(m.size for m in arc) < 536870912, "Archive too large")
            for m in arc:
                if name in NATIVE:
                    rel = m.name.partition("/")[2]
                    if (
                        m.isfile()
                        and rel
                        and rel.split("/")[0]
                        not in {
                            ".github",
                            ".git",
                            "tests",
                            "test",
                            "docs",
                            "site",
                            "evals",
                        }
                    ):
                        put(rel, arc.extractfile(m))
                    continue
                parts = m.name.split("/", 2)
                if m.isfile() and len(parts) == 3 and parts[1] == name:
                    put(parts[2], arc.extractfile(m))
    else:
        with zipfile.ZipFile(archive) as arc:
            require(
                sum(m.file_size for m in arc.infolist()) < 268435456,
                "Archive too large",
            )
            for m in arc.infolist():
                if not m.is_dir():
                    put(m.filename, arc.open(m))


class ClientChanged(ValueError):
    """The user reopened the app, or the updater changed the installed version."""


def guard(ver):
    if running() or version() != ver:
        raise ClientChanged("Wait until the client exits")


def swap(src, dst, backup):
    """All renames stay on the same volume. Restore on failed installation."""
    require(not backup.exists(), "Backup already exists")
    dst.rename(backup)
    try:
        src.rename(dst)
    except Exception:
        backup.rename(dst)
        raise


def apply(name, j, ver, *, install=False):
    backup = (
        HOME / "backups" / (datetime.now().strftime("%Y%m%d-%H%M%S-%f") + "-" + ver)
    )
    with tempfile.TemporaryDirectory(dir=HOME) as tmp:
        stage = Path(tmp)
        archive = stage / "download"
        if name == "zh":
            get(j["browser_download_url"], archive)
            verify_asar(archive, j["digest"][7:], ver)
            guard(ver)
            backup.mkdir(parents=True)
            shutil.copy2(ASAR, backup / "app.asar")
            remember(backup / "app.asar", ver)
            with tempfile.TemporaryDirectory(dir=ASAR.parent) as folder:
                local = Path(folder) / "staged.asar"
                shutil.copy2(archive, local)
                require(sha(local.read_bytes()) == j["digest"][7:], "Staging mismatch")
                guard(ver)
                local.replace(ASAR)
        elif checkout(name):
            git(
                name,
                "fetch",
                "--no-tags",
                "https://github.com/" + SOURCES[name] + ".git",
                j["sha"],
            )
            guard(ver)
            require(not git(name, "status", "--porcelain"), "Local edits detected")
            git(name, "merge-base", "--is-ancestor", "HEAD", j["sha"])
            backup.mkdir(parents=True)
            (backup / (name + ".commit")).write_text(git(name, "rev-parse", "HEAD"))
            git(name, "merge", "--ff-only", j["sha"])
        else:
            tag = j["tag_name"]
            if name == "agy-capsule" or name in NATIVE:
                get(
                    "https://codeload.github.com/"
                    + SOURCES[name]
                    + "/tar.gz/"
                    + j["pinned"],
                    archive,
                )
            else:
                a = next(x for x in j["assets"] if x["name"] == "codex-supervisor.zip")
                get(a["browser_download_url"], archive)
                require(
                    "sha256:" + sha(archive.read_bytes()) == a["digest"],
                    "Bad ZIP digest",
                )
            tree = stage / name
            unpack_plugin(archive, name, tree)
            plugin = load(tree / "plugin.json")
            require(
                plugin["name"] == name and plugin["version"] == tag.removeprefix("v"),
                "Plugin validation failed",
            )
            if name in NATIVE:
                require(
                    source_url(plugin) == "https://github.com/" + SOURCES[name].lower(),
                    "Unexpected archive source",
                )
                entry = tree / (
                    "dist/mcp-server.mjs" if name == "agy-fast" else "skills"
                )
                require(entry.exists(), "Missing plugin runtime")
            guard(ver)
            backup.mkdir(parents=True)
            if install:
                PLUGINS.mkdir(parents=True, exist_ok=True)
                require(not (PLUGINS / name).exists(), "插件已安装")
                tree.rename(PLUGINS / name)
            else:
                swap(tree, PLUGINS / name, backup / name)
    return backup


def record(message):
    line = datetime.now().isoformat(timespec="seconds") + " " + message
    if sys.stdout:
        print(line, flush=True)
    with (HOME / "sync.log").open("a", encoding="utf8") as f:
        print(line, file=f)


def signature():
    require(
        EXE.is_file() and ASAR.is_file(),
        "Missing installation files. Set ANTIGRAVITY_DIR.",
    )
    return [x for p in (EXE, ASAR) for x in (p.stat().st_size, p.stat().st_mtime_ns)]


def load_state(path):
    try:
        obj = load(path)
        if isinstance(obj, dict) and isinstance(obj.get("retry", 0), (int, float)):
            return obj
    except (FileNotFoundError, ValueError):
        pass
    return {}


def due(state, sig, targets, now):
    return (
        state.get("signature") != sig
        or state.get("targets") != targets
        or now >= state.get("retry", float("inf"))
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "mode", nargs="?", choices=["check", "apply", "watch"], default="check"
    )
    parser.add_argument(
        "--plugins", nargs="*", choices=sorted(set(SOURCES) - {"zh"}), default=[]
    )
    parser.add_argument("--no-zh", action="store_true")
    args = parser.parse_args()
    targets = list(dict.fromkeys(([] if args.no_zh else ["zh"]) + args.plugins))
    require(targets, "Select at least one target")
    require(sys.platform == "win32", "Windows required")
    import msvcrt

    HOME.mkdir(parents=True, exist_ok=True)
    state = HOME / "state.json"
    with (HOME / "sync.lock").open("a+b") as lock:
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            return 0
        sig = signature()
        if (
            args.mode == "watch"
            and load_state(HOME / "language.json").get("mode") == "en"
        ):
            targets = [t for t in targets if t != "zh"]
            if not targets:
                return 0
        if (
            args.mode == "watch"
            and state.exists()
            and not due(load_state(state), sig, targets, time.time())
        ):
            return 0
        v = version()
        record("Antigravity " + v + " | " + args.mode)
        if args.mode != "check" and running():
            record("Waiting for Antigravity to exit")
            return 0
        failed = []
        for name in targets:
            try:
                item = plan(name, v)
                if not item:
                    record(name + " | current")
                elif isinstance(item, str):
                    record(name + " | " + item)
                elif args.mode == "check":
                    record(
                        name
                        + " | available "
                        + item.get("tag_name", item.get("sha", v))
                    )
                else:
                    record(name + " | installed, backup " + apply(name, item, v).name)
            except ClientChanged:
                record("Client restarted during download; retrying next cycle")
                return 0
            except (
                OSError,
                ValueError,
                RuntimeError,
                KeyError,
                TypeError,
                IndexError,
                StopIteration,
                struct.error,
                tarfile.TarError,
                zipfile.BadZipFile,
                subprocess.SubprocessError,
            ) as e:
                failed.append(name)
                record(
                    name
                    + " | "
                    + type(e).__name__
                    + " "
                    + (
                        str(e)[:120]
                        if isinstance(e, (ValueError, RuntimeError))
                        else ""
                    )
                )
        if args.mode != "check" and version() == v:
            data = {
                "version": v,
                "signature": signature(),
                "targets": targets,
                "failed": failed,
            }
            if failed:
                data["retry"] = time.time() + 3600
            elif any(t != "zh" for t in targets):
                data["retry"] = time.time() + 21600
            save(state, data)
        return int(bool(failed))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (
        OSError,
        ValueError,
        RuntimeError,
        KeyError,
        TypeError,
        IndexError,
        StopIteration,
        struct.error,
        tarfile.TarError,
        zipfile.BadZipFile,
        subprocess.SubprocessError,
    ) as e:
        if HOME.exists():
            record("Stopped: " + type(e).__name__)
        raise
