# Kindle Desk

把吃灰的 Kindle 变成桌面状态监控仪：天气、agent 任务、车、家里温度、读书进度、人物关系。锁屏就显示，按电源键照样看书。

![示例，数据都是编的](docs/demo.png)

## 怎么用

把这段话发给你的 agent。它要能在电脑上运行命令，比如 Claude Code 或 Codex：

> 按 https://github.com/realmoogone/kindle-desk 的说明，把我的 Kindle 改成桌面信息屏。Kindle 已经用数据线插好了，你自己看着办，需要我动手的时候叫我。

整个过程需要你做四件事：告诉它型号，在 Kindle 上点开越狱的那本书，再点开连接用的那本书，最后插上充电器看画面。

**越狱有风险**：可能失去保修，极少数情况会变砖。只用你自己的、过了保的机器。不要注销账号，也不要恢复出厂。

## 给 agent 看的

1. 把本仓库下载到用户的 skills 目录：Claude Code 是 `~/.claude/skills/kindle-desk`，Codex 是 `~/.codex/skills/kindle-desk`，其他 agent 放在任意固定位置。
2. 完整阅读 [SKILL.md](SKILL.md)，按里面的顺序和规矩做。

## 需要

- 一台能越狱的 Kindle，型号和固件由 skill 去查
- 一台经常开着的电脑（Windows、mac 或 Linux），或者装了 Docker 的 [NAS](references/nas.md)
- Python 3.9+、Pillow、Chrome 或 Edge
- 电脑和 Kindle 在同一个 Wi-Fi

目前只在 Kindle Oasis 3（固件 5.18.2.1.1）加 Windows 11 上完整跑通过。别的型号欢迎在 Issues 里告诉我结果。

## English

Turn an idle, jailbroken Kindle into a desk dashboard on its lock screen: live while charging, refreshed hourly on battery. Point a coding agent at this repo and ask it to follow `SKILL.md`. The instructions and pages are in Chinese. Tested end to end on one Kindle Oasis 3 with Windows 11.

## 致谢

Kindle 端的显示方式来自 cyancity 的 [kindle-gadget](https://github.com/cyancity/kindle-gadget)（MIT）。越狱方法来自 [KindleModding](https://kindlemodding.org) 社区。天气来自 [Open-Meteo](https://open-meteo.com)，底图来自 [Natural Earth](https://www.naturalearthdata.com)。字体为思源黑体和思源宋体（OFL），安装时从 Google Fonts 下载。
