<div align="center">
  <h1 align="center">
    <img src="icons/icon.png" width="200" alt="ok-ww logo"/>
    <br/>
    ok-ww
  </h1>

  <p>
    一个基于图像识别的鸣潮自动化程序，支持后台运行，基于 <a href="https://ok-script.com">ok-script</a> 开发。
    <br />
    An image-recognition-based automation tool for Wuthering Waves, with background mode support, developed with <a href="https://ok-script.com">ok-script</a>.
  </p>

  <p><i>通过 Windows 接口模拟用户进行操作，无内存读取、无文件修改</i></p>
</div>

<!-- Badges -->
<div align="center">

![平台](https://img.shields.io/badge/platform-Windows-blue)
[![Discord](https://img.shields.io/discord/296598043787132928?color=5865f2&label=%20Discord)](https://discord.gg/vVyCatEBgA)

</div>

<p align="center"><strong>官方网站：</strong> <a href="https://ok-script.com/ok-ww">https://ok-script.com/ok-ww</a></p>

### [English](docs/en/index.md) | 中文说明 | [繁體中文](docs/zh-TW/index.md) | [日本語](docs/ja/index.md)

**演示与教程:** [![YouTube](https://img.shields.io/badge/YouTube-%23FF0000.svg?style=for-the-badge&logo=YouTube&logoColor=white)](https://youtu.be/h6P1KWjdnB4)

---

## ⚠️ 免责声明

本软件为外部辅助工具，旨在自动化《鸣潮》的部分游戏流程。它完全通过模拟常规用户界面与游戏交互，遵循相关法律法规。本项目旨在简化用户的重复性操作，不会破坏游戏平衡或提供不公平优势，也绝不会修改任何游戏文件或数据。

本软件开源、免费，仅供个人学习与交流使用，请勿用于任何商业或营利性目的。开发者团队拥有本项目的最终解释权。因使用本软件而产生的任何问题，均与本项目及开发者无关。

请注意，根据库洛官方的《鸣潮》公平运营声明：
> 严禁利用任何第三方工具破坏游戏体验。
> 我们将严厉打击使用外挂、加速器、作弊软件、宏脚本等违规工具的行为，这些行为包括但不限于自动挂机、技能加速、无敌模式、瞬移、修改游戏数据等操作。
> 一经查证，我们将视违规情况和次数，采取包括但不限于扣除违规收益、冻结或永久封禁游戏账号等措施。

**使用本软件即表示您已阅读、理解并同意以上声明，并自愿承担一切潜在风险。**

## 📥 下载与安装

**推荐使用 [OK脚本管家（OK-Manager）](https://github.com/ok-oldking/ok-manager) 下载和管理 ok-ww。** 它可以一键安装、自动更新 ok-ww，并把鸣潮和其他游戏的日常脚本（如原神的 BetterGI、崩坏：星穹铁道的三月七小助手、绝区零的绝区零一条龙、明日方舟的 MAA）排进队列依次执行。

1. 从 [GitHub](https://github.com/ok-oldking/ok-manager/releases/latest) 或 [Mirror酱](https://mirrorchyan.com/zh/projects?rid=ok-manager) 下载 OK-Manager 安装包（文件名以 `-setup.exe` 结尾）并安装。
2. 在「项目管理」页点击「添加项目」→「内置项目…」，选择 OK-WW（鸣潮）。
3. 选择 GitHub 或 Mirror酱 自动下载并安装 ok-ww。

也可以在 [Releases](https://github.com/ok-oldking/ok-wuthering-waves/releases/latest) 页面直接下载 ok-ww 的安装包或免安装包，每个文件的用途见发布页的“下载哪个文件”。

Apple 芯片的 Mac 有实验性支持，仅限国际服客户端。发布页的“Mac（Apple 芯片，实验性）”一节会列出该版本的 DMG，没有这一节的版本不含 Mac 安装包。要求和用法见 [Mac 说明](https://github.com/ok-oldking/ok-wuthering-waves/blob/master/docs/development/mac-foreground.md)。

如果 GitHub 下载较慢，可以从 [百度网盘](https://pan.baidu.com/s/1-Hi0nBcLW9dZvg3zSpENng?pwd=vjg2)（提取码 `vjg2`）或 [夸克网盘](https://pan.quark.cn/s/1315d900b582) 免费下载 ok-ww。

## ✨ 主要功能
<img width="1217" height="945" alt="ok-ww 界面演示" src="readme/demo.webp" />

*   **高分辨率支持**: 流畅运行于 4K 及以下所有 16:9 分辨率（最低 1280x720）。部分功能兼容 21:9 等超宽屏。
*   **后台模式**: 支持游戏窗口最小化或被遮挡时在后台运行，不影响您使用电脑。
*   **智能识别**: 全角色自动识别，无需手动配置技能序列，一键启动。
*   **自动静音**: 在后台运行时，可自动将游戏静音。

### 刷共鸣者材料

1. 在游戏中打开索拉指南的“素材获取”。
2. 选择“培养目标”，并设置所需的培养数量。
3. 返回大世界，在 ok-ww 的“手动任务”中运行“刷共鸣者材料”。

任务先清理培养目标“声骸培养”中的梦魇聚落（不消耗体力），再依次刷取“共鸣者突破材料”和“技能升级材料”两行，已满足的行跳过。材料行都已满足或本周次数用尽后，剩余结晶波片用于刷“声骸培养”中的无音区。“声骸套装无音区”“声骸套装梦魇聚落”两个开关默认开启。日常任务的“刷什么”可选“培养目标”，按本任务的设置刷取。“共鸣者突破材料”和“技能升级材料”两个开关默认开启，可关闭不需要的行。技能升级材料每周只能领取 3 次奖励；本周次数为 0 时跳过该行，刷取中用尽则结束该行。领取后读取物品详情的实际库存，逐项显示缺口。需求满足或当前结晶波片不足 60 点时，任务退出副本。任务不补充体力，也不使用双倍领取。支持简体中文游戏界面和 16:9 分辨率。

识别或跳转失败时，任务停止并保存错误截图。确认领取后若无法核实结果，任务停止，避免重复领取。声骸收取不影响材料奖励领取。

## 🔧 疑难解答 (Troubleshooting)

如果遇到问题，请在提问前按以下步骤逐一排查：

1.  **杀毒软件**：将软件的安装目录添加到您的杀毒软件（包括 Windows Defender）的**信任区或白名单**中，以防文件被误删或拦截。
2.  **显示设置**：
    *   一般可以开启游戏内滤镜。
    *   可以开启 Windows HDR，但必须关闭 Auto HDR（自动 HDR）。
    *   建议关闭显卡滤镜，例如 RTX HDR、RTX 动态亮丽（RTX Dynamic Vibrance）、AMD 锐化等。
    *   使用游戏默认的亮度设置。
    *   关闭任何在游戏画面上显示信息的叠加层（如 MSI Afterburner、Fraps 等显示的帧率）。
3.  **自定义按键**：如果您修改了游戏内的默认按键，请务必在 `ok-ww` 的设置中进行同步配置。仅支持设置中列出的按键。
4.  **软件版本**：检查并确保您使用的是最新版本的 `ok-ww`。
5.  **游戏性能**：请确保游戏能稳定在 **60 FPS** 运行。如果帧率不稳定，请尝试降低游戏画质或分辨率。
6.  **游戏断线**：在 `ok-ww` 设置中开启“启动后关闭启动器”，确保启动器进程未在运行；或者使用源码运行。
7.  **OpenVINO 报错**：如果遇到 `0x000005` 报错，并且使用的是带 NPU 的 Intel CPU，请更新至 Intel 最新的 NPU 驱动。
8.  **寻求帮助**：如果以上步骤都无法解决您的问题，请通过 Discord 提交详细的错误报告。
9.  **关闭自动奔跑**：游戏设置里关闭自动奔跑。
10. **为所有角色装备主声骸**：队伍中的每个角色都必须装备主声骸（画面右下角应显示声骸技能图标）。任何一个角色未装备主声骸时，自动战斗将无法正常运行，并可能反复锁定敌人而不攻击。

---

## 💻 开发者专区

### 从源码运行

开发环境、源码运行和贡献说明请参阅[贡献指南](docs/development/contributing.md)。

### AI 技能

在支持项目技能的编码代理中打开本仓库，即可通过技能名称或自然语言提出相关请求。有关具体用法、准备工作和执行流程，请询问编码代理；技能的详细说明也可通过下面的链接查看。

使用队伍评估或改进技能前，请先选好队伍，并进入游戏中的「深境再临」或「终焉矩阵」。

| 技能 | 简介 |
| --- | --- |
| [evaluate-team](.agents/skills/evaluate-team/SKILL.md) | 通过多次战斗评估当前队伍的自动战斗循环并提出建议。 |
| [improve-team](.agents/skills/improve-team/SKILL.md) | 根据队伍评估结果提出并验证角色自动战斗改进。 |
| [ok-script-develop](.agents/skills/ok-script-develop/SKILL.md) | 使用 ok-script 开发和验证游戏自动化功能。 |
| [ok-script-tasks](.agents/skills/ok-script-tasks/SKILL.md) | 创建、修改或审查自动化任务。 |
| [ok-ww-characters](.agents/skills/ok-ww-characters/SKILL.md) | 开发、审查和测试角色自动战斗逻辑。 |
| [ok-script-i18n](.agents/skills/ok-script-i18n/SKILL.md) | 添加、同步和编译任务界面翻译。 |
| [deploy](.agents/skills/deploy/SKILL.md) | 提交已完成的修改，创建版本标签并发布。 |
| [use-local-venv](.agents/skills/use-local-venv/SKILL.md) | 运行 Python 命令时优先使用仓库的本地虚拟环境。 |

### 命令行参数

您可以通过命令行参数实现自动化启动。

```powershell
# 示例：启动后自动执行日常任务（一条龙），并在任务完成后退出程序
.\.venv\Scripts\python.exe main.py -t DailyTask -e
```

*   `-t` 或 `--task`: 启动后自动执行指定任务，可填写任务的类名（如 `DailyTask`）或任务名称。
*   `-e` 或 `--exit`: 任务执行完毕后自动退出程序。

常用任务（`-t` 可填写类名）：

| 类名 | 任务 |
| --- | --- |
| `DailyTask` | 日常一条龙 |
| `FarmEchoTask` | 刷4C(大世界/副本) |
| `NightmareNestTask` | 梦魇巢穴 |
| `TacetTask` | 无音区 |
| `ForgeryTask` | 凝素领域 |
| `SimulationTask` | 模拟领域 |
| `CultivationTask` | 刷共鸣者材料 |
| `MultiAccountDailyTask` | 多账号一条龙 |
| `MultiAccountConfigTask` | 多账号配置执行 |
| `MergeEchoTask` | 融合已弃置声骸 |
| `EnhanceEchoTask` | 批量强化声骸 |
| `ChangeEchoTask` | 批量修改声骸主属性 |
| `GardenTask` | 自动周常乐园 |

## 💬 加入我们

*   **社区 (QQ 群 / QQ 频道)**: [点击查看](https://ok-script.com/community/?project=ok-ww)
*   **开发者群**: `926858895` ( **注意**: 此群仅面向有开发能力、希望参与贡献的开发者，入群前请确保您已能够从源码成功运行项目。)
*   **Discord**: [点击加入](https://discord.gg/vVyCatEBgA)

本项目基于 [ok-script](https://ok-script.com) 框架开发，简单易维护。欢迎有兴趣的开发者使用 [ok-script](https://ok-script.com) 开发您自己的自动化项目。

## ❤️ 赞助与致谢

### 赞助商 (Sponsors)
*   **EXE 签名**: Free code signing provided by [SignPath.io](https://signpath.io/), certificate by [SignPath Foundation](https://signpath.org/).

### 致谢
*   [lazydog28/mc_auto_boss](https://github.com/lazydog28/mc_auto_boss)
*   [ok-oldking/OnnxOCR](https://github.com/ok-oldking/OnnxOCR)
*   [zhiyiYo/PyQt-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets)
*   [Toufool/AutoSplit](https://github.com/Toufool/AutoSplit)
