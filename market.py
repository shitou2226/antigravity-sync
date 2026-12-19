"""Catalog adapters. Only known local IDs may reach a mutating operation."""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import quote

import sync

CATALOG = "https://raw.githubusercontent.com/openai/plugins/main/.agents/plugins/marketplace.json"
NPM = "https://registry.npmjs.org/-/v1/search?text=keywords%3Adsh-plugin&size=250"
DSH = (
    Path(os.environ.get("APPDATA", Path.home()))
    / "dsh-desktop/harness/profiles/desktop/package.json"
)
VALID = r"[a-zA-Z0-9][\w.-]*"


CATALOG_ERRORS = (
    OSError,
    ValueError,
    RuntimeError,
    KeyError,
    TypeError,
    AttributeError,
    subprocess.SubprocessError,
)


def codex(*args):
    exe = shutil.which("codex.exe", path=os.environ.get("PATH", ""))
    sync.require(exe and Path(exe).is_absolute(), "未找到 Codex CLI")
    return sync.run(exe, "plugin", *args, cwd=sync.HOME, timeout=40)


def inventory():
    data = json.loads(codex("list", "--json", "--available"))
    return {
        r["pluginId"]: r
        for r in data["available"] + data["installed"]
        if re.fullmatch(VALID + "@" + VALID, r["pluginId"], re.ASCII)
    }


def parked():
    return sync.PLUGINS.parent / "antigravity-sync-disabled"


def search(platform, q, online):
    sync.require(
        platform in ("agy", "codex", "dsh")
        and isinstance(q, str)
        and len(q) <= 48
        and re.fullmatch(r"[\w .@/-]*", q)
        and not re.search(r"(?i)(sk-|ghp_|github_pat_|[a-z0-9]{28})", q),
        "请输入简短的插件名",
    )
    rows = {}
    warnings = []

    def add(key, name, status, url, ops=(), installed=False):
        if q.lower() in (key + " " + name + " " + url).lower():
            rows[key] = dict(
                key=key, name=name, status=status, url=url, ops=ops, installed=installed
            )

    if platform == "agy":
        for name, repo in sync.SOURCES.items():
            if name == "zh":
                continue
            active = (sync.PLUGINS / name).is_dir()
            off = (parked() / name).is_dir()
            ops = (
                ["停用"]
                if active
                else ["启用"]
                if off
                else []
                if name in sync.GIT
                else ["安装"]
            )
            if active and off:
                ops = []
            add(
                name,
                repo.split("/")[1],
                "目录冲突"
                if active and off
                else "已安装"
                if active
                else "已停用"
                if off
                else "需 Git 检出"
                if name in sync.GIT
                else "可安装",
                "https://github.com/" + repo,
                ops,
                active or off,
            )
        if online:
            try:
                items = sync.get(
                    "https://api.github.com/search/repositories?q="
                    + quote("antigravity plugin " + q, safe="")
                    + "&sort=stars&per_page=24"
                )["items"]
                for item in items:
                    repo = item["full_name"]
                    if re.fullmatch(
                        VALID + "/" + VALID, repo, re.ASCII
                    ) and repo.lower() not in [
                        x.lower() for x in sync.SOURCES.values()
                    ]:
                        rows[repo] = dict(
                            key=repo,
                            name=repo,
                            status="社区候选  ★ " + str(item["stargazers_count"]),
                            url="https://github.com/" + repo,
                            ops=[],
                            installed=False,
                        )
            except CATALOG_ERRORS:
                warnings.append("GitHub 搜索不可用，显示内置目录")
    elif platform == "codex":
        try:
            local = inventory()
        except CATALOG_ERRORS:
            local = {}
            warnings.append("Codex CLI 不可用，无法管理本机插件")
        if online:
            try:
                for p in sync.get(CATALOG)["plugins"]:
                    key = p["name"] + "@openai-curated"
                    if key not in local and re.fullmatch(VALID, p["name"], re.ASCII):
                        add(
                            key,
                            p["name"],
                            "在线目录",
                            "https://github.com/openai/plugins",
                        )
            except CATALOG_ERRORS:
                warnings.append("OpenAI 在线目录不可用")
        for key, r in local.items():
            active = r.get("installed", True)
            ops = ["移除"] if active else ["安装"]
            if r.get("installPolicy") not in ("AVAILABLE", None):
                ops = []
            add(
                key,
                key.split("@")[0],
                "已安装" if active else "可用",
                "https://github.com/openai/plugins"
                if key.endswith("@openai-curated")
                else "",
                ops,
                active,
            )
    else:
        try:
            deps = sync.load(DSH)["dependencies"]
        except (OSError, ValueError, KeyError):
            deps = {}
            warnings.append("未检测到 DSH Desktop 配置")
        packages = {}
        if online:
            try:
                packages = {
                    x["package"]["name"]: x["package"]["version"]
                    for x in sync.get(NPM)["objects"]
                }
            except CATALOG_ERRORS:
                warnings.append("npm 目录暂不可用")
        for name in dict.fromkeys([*deps, *packages]):
            if re.fullmatch("(@" + VALID + "/)?" + VALID, name, re.ASCII):
                add(
                    name,
                    name,
                    "本机依赖" if name in deps else "npm  " + packages[name],
                    "https://www.npmjs.com/package/" + name if name in packages else "",
                    [],
                    name in deps,
                )
    return dict(
        rows=sorted(rows.values(), key=lambda r: not r["installed"]),
        warning=" · ".join(warnings),
    )


def change(platform, name, action):
    rows = search(platform, "", False)["rows"]
    sync.require(
        any(r["key"] == name and action in r["ops"] for r in rows),
        "状态已变化，请刷新目录",
    )
    if platform == "codex":
        codex({"安装": "add", "移除": "remove"}[action], name)
        sync.require(
            inventory().get(name, {}).get("installed", False) == (action == "安装"),
            "请在 Codex 中核对安装状态",
        )
        return
    ver = sync.version()
    sync.guard(ver)
    active = sync.PLUGINS / name
    off = parked() / name
    if action == "安装":
        meta = sync.get(
            "https://api.github.com/repos/" + sync.SOURCES[name] + "/releases/latest"
        )
        sync.apply(name, sync.pinned(name, meta), ver, install=True)
    else:
        src, dst = (active, off) if action == "停用" else (off, active)
        dst.parent.mkdir(parents=True, exist_ok=True)
        sync.require(not dst.exists(), "目标目录已存在")
        sync.guard(ver)
        src.rename(dst)
