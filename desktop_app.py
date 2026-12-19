"""Windows desktop and unattended entry points for Antigravity Sync."""

import concurrent.futures as futures
import ctypes
import os
import re
import shutil
import struct
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import market
import sync

ROOT = Path(__file__).resolve().parent
HOME = sync.HOME
PREF = HOME / "desktop.json"
TASK = "AntigravitySync-Windows"
LEGACY = "Antigravity-Local-Sync"
LOCK = threading.Lock()


def fast_running():
    import psutil

    return any(
        (x.info["name"] or "").lower() == "antigravity.exe"
        for x in psutil.process_iter(["name"])
    )


VERSION = "0.3.0"
NAMES = {
    "zh": "简体中文",
    "agy-capsule": "AGY Capsule",
    "codex-supervisor": "Codex Supervisor",
    "superpowers": "Superpowers",
    "plc-programming": "PLC Programming",
    "agent-skills": "Agent Skills",
    "scientific-agent-skills": "Scientific Agent Skills",
    "egm": "Google EGM",
    "agy-fast": "AGY Fast",
}


def configure(folder):
    sync.APP = Path(folder)
    sync.EXE = sync.APP / "Antigravity.exe"
    sync.ASAR = sync.APP / "resources/app.asar"


def prefs():
    try:
        data = sync.load(PREF)
        if isinstance(data, dict):
            return data
    except (OSError, ValueError):
        pass
    return {}


def selected(ids):
    if not isinstance(ids, list) or any(n not in NAMES for n in ids):
        raise ValueError("未知组件")
    return list(dict.fromkeys(ids))


def installed(n):
    return n == "zh" or (sync.PLUGINS / n).is_dir()


def task_exists(name):
    try:
        sync.run(sync.SYSTEM / "schtasks.exe", "/Query", "/TN", name, timeout=20)
        return True
    except RuntimeError:
        return False


def task_state():
    if task_exists(LEGACY):
        return "legacy"
    if task_exists(TASK):
        return (
            "on" if (HOME / "worker.exe").exists() and prefs().get("enabled") else "cli"
        )
    return "off"


def register(enable):
    if task_state() in ("legacy", "cli"):
        raise ValueError("已有独立计划任务，请先在原工具中管理。")
    if enable:
        if not getattr(sys, "frozen", False):
            raise ValueError("请使用发行版 EXE 开启自动同步。")
        worker = HOME / "worker.exe"
        if Path(sys.executable).resolve() != worker.resolve():
            tmp = HOME / "worker.new"
            shutil.copy2(sys.executable, tmp)
            tmp.replace(worker)
        script = """$ErrorActionPreference='Stop'
$dest=Join-Path $env:LOCALAPPDATA 'AntigravitySync'
$a=New-ScheduledTaskAction -Execute (Join-Path $dest 'worker.exe') -Argument '--watch' -WorkingDirectory $dest
$t=New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 5)
$u=New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
$s=New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 30)
Register-ScheduledTask -TaskName 'AntigravitySync-Windows' -Action $a -Trigger $t -Principal $u -Settings $s -Force | Out-Null"""
        sync.run(sync.PS, "-NoProfile", "-NonInteractive", "-Command", script)
    else:
        sync.run(sync.SYSTEM / "schtasks.exe", "/Delete", "/TN", TASK, "/F")


def watch():
    data = prefs()
    if not data.get("enabled"):
        return 0
    ids = selected(data.get("ids", []))
    if not ids:
        return 0
    if data.get("folder"):
        configure(data["folder"])
    sys.argv = (
        ["AntigravitySync", "watch"]
        + ([] if "zh" in ids else ["--no-zh"])
        + ["--plugins", *[i for i in ids if i != "zh"]]
    )
    return sync.main()


def display_version(n, v):
    if n == "zh":
        return v
    for path in ("plugin.json", ".antigravity-plugin/plugin.json", "package.json"):
        try:
            return str(sync.load(sync.PLUGINS / n / path)["version"])[:32]
        except (OSError, ValueError, TypeError, KeyError):
            pass
    return ""


