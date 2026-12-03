---
name: uu-ssh-bridge
description: 远程直连桥——经一条加密通道（默认 UU 远程的端口映射，可换 Tailscale、frp）用 SSH 直接在另一台机器上跑命令、传文件，拿到原文和真实退出码，0.2 秒一个来回，不用截图点远程桌面。带一次性搭建（钥匙带来源限定、ssh 别名、边界自检）、日常工具 bridge（run／gui／push／pull／check，超时、长输出落盘、审计日志；gui 投进对端图形登录会话，拿得到钥匙串里的 Claude、git、浏览器登录态）和使用规矩（只读直接跑，改动先报主人）。触发词：远程直连、bridge gui、对端钥匙串、远程跑 claude、远程 git pull、直连另一台机器、在 mini 上跑、到那台机器上看看、远程跑命令、远程传文件、SSH 通道、UU 端口映射、bridge run、bridge check、通道断了。
---

# 远程直连桥（uu-ssh-bridge）

让 AI 在本机用一条命令到另一台机器上干活：`bridge run <机器> '<命令>'`。走的是加密通道里的 SSH，回来的是原文，不是截图。

工具在本技能目录的 `scripts/bridge.py`（只用 Python 标准库）。下文的 `bridge` 指：

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/skills/uu-ssh-bridge/scripts/bridge.py"
```

Claude Code 载入本技能时会把 `${CLAUDE_PLUGIN_ROOT}` 换成插件的实际安装目录；不替换这个变量的客户端（如 Codex），用本 `SKILL.md` 所在目录下的 `scripts/bridge.py`。

跑过 `bridge shim` 后，`~/.local/bin/bridge` 就是它，直接敲 `bridge` 即可；插件升级后不用重跑。

## 规矩（每次用都照这个）

1. **只读命令直接跑**：看状态、读日志、查进程、列目录、看配置、`git status`／`git log` 这类。
2. **改动类先报主人，得到同意再跑**：装或卸软件、改配置文件、重启服务或机器、换版部署、动系统设置、删文件、`git push`、改定时任务。报的时候写清：在哪台机器、跑哪条命令、会改什么、怎么撤回。主人对这一条的同意不延伸到下一条。
3. **不碰凭据**：不在对端读、打印、复制密钥、令牌、密码、钥匙串；命令输出里意外带出凭据，不转述、不落进任何文档。
4. **不改网络分流**：代理、路由、DNS、防火墙、VPN 配置一律不动，哪怕是为了让通道更稳。
5. **不加固主人的机器，除非他点名**：`bridge check --target-audit` 查出来的隐患只报给主人，加固做法见 `references/hardening.md`，由主人决定做不做。
6. 长输出别往对话里贴：`bridge run` 超过 8000 字节会自动落盘，只回头尾各 40 行和文件路径；需要细看就 `grep`／`sed -n` 那个文件。

## run 还是 gui

| 要做的事 | 用 | 为什么 |
|---|---|---|
| 要用对端钥匙串里的登录：Claude（`claude …`）、git 推拉（`git pull`／`fetch`／`push`／`ls-remote`）、浏览器登录态、`gh` 等 | `bridge gui` | SSH 会话拿不到对端桌面会话的钥匙串，`claude auth status` 会显示未登录，git 会报 `could not read Username` |
| 其余一切：看状态、读日志、查进程、跑脚本、传文件前后核对 | `bridge run` | 更快（约 0.15 秒对 0.4 秒），不进对端的 launchd |

`bridge gui` 的做法：经 SSH 在对端 `/tmp` 建临时目录，写一个一次性 LaunchAgent（Label 带随机后缀，并发不撞），`launchctl bootstrap gui/<uid>` 投进对端已登录的桌面会话里跑（对端登录 shell 的 PATH，工作目录为家目录）；等它跑完，把退出码写进输出文件末行再解析出来，回原文和真实退出码；最后 `launchctl bootout`、删临时目录。超时会 bootout，连同子进程一起结束。只在 macOS 对端可用，且对端要有人登录着桌面（UU 远程能连上就说明在）。

`gui` 和 `run` 的规矩一样：只读的直接跑，改动先报。`git pull`、`claude` 带改动的调用，都算改动。

UU「终端远控」窗口代敲**降为最后的退路**：只在 `bridge gui` 也不通时才用（见下文「通道断了怎么退回」）。

## 日常用法

```bash
bridge run mini 'uptime; df -h /'              # 跑一条命令，退出码原样返回
bridge run mini 'tail -n 200 ~/Library/Logs/x.log' --timeout 30
bridge run mini - < 诊断.sh                    # 多行脚本走标准输入（对端 bash 执行）
bridge run mini 'which node' --login           # 要用对端 ~/.zprofile 里的 PATH（brew、node 等）时加 --login
bridge gui mini 'claude auth status'           # 要钥匙串的命令投进对端桌面会话跑
bridge gui mini 'cd ~/repo && git ls-remote origin HEAD' --timeout 60
bridge push mini ./a.txt /tmp/a.txt            # 传上去（目录自动递归）
bridge pull mini '~/Desktop/report.csv' ./     # 拉下来
bridge check mini                              # 通道、映射、钥匙、三条边界
bridge log -n 20                               # 看审计日志
```

读结果的要点：

- 退出码是对端命令的真实退出码；`124` ＝ 超时被断开；`255` 多半是连接层（通道断、钥匙不认），先 `bridge check`。
- 对端非交互 SSH 的 PATH 只有系统目录（`/usr/bin:/bin:/usr/sbin:/sbin`），找不到命令先试 `--login`。
- `run` 里遇到 `could not read Username`、`claude` 显示未登录，就是缺钥匙串：改用 `bridge gui`。要让对端已有的常驻任务立即跑一拍，也可以 `bridge run mini 'launchctl kickstart gui/$(id -u)/<任务名>'`（任务名用 `launchctl list` 查；算改动，先报）。
- `gui` 的退出码：`125` ＝ 没能投进桌面会话（对端没人登录桌面）；`126` ＝ 没读到退出码标记；其余与 `run` 相同。
- 每条 `run`／`gui`／`push`／`pull`／`check` 都往本机 `~/.local/state/uu-ssh-bridge/audit.jsonl` 记一行（时间、机器、命令、退出码、用时、落盘路径），主人随时可查 AI 在对端干过什么。

## `bridge check` 查什么

| 项 | 判据 |
|---|---|
| 通道在线 | UU：`UURemote` 进程在跑；Tailscale：`tailscale status` 正常；frp：`frpc` 在跑 |
| 映射存活 | 连本机映射口能收到 `SSH-` 开头的握手 |
| 钥匙可用 | 用别名登上对端、回出主机名 |
| 边界一 映射口只对本机 | 映射口只监听 `127.0.0.1`／`::1`，从本机网卡地址连不上 |
| 边界二 绕开通道被拒 | 拿同一把钥匙直连对端局域网地址的 22 端口，被拒（`Permission denied`）；不可达时记「提醒」，没测到 from= 本身 |
| 边界三 钥匙本身收紧 | 本机私钥权限 600；对端 `authorized_keys` 里这把钥匙那一行以 `from="…"` 开头 |

任一项「不通过」，退出码 1。加 `--target-audit` 另外只读查对端的历史隐患（密码登录是否开着、22 端口是否在所有网卡上监听、有没有不带来源限定的旧钥匙），只出「提醒」，不改。

## 通道断了怎么退回

按顺序试，能用前一级就别降：

1. **先自查**：`bridge check <机器>` 看断在哪一环——UU 没在跑就请主人打开 UU 远程并登录；映射状态不是「成功」就请主人在 UU「端口映射」窗口里把那条规则的开关关了再开。缺钥匙串不是断，用 `bridge gui`。
2. **UU 终端窗口代粘（最后的退路之一）**：UU 远程连上对端后有「终端远控」窗口（对端的一个终端）。把要跑的命令写好，请主人粘进去回车、把输出贴回来；有电脑操作能力的客户端可在主人同意后代为粘贴。只粘只读命令；改动类照规矩先报。
3. **命令块交人粘贴**：以上都不行，就把命令写成一个代码块（一条一块、可直接复制），交主人在对端终端里粘贴执行，再把输出贴回来。

不要因为通道断了就去改网络分流、开别的远程登录方式或换通道——那是主人的决定。

## 一次性搭建

搭新机器、换通道时读 `references/setup.md`（含 UU 端口映射逐步指引）。最短路径：

```bash
bridge setup mini --user <对端账号> --lan-addr <对端局域网IP>   # 生成钥匙、写 ssh 别名和配置，打印对端要粘的一行
# 对端：系统设置 › 通用 › 共享 › 远程登录 打开；终端里粘上一步打印的那行
# 本机：UU 远程 › 端口映射 › 添加：本地端口 22022 → 目标地址 127.0.0.1、目标端口 22
bridge check mini
bridge shim                                                      # 可选：放一个 bridge 快捷入口
```

个人信息（机器名、账号、端口、IP、钥匙路径）只存本机 `~/.config/uu-ssh-bridge/config.json`，不进任何仓库。

## 换通道

通道是可替换的，配置里 `channel` 一项决定：

| channel | 连到哪 | 边界一 | 来源限定 |
|---|---|---|---|
| `uu`（默认） | 本机 `127.0.0.1:<本地端口>` | 适用 | `from="127.0.0.1,::1"` |
| `frp` | 本机 visitor 口 | 适用 | `from="127.0.0.1,::1"` |
| `tailscale` | 对端 100.x 地址或 MagicDNS 名，22 端口 | 不适用（由 tailnet ACL 管） | `from="100.64.0.0/10"` 或对端 tailnet 地址 |
| `generic` | 配置里写的 host:port | 看监听 | 按实际写 |

加一种新通道：在 `scripts/bridge.py` 里照 `UUChannel` 写一个类，实现 `online()`（通道在不在）和需要时的 `loopback_only()`，登记进 `CHANNELS`。
