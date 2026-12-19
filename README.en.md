[Project website](https://shitou2226.github.io/antigravity-sync/) · [简体中文](README.md) · [Download](https://github.com/shitou2226/antigravity-sync/releases/latest) · [Issues](https://github.com/shitou2226/antigravity-sync/issues)

![Antigravity Sync for Windows](docs/banner.svg)

# Antigravity Sync

Keep Simplified Chinese localization and selected plugins in sync after Google Antigravity updates on Windows. The scheduled task waits for the app to close, checks the installed version, and backs up each component before replacing it.

## Windows desktop

[Download AntigravitySync.exe for Windows x64](https://github.com/shitou2226/antigravity-sync/releases/latest/download/AntigravitySync.exe) · [SHA-256 checksums](https://github.com/shitou2226/antigravity-sync/releases/latest)

The Chinese-language desktop app includes its own Python runtime. Windows 10/11 x64, Edge WebView2, PowerShell and curl are required. Git checkouts need Git for Windows. The current binary is unsigned.

[60-second demo with Chinese captions](https://github.com/shitou2226/antigravity-sync/releases/download/v0.3.0/demo.mp4) · [MIT license](LICENSE)

![Language switching and plugin search on an isolated Antigravity 2.42.0 copy](docs/demo.gif)

Close Antigravity and select **一键汉化** to install matching Chinese resources. **恢复英文** restores a same-version local backup and pauses automatic localization. The tool checks the package version and preload script for localization markers and verifies the saved digest before restoring. If no original is available, repair the app with the official installer first. Re-register older CLI tasks using the new setup script to honor the language preference.

Open **插件市场** to manage supported Antigravity plugins and find GitHub projects. Six release-based plugins support installation. Git checkouts must already exist. Disabling a plugin moves its directory to a sibling folder until you enable it again. Codex uses the public OpenAI catalog and the local CLI for supported install and removal actions. DeepSeek Harness lists local desktop dependencies and npm candidates tagged dsh-plugin. Copy the package name and review it in DSH before installation. Only Antigravity search sends your query to GitHub. Use public plugin names only.

Select **检查更新** to check for updates. Pick components, exit Antigravity and press **同步所选** to sync. **自动同步** registers a per-user task and saves a worker copy under `%LOCALAPPDATA%\AntigravitySync`. Turn it off before restoring a matching resource backup or deleting the executable. Existing script tasks stay under their original management.

## Optional command-line setup

Use Windows 10 or 11, Python 3.11+ with pythonw.exe, PowerShell, and curl. Git plugins also require Git for Windows. Extract the release ZIP and open PowerShell in the directory containing setup.ps1.

Preview changes without installing anything.

```powershell
python .\sync.py check --plugins agy-capsule codex-supervisor superpowers plc-programming
```

Pick one configuration. Reinstalling replaces the existing selection.

```powershell
# Simplified Chinese only
.\setup.ps1 -Action Install

# Chinese and two installed plugins
.\setup.ps1 -Action Install -Plugins agy-capsule,codex-supervisor

# Plugins only
.\setup.ps1 -Action Install -NoZh -Plugins superpowers,plc-programming
```

Exit Antigravity normally. The task checks local file metadata every five minutes while you are signed in. First run, changed client files or changed options trigger a sync. Selected plugins are checked every six hours. Failures retry hourly.

## Sources and trust

This independent project is unaffiliated with Google. Review upstream sources before enabling unattended updates. The tool does not update Antigravity itself or change permissions, proxies or debugging flags.

- [Chinese localization](https://github.com/antigravity-cn-community/Antigravity-Chinese-Localization) replaces resources/app.asar only after GitHub SHA-256 and embedded version checks.
- [AGY Capsule](https://github.com/Lumidarin/agy-capsule) uses a stable tag archive and validates plugin identity and version. There is no independent signature check.
- [Codex Supervisor](https://github.com/cxgit12138/codex-supervisor) uses a GitHub release ZIP with a digest check.
- [Superpowers](https://github.com/obra/superpowers) and [PLC Programming](https://github.com/SmailG/plc-programming) require clean Git checkouts with canonical HTTPS origins. Updates are fast-forward only.

Four more native plugins are supported. [Agent Skills](https://github.com/addyosmani/agent-skills), [Scientific Agent Skills](https://github.com/K-Dense-AI/scientific-agent-skills), [EGM](https://github.com/google/elephant-goldfish-model) and [AGY Fast](https://github.com/INK-Q/agy-fast) use fast-forward updates for Git checkouts or stable tag archives for ordinary directories. Tag archives are checked for repository identity, version and runtime layout, without independent signatures. AGY Fast requires Node.js 20+. The updater does not run upstream installers.

```powershell
.\setup.ps1 -Action Install -Plugins agent-skills,scientific-agent-skills,egm,agy-fast
```

Missing plugins are skipped. Release plugins are replaced as directories on the same volume as the backup folder. Custom edits remain in backups and are not merged automatically. The default app location is `%LOCALAPPDATA%\Programs\antigravity`. Set the user variable `ANTIGRAVITY_DIR` for a different app folder. Plugins live in `%USERPROFILE%\.gemini\config\plugins`.

## Inspect or undo

```powershell
.\setup.ps1 -Action Status
.\setup.ps1 -Action Remove
```

Removal unregisters the task. Close the app and restore files from the matching version under `%LOCALAPPDATA%\AntigravitySync\backups`. Copy app.asar to resources or restore a plugin directory after moving the current copy aside. Git updates record the previous commit ID.

Run `python -m unittest -v` for offline tests. Include only sanitized error messages in reports.
