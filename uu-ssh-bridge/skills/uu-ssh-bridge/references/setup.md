# 一次性搭建

约定：**本机**＝AI 所在、要发命令的机器；**对端**＝被控的机器。下面以通道 `uu`、机器名 `mini` 为例，换成你自己的名字。

## 前提

| 项 | 说明 |
|---|---|
| UU 远程 | 两台机器都装 UU 远程并登录同一账号，对端设备在本机的设备列表里显示「已连接」 |
| **UU 端口映射需要会员** | 端口映射是 UU 远程的会员功能（截至 2026-12，按月卡开通即可用），免费版没有这个入口 |
| 对端开远程登录 | 对端「系统设置 › 通用 › 共享 › 远程登录」打开，允许访问的用户里有你要登的账号 |
| 本机 | macOS 或 Linux，有 `python3`、`ssh`、`ssh-keygen`、`scp`、`lsof` |

## 第一步　本机：生成钥匙、写别名和配置

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/skills/uu-ssh-bridge/scripts/bridge.py" setup mini --user <对端账号> --lan-addr <对端局域网IP>
```

- `--user`：对端终端里跑 `whoami` 看到的那个名字。
- `--lan-addr`：可选，只用来做「绕开通道被拒」的自检（对端「系统设置 › 网络」里看 IP）。
- 默认本地端口 22022、钥匙 `~/.ssh/bridge_mini`、ssh 别名 `mini-bridge`；要换就加 `--port`／`--key`／`--alias`。已有同名别名或钥匙会沿用，不覆盖。

它会：生成一把无口令的 ed25519 专用钥匙（权限 600）；在 `~/.ssh/config` 末尾追加一个带标记的 `Host` 块；把机器信息写进 `~/.config/uu-ssh-bridge/config.json`（600）；最后打印**对端要粘的一行**。

## 第二步　对端：装钥匙

把上一步打印的那一行整行粘进对端终端回车，看到 `bridge-key-installed` 即可。它会：

1. 备份 `~/.ssh/authorized_keys` 为 `authorized_keys.bak-<时间>`；
2. 追加一行 `from="127.0.0.1,::1" ssh-ed25519 …`——**这把钥匙只认从对端本机回环进来的连接**，也就是只能经通道用，在局域网里直接拿它连对端会被拒；
3. 重复粘贴不会叠加。

对端在手边不方便？用 UU 远程的「终端远控」窗口粘。

## 第三步　本机：在 UU 里建端口映射

UU 没有命令行，这一步在界面里点（有电脑操作能力的客户端可在主人同意后代点）：

1. 打开 UU 远程，在设备列表里选中对端设备，打开它的「端口映射」窗口；
2. 窗口里是「映射列表」，右上角点「添加」；
3. 按下表填，名称随意（如 `mini-ssh`）：

| 列 | 填 |
|---|---|
| 名称 | `mini-ssh` |
| 本地端口 | `22022`（和 setup 的 `--port` 一致） |
| 目标地址 | `127.0.0.1`（指对端自己） |
| 目标端口 | `22` |

4. 保存后这一行的「映射状态」显示「成功」、「操作」列的开关是开的，就好了。

UU 只在本机 `127.0.0.1:22022` 上监听，局域网里别的机器连不到这个口（`bridge check` 的边界一会验）。

## 第四步　自检

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/skills/uu-ssh-bridge/scripts/bridge.py" check mini
python3 "${CLAUDE_PLUGIN_ROOT}/skills/uu-ssh-bridge/scripts/bridge.py" run mini 'hostname; uptime'
python3 "${CLAUDE_PLUGIN_ROOT}/skills/uu-ssh-bridge/scripts/bridge.py" shim     # 可选：之后直接敲 bridge
```

六项全「通过」才算搭好（边界二在对端不可达时记「提醒」，可接受）。

## 已经手工配过 ssh 别名？

把现有的登记进来即可，不会改动你的别名和钥匙：

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/skills/uu-ssh-bridge/scripts/bridge.py" setup mini --user <对端账号> --alias <现有别名> --key <现有钥匙路径> --port <本地端口>
```

## 换成别的通道

- **Tailscale**：两边装 Tailscale 并登进同一 tailnet。`setup mini --channel tailscale --host <对端 100.x 地址或 MagicDNS 名> --port 22 --from-addr 100.64.0.0/10 --user <对端账号>`。不用建端口映射；边界一不适用，访问范围由 tailnet ACL 管。
- **frp**（stcp/xtcp）：对端跑 frpc 暴露 22，本机跑 frpc visitor 在 `127.0.0.1:<端口>` 上开口。`setup mini --channel frp --port <visitor 端口> --user <对端账号>`，其余同 UU。
- **其他**：`--channel generic --host … --port …`，只做连通与钥匙检查。

## 撤掉

- 对端：删掉 `authorized_keys` 里那一行（或用备份还原）；不需要了就关掉「远程登录」。
- 本机：删 `~/.ssh/config` 里 `# >>> uu-ssh-bridge mini >>>` 到 `# <<< … <<<` 之间的块、删钥匙、删 `~/.config/uu-ssh-bridge/config.json` 里那台机器；UU 里关掉或删除那条映射。