def problem(e):
    if isinstance(e, sync.ClientChanged):
        return "请退出反重力并刷新版本"
    msg = str(e)
    for fragment, zh in [
        ("SHA-256", "文件校验不通过，已停止"),
        ("codex.exe exited", "请检查 Codex CLI 版本及插件安装策略"),
        ("curl.exe exited 22", "暂无匹配发布或 GitHub 限流"),
        ("curl.exe", "下载失败，请检查网络"),
        ("edits", "有本地修改，已跳过"),
        ("digest", "校验不通过"),
        ("Git checkout", "需要 Git 仓库"),
        ("git.exe", "请检查 Git 安装与仓库状态"),
        ("git exited", "Git 检查失败"),
        ("origin", "仓库来源不匹配"),
        ("Linked", "链接目录已跳过"),
        ("timeout", "连接超时"),
        ("timed out", "连接超时"),
        ("schtasks", "任务计划程序操作失败"),
        ("powershell", "系统命令执行失败"),
    ]:
        if fragment in msg:
            return zh
    if isinstance(e, FileNotFoundError):
        return "找不到所需文件或 Git 工具"
    if isinstance(e, PermissionError):
        return "文件被占用或没有写入权限"
    if isinstance(e, ValueError) and re.search("[\u4e00-\u9fff]", msg):
        return msg[:120]
    return "操作失败 · " + type(e).__name__


@contextmanager
def file_lock():
    import msvcrt

    with (HOME / "sync.lock").open("a+b") as f:
        try:
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise ValueError("自动同步正在运行，请稍后再试。") from None
        yield


def guarded(fn):
    import functools

    @functools.wraps(fn)
    def wrap(*args, **kwargs):
        if not LOCK.acquire(False):
            return {"error": "正在处理上一项操作"}
        try:
            return fn(*args, **kwargs)
        except Exception as e:
            msg = problem(e)
            sync.record(msg)
            return {"error": msg}
        finally:
            LOCK.release()

    import inspect

    wrap.__signature__ = inspect.signature(fn)
    return wrap


def log_tail():
    try:
        with (HOME / "sync.log").open("rb") as f:
            f.seek(max(f.seek(0, 2) - 8000, 0))
            return f.read().decode("utf8", "replace").splitlines()[-45:][::-1]
    except OSError:
        return []


def restore_points(ver):
    root = HOME / "backups"
    return (
        [
            p.name
            for p in sorted(root.glob("*-" + ver), reverse=True)
            if (p / "app.asar").is_file()
            and re.fullmatch(r"\d{8}-\d{6}-\d{6}-[.\d]+", p.name)
        ]
        if ver
        else []
    )


def probe(n, v):
    try:
        item = sync.plan(n, v)
        if item is None:
            return ("current", "已是最新")
        if isinstance(item, str):
            return ("skip", "未安装" if item == "not installed" else "需要 Git 检出")
        return ("available", "可更新 " + item.get("tag_name", item.get("sha", v)[:7]))
    except Exception as e:
        return ("error", problem(e))


def find_client():
    if not sync.EXE.exists() or not sync.ASAR.exists():
        return ""
    return sync.version()


