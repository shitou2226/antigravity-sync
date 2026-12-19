[项目主页 · 安装命令生成器](https://shitou2226.github.io/antigravity-sync/) · [English](README.en.md) · [下载最新版本](https://github.com/shitou2226/antigravity-sync/releases/latest) · [报告问题](https://github.com/shitou2226/antigravity-sync/issues)

![Antigravity Sync · Windows 反重力汉化与插件自动更新](docs/banner.svg)

[![Windows tests](https://github.com/shitou2226/antigravity-sync/actions/workflows/checks.yml/badge.svg)](https://github.com/shitou2226/antigravity-sync/actions/workflows/checks.yml)
[![Release](https://img.shields.io/github/v/release/shitou2226/antigravity-sync?color=137969)](https://github.com/shitou2226/antigravity-sync/releases)
![Windows x64](https://img.shields.io/badge/Desktop-EXE%20x64-356a99)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-1864ad)

# Antigravity Sync

**Google Antigravity 更新后又变回英文了？** 这个 Windows 工具会识别本机版本，匹配同版本简体中文资源，顺便更新你选中的插件。你正常退出反重力后，它会备份旧文件再安装。没有对应版本时，每小时重试一次。

[快速上手](#快速上手) · [支持范围](#支持范围) · [查看状态](#查看状态) · [恢复与卸载](#恢复与卸载)

## 快速上手

**[下载 Windows x64 桌面版 · AntigravitySync.exe](https://github.com/shitou2226/antigravity-sync/releases/latest/download/AntigravitySync.exe)**　[版本记录和 SHA-256 校验值](https://github.com/shitou2226/antigravity-sync/releases/latest)

下载后双击运行，无需安装 Python。适用于 Windows 10/11 x64，需要 Microsoft Edge WebView2 运行时、PowerShell 和 curl。使用 Git 仓库版插件时还需要 Git for Windows。当前 EXE 未签名，可用 PowerShell 的 `Get-FileHash .\AntigravitySync.exe` 核对发布页校验值。

[一分钟操作视频 · 中文字幕](https://github.com/shitou2226/antigravity-sync/releases/download/v0.3.0/demo.mp4) · [MIT 许可证](LICENSE)

![在反重力 2.42.0 独立副本上切换语言、启停插件和搜索三个插件目录](docs/demo.gif)

### 切换语言

完全退出反重力，点 **一键汉化**。工具会下载同版本社区资源，校验摘要，备份当前文件并替换。重新打开反重力即可看到中文。

点 **恢复英文** 会备份当前资源并恢复同版本英文副本，之后后台只检查选中的插件。需要重新启用中文时点 **一键汉化**。旧版脚本任务请先用新版安装脚本按原选项重新注册。

如果恢复按钮不可用，说明本机缺少可识别的同版本英文备份。工具依据包版本与预加载脚本中的汉化特征筛选本地备份，恢复前核对保存的 SHA-256。请使用来源可信的原始安装文件。已在别处汉化且没有原件时，先用官方安装包修复，再执行汉化。

### 插件市场

进入 **插件市场**，切换平台，输入关键词并点 **在线搜索**。勾选 **仅本机** 查看已安装或停用的项目。

| 平台 | 可以做什么 | 试搜 |
| --- | --- | --- |
| 反重力 | 安装下表中的 6 个发布版插件，启停已识别插件。两个 Git 插件需先检出。其余 GitHub 候选提供源码链接 | `capsule` |
| Codex | 从 OpenAI 公共目录和本机市场检索，通过支持 `codex plugin` 的 CLI 安装或移除可管理项 | `gmail` |
| DeepSeek Harness | 对照 DSH Desktop 本机依赖与 npm 的 dsh-plugin 标签目录，复制包名，到原客户端核对安装 | `compare` |

反重力停用操作会把插件移到同级的 `antigravity-sync-disabled` 目录，启用时移回。操作前先退出反重力。在线搜索会将反重力关键词发给 GitHub，另外两个平台下载公共目录后在本机筛选。请只输入公开插件名，安装前核对作者和源码。

### 自动更新

1. 点 **检查更新** 查看简体中文和已安装插件的状态。未识别客户端时，点 **选择目录** 指向包含 Antigravity.exe 的文件夹。
2. 勾选需要维护的组件。完全退出反重力后，点 **同步所选**。非 Git 插件会整体替换目录，确认前请留意手动修改。
3. 需要后台更新时打开 **自动同步**。应用将工作副本保存到 `%LOCALAPPDATA%\AntigravitySync\worker.exe`，注册用户级计划任务。登录期间每 5 分钟检查本地文件，每 6 小时巡检插件。失败后每小时重试。已有脚本任务时，桌面版会保留原任务，避免重复更新。
4. 恢复界面资源前，请关闭自动同步并退出反重力。在 **备份与恢复** 选择同版本备份。插件目录和 Git 提交的恢复方法见下文。

## 可选的脚本版

需要 Windows 10/11、[Python 3.11 或更高版本](https://www.python.org/downloads/windows/) 和系统自带的 PowerShell、curl。Git 插件还需要 [Git for Windows](https://git-scm.com/download/win)。

从 [Releases](https://github.com/shitou2226/antigravity-sync/releases/latest) 下载 ZIP，解压后进入包含 `setup.ps1` 的目录，在 PowerShell 中运行。

**1. 先预览**　只查询版本，不改动反重力，也不注册任务。

```powershell
python .\sync.py check --plugins agy-capsule codex-supervisor superpowers plc-programming
```

**2. 选择一种安装方式**　只想保持中文界面，运行第一条即可。若 Windows 提示下载的脚本被锁定，先检查脚本内容，确认来源后在文件属性中解除锁定。如果系统执行策略禁止脚本，请按组织规则处理，也可用 Python 直接预览。

```powershell
# 仅同步简体中文资源
.\setup.ps1 -Action Install

# 同步汉化，以及已安装的 AGY Capsule 和 Codex Supervisor
.\setup.ps1 -Action Install -Plugins agy-capsule,codex-supervisor

# 保留原版界面，仅维护 Superpowers
.\setup.ps1 -Action Install -NoZh -Plugins superpowers
```

**3. 正常退出反重力**　任务在当前用户登录期间每 5 分钟检查一次本地文件。首次安装、客户端文件变化或配置更改会触发同步。已选插件每 6 小时巡检一次，其余时间无变化则跳过联网。再次运行安装命令可替换之前的选择。

> 独立社区工具，与 Google 无隶属关系。安装会使用下表列出的上游代码，汉化会替换客户端的 `resources/app.asar`。启用前请确认信任相应来源。工具不修改命令审批、代理或调试端口。

## 支持范围

| 组件 | 更新依据 | 安装前检查 |
| --- | --- | --- |
| [简体中文](https://github.com/antigravity-cn-community/Antigravity-Chinese-Localization) | 与客户端版本完全相同的发布标签 | GitHub SHA-256、ASAR 内部版本及入口 |
| [AGY Capsule](https://github.com/Lumidarin/agy-capsule) | 最新稳定版源码标签 | 插件名称与版本，源码包无独立签名校验 |
| [Codex Supervisor](https://github.com/cxgit12138/codex-supervisor) | 最新稳定版 ZIP | GitHub SHA-256、插件名称与版本 |
| [Superpowers](https://github.com/obra/superpowers) | 上游默认分支 | HTTPS 来源、干净工作区、仅快进 |
| [PLC Programming](https://github.com/SmailG/plc-programming) | 上游默认分支 | 同上 |
| [Agent Skills](https://github.com/addyosmani/agent-skills) | 稳定版标签或 Git 快进 | 核对来源与技能目录 |
| [Scientific Agent Skills](https://github.com/K-Dense-AI/scientific-agent-skills) | 稳定版标签或 Git 快进 | 核对来源与技能目录 |
| [Elephant-Goldfish Model](https://github.com/google/elephant-goldfish-model) | 稳定版标签或 Git 快进 | 插件目录使用 `egm`，核对技能入口 |
| [AGY Fast](https://github.com/INK-Q/agy-fast) | 稳定版标签或 Git 快进 | 额外检查预构建的 MCP 入口，需要 Node.js 20+ |

**启用上述四个原生插件的自动更新**　下面的命令也会保留中文同步。需要同时维护其他插件时，将它们一起写入列表。

```powershell
.\setup.ps1 -Action Install -Plugins agent-skills,scientific-agent-skills,egm,agy-fast
```

这四个插件按安装形式选择更新方式。Git 检出只允许快进，普通目录将上游稳定版标签解析为提交号再下载，校验仓库、名称、版本与入口。标签归档无独立签名。工具不运行第三方安装脚本，不安装额外依赖。插件自身的钩子和工具可能在客户端启用后运行。

插件必须已安装在 `%USERPROFILE%\.gemini\config\plugins`。非 Git 插件会整体替换目录，手改内容保留在备份里，不自动合并。Git 插件支持指向检出目录的链接。工具不负责安装或升级反重力本体。

## 查看状态

```powershell
.\setup.ps1 -Action Status
```

一次版本检查的示例输出如下。时间戳已省略。

```text
Antigravity 2.42.0 | check
zh | current
agy-capsule | current
codex-supervisor | current
superpowers | current
plc-programming | current
```

| 日志 | 含义 |
| --- | --- |
| `current` | 当前版本已匹配 |
| `available` | 预览发现更新 |
| `Waiting for Antigravity to exit` | 客户端仍在运行，关掉托盘进程后等待下一轮 |
| `not installed` | 跳过未安装的插件 |
| `curl.exe exited 22` | 检查 GitHub 是否已有同版本发布，或是否触发了访问频率限制 |

日志和状态位于 `%LOCALAPPDATA%\AntigravitySync`。默认客户端位置为 `%LOCALAPPDATA%\Programs\antigravity`。自定义目录可设置用户环境变量 `ANTIGRAVITY_DIR` 指向包含 Antigravity.exe 的文件夹，重新登录后生效。汉化支持跨盘安装。非 Git 插件目录和备份需在同一磁盘。

## 恢复与卸载

1. 桌面版关闭 **自动同步** 后即可删除 EXE。脚本版运行 `.\setup.ps1 -Action Remove` 移除定时任务。已安装的汉化、插件和备份会保留。
2. 退出反重力，在 `%LOCALAPPDATA%\AntigravitySync\backups` 中找到与当前版本一致的备份。
3. 汉化可将备份的 `app.asar` 复制回客户端 `resources`。插件可先重命名现有目录，再复制回同名备份。Git 插件记录了更新前的提交号，可在对应仓库检查差异后恢复。

## 参与维护

运行 `python -m unittest -v` 即可离线测试。欢迎提交 [Issue](https://github.com/shitou2226/antigravity-sync/issues)，附上客户端版本、插件名和脱敏后的报错。不要附带登录信息或完整配置。

感谢上表各项目维护者。此仓库只分发同步工具，汉化包和插件从各自项目获取。


## 从源码构建 Windows 桌面版

使用 64 位 Python 3.11 创建虚拟环境，运行以下 PowerShell 命令。构建结果在 `dist\AntigravitySync.exe`。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-desktop.txt
.\.venv\Scripts\python.exe -m unittest -v
.\build-desktop.ps1 -Python .\.venv\Scripts\python.exe
```

桌面端使用 pywebview 和系统 WebView2 渲染界面，复用官网的星球动画。第三方声明见 [NOTICE](desktop/NOTICE.txt)。

## 许可证

本项目采用 [MIT](LICENSE)。第三方依赖见 [NOTICE](desktop/NOTICE.txt)，汉化资源和插件各自遵循上游许可。