class Bridge:
    @guarded
    def catalog(self, platform, query, online):
        return market.search(platform, query.strip(), online)

    @guarded
    def plugin(self, platform, key, action):
        with file_lock():
            market.change(platform, key, action)
        sync.record(platform + " · " + key + " · " + action)
        return {"ok": True}

    @guarded
    def source(self, url):
        sync.require(
            re.fullmatch(
                r"https://(github\.com/[\w.-]+/[\w.-]+|www\.npmjs\.com/package/(@[\w.-]+/)?[\w.-]+)",
                url,
                re.ASCII,
            ),
            "链接无效",
        )
        os.startfile(url)
        return {"ok": True}

    @guarded
    def language(self, mode):
        with file_lock():
            v = find_client()
            sync.require(v and mode in ("zh", "en"), "请先选择安装目录")
            sync.require(not sync.running(), "请先完全退出反重力，包括托盘进程。")
            if mode == "en":
                if task_state() == "on" and getattr(sys, "frozen", False):
                    register(True)
                sync.restore_english(v)
            else:
                item = sync.plan("zh", v)
                if item:
                    sync.apply("zh", item, v)
                sync.save(HOME / "language.json", {"mode": "zh"})
        sync.record(v + (" · 已恢复英文" if mode == "en" else " · 已切换简体中文"))
        return {"ok": True}

    @guarded
    def snapshot(self):
        v = find_client()
        data = prefs()
        if v and not sync.original(v).exists():
            try:
                with file_lock():
                    for point in reversed(restore_points(v)):
                        try:
                            sync.remember(HOME / "backups" / point / "app.asar", v)
                        except (
                            OSError,
                            ValueError,
                            KeyError,
                            TypeError,
                            IndexError,
                            struct.error,
                        ):
                            continue
                        if sync.original(v).exists():
                            break
            except ValueError:
                pass  # Worker owns the lock. Retry migration on refresh.
        rows = [
            dict(
                id=n,
                name=label,
                installed=installed(n),
                version=display_version(n, v),
                chosen=n in data.get("ids", ["zh"]),
            )
            for n, label in NAMES.items()
        ]
        try:
            state = task_state()
        except Exception:
            state = "unknown"
        return dict(
            english=bool(v and sync.original(v).is_file()),
            stay_en=sync.load_state(HOME / "language.json").get("mode") == "en",
            version=v,
            folder=str(sync.APP),
            running=sync.running() if v else False,
            rows=rows,
            task=state,
            logs=log_tail(),
            backups=restore_points(v),
            last=data.get("last", "尚未检查"),
        )

    @guarded
    def choose(self):
        import webview

        paths = webview.windows[0].create_file_dialog(webview.FileDialog.FOLDER)
        if not paths:
            return {}
        path = Path(paths[0])
        if (
            not (path / "Antigravity.exe").is_file()
            or not (path / "resources/app.asar").is_file()
        ):
            raise ValueError("请选择包含 Antigravity.exe 的安装目录。")
        configure(path)
        sync.save(PREF, {**prefs(), "folder": str(path)})
        return {"ok": True}

    @guarded
    def check(self):
        v = find_client()
        if not v:
            raise ValueError("请先选择反重力安装目录")
        ids = [n for n in NAMES if installed(n)]
        with futures.ThreadPoolExecutor(4) as pool:
            result = dict(zip(ids, pool.map(lambda n: probe(n, v), ids)))
        stamp = datetime.now().strftime("%m-%d %H:%M")
        sync.save(PREF, {**prefs(), "last": stamp})
        sync.record(
            "检测完成 · " + " / ".join(NAMES[k] + " " + a[1] for k, a in result.items())
        )
        return dict(results=result, last=stamp, logs=log_tail())

    @guarded
    def apply(self, ids):
        v = find_client()
        if not v:
            raise ValueError("请先选择反重力安装目录")
        if sync.running():
            raise ValueError("请先完全退出反重力，包括托盘进程。")
        results = {}
        with file_lock():
            for n in selected(ids):
                if not installed(n):
                    continue
                try:
                    item = sync.plan(n, v)
                    if item is None:
                        msg = ["current", "已是最新"]
                    elif isinstance(item, str):
                        msg = ["skip", "已跳过"]
                    else:
                        sync.apply(n, item, v)
                        if n == "zh":
                            sync.save(HOME / "language.json", {"mode": "zh"})
                        msg = ["current", "已更新"]
                except sync.ClientChanged:
                    results[n] = ["error", "客户端已重启，已暂停"]
                    break
                except Exception as e:
                    msg = ["error", problem(e)]
                results[n] = msg
                sync.record(NAMES[n] + " · " + msg[1])
        return dict(results=results, logs=log_tail())

    @guarded
    def schedule(self, ids, enable):
        ids = selected(ids)
        if enable and (not ids or not find_client()):
            raise ValueError("请先选择客户端和要维护的组件")
        if not isinstance(enable, bool):
            raise ValueError("无效请求")
        with file_lock():
            register(enable)
            sync.save(
                PREF,
                {**prefs(), "ids": ids, "enabled": enable, "folder": str(sync.APP)},
            )
        sync.record("自动同步已开启" if enable else "自动同步已关闭")
        return {"ok": True}

    @guarded
    def restore(self, name):
        v = find_client()
        if not v or name not in restore_points(v):
            raise ValueError("未找到同版本备份。")
        if task_state() != "off":
            raise ValueError("请先暂停自动同步，避免恢复后再次被替换。")
        with file_lock(), tempfile.TemporaryDirectory(dir=sync.ASAR.parent) as d:
            src = HOME / "backups" / name / "app.asar"
            dest = Path(d) / "restore.asar"
            shutil.copy2(src, dest)
            sync.verify_asar(dest, sync.sha(src.read_bytes()), v)
            sync.guard(v)
            old = (
                HOME
                / "backups"
                / (datetime.now().strftime("%Y%m%d-%H%M%S-%f") + "-" + v)
            )
            old.mkdir(parents=True)
            shutil.copy2(sync.ASAR, old / "app.asar")
            dest.replace(sync.ASAR)
        sync.record("已恢复客户端资源 " + name)
        return {"ok": True}

    def reveal(self, which):
        dest = {"backup": HOME / "backups", "log": HOME, "plugins": sync.PLUGINS}.get(
            which
        )
        if dest is None:
            return False
        dest.mkdir(parents=True, exist_ok=True)
        os.startfile(str(dest))
        return True

    def website(self):
        os.startfile("https://github.com/shitou2226/antigravity-sync")


def markup():
    site = (ROOT / "docs/index.html").read_text("utf8")
    svg = (
        site[site.index('<svg class="orbital-svg"') :].split("<!-- Architectural HUD")[
            0
        ]
        + "</svg>"
    )
    return (
        (ROOT / "desktop/index.html")
        .read_text("utf8")
        .replace("<!--PLANET-->", svg)
        .replace("/*SKIN*/", (ROOT / "desktop/skin.css").read_text("utf8"))
        .replace("/*MARKET*/", (ROOT / "desktop/market.js").read_text("utf8"))
        .replace("/*ORBIT*/", (ROOT / "docs/orbit.js").read_text("utf8"))
    )


def cached_releases(fetch):
    """Reuse only GitHub release metadata between check and install."""
    cache = {}

    def get(url, dest=None):
        if (
            dest is not None
            or not url.startswith("https://api.github.com/repos/")
            or "/releases/" not in url
        ):
            return fetch(url, dest) if dest is not None else fetch(url)
        now = time.monotonic()
        entry = cache.get(url)
        if entry is None or now - entry[0] >= 180:
            value = fetch(url)
            if len(cache) >= 32:
                cache.clear()
            cache[url] = (now, value)
        return cache[url][1].copy()

    return get


def start():
    HOME.mkdir(parents=True, exist_ok=True)
    sync.running = fast_running
    if sys.argv[1:] == ["--watch"]:
        return watch()
    sync.get = cached_releases(sync.get)
    if (ROOT / "desktop/NOTICE.txt").exists():
        shutil.copyfile(ROOT / "desktop/NOTICE.txt", HOME / "NOTICE.txt")
    if prefs().get("folder"):
        configure(prefs()["folder"])
    import webview

    webview.settings["ALLOW_FILE_URLS"] = False
    w = webview.create_window(
        "Antigravity Sync",
        html=markup(),
        js_api=Bridge(),
        width=1120,
        height=780,
        min_size=(815, 580),
        background_color="#070d19",
        text_select=True,
    )
    w.events.closing += lambda: not LOCK.locked()

    def smoke():
        for _ in range(160):
            if w.evaluate_js("document.querySelectorAll('#list .row').length>0"):
                break
            time.sleep(0.25)
        w.evaluate_js("document.getElementById('all').click()")
        report = w.evaluate_js(
            "({rows:document.querySelectorAll('#list .row').length,planet:!!document.querySelector('#nearRing path'),ready:!!window.pywebview.api, detected:document.getElementById('title').textContent.startsWith('Antigravity ')})"
        )
        if "--self-test-check" in sys.argv:
            w.evaluate_js("document.getElementById('scan').click()")
            for _ in range(480):
                time.sleep(0.25)
                if not w.evaluate_js("document.body.classList.contains('busy')"):
                    break
            report["summary"] = w.evaluate_js(
                "document.getElementById('subtitle').textContent"
            )
            report["states"] = w.evaluate_js(
                "Array.from(document.querySelectorAll('#list .pill'),e=>e.textContent)"
            )
        w.evaluate_js("document.getElementById('market').click()")
        for _ in range(80):
            time.sleep(0.1)
            if w.evaluate_js("document.querySelectorAll('#cards article').length>0"):
                break
        report["market"] = w.evaluate_js(
            "document.querySelectorAll('#cards article').length"
        )
        report["language"] = w.evaluate_js(
            "!!document.getElementById('en') && !!document.getElementById('zh')"
        )
        sync.save(HOME / "desktop-test.json", report)
        w.destroy()

    webview.start(
        smoke if sys.argv[1:] in (["--self-test"], ["--self-test-check"]) else None,
        gui="edgechromium",
        private_mode=True,
    )


if __name__ == "__main__":
    try:
        sys.exit(start())
    except Exception as e:
        if HOME.exists():
            sync.record("Desktop · " + type(e).__name__)
        if "--watch" not in sys.argv:
            ctypes.windll.user32.MessageBoxW(
                None,
                "无法启动界面，请检查 Microsoft Edge WebView2 运行时。\n"
                + type(e).__name__,
                "Antigravity Sync",
                16,
            )
        sys.exit(1)
