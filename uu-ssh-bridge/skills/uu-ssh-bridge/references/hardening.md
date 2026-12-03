# 对端加固（可选，只给主人参考）

`bridge check <机器> --target-audit` 会只读查出下面三类历史隐患。**这些都是改对端系统设置，要主人自己决定、自己做或明确授权后再做**；AI 只报告，不主动改。

## 先知道一件事：macOS 的 sshd 改不了监听范围

macOS 的 sshd 不是常驻进程，由 launchd 按 `/System/Library/LaunchDaemons/ssh.plist` 托管监听（`SockServiceName = ssh`，即所有网卡的 22 端口），有连接进来才拉起 sshd。所以在 `sshd_config` 里写 `ListenAddress 127.0.0.1` **不起作用**；那个 plist 在只读的系统卷上，也改不了。要让 22 端口只对本机开放，只能在防火墙层挡（见下面第 2 项）。

经 UU 或 frp 通道进来的连接，到了对端是从回环地址连 22 的（这也是 `from="127.0.0.1,::1"` 能生效的原因），所以挡掉非回环网卡上的 22 端口**不影响通道**。

## 1　关掉密码登录（推荐，影响最小）

隐患：同一网段的人能对 22 端口猜密码。

```bash
# 在对端执行（需要管理员密码）。文件名以 0 开头，保证排在 macOS 自带的 100-macos.conf 之前（sshd 取第一次出现的值）
sudo tee /etc/ssh/sshd_config.d/010-no-password.conf >/dev/null <<'CONF'
PasswordAuthentication no
KbdInteractiveAuthentication no
CONF
sudo sshd -t && echo 配置语法通过
```

sshd 每次连接现拉起，下一次连接就生效，不用重启。撤回：删掉这个文件。
做之前确认你所有要登这台机器的方式都已改用钥匙。

## 2　挡掉非回环网卡上的 22 端口（防火墙层）

隐患：22 端口在所有网卡上监听，同网段可以直连。

思路：用 pf 加一个锚点，只放行回环上的 22，其余网卡上的 22 入站一律丢弃。

```
# /etc/pf.anchors/bridge-ssh
pass in quick on lo0 proto tcp to port 22
block drop in quick proto tcp to port 22
```

然后在 `/etc/pf.conf` 里登记这个锚点并启用 pf。注意：

- 这属于改防火墙，影响面比第 1 项大；macOS 大版本升级可能重置 `/etc/pf.conf`，要复查。
- pf 默认不开机启用，需要另配一个 launchd 任务在开机时 `pfctl -E -f /etc/pf.conf`。
- 本条没有在维护者的机器上实测，照做前先在不重要的机器上试，确认通道仍通（`bridge check`）。

## 3　旧钥匙补上来源限定

隐患：`authorized_keys` 里有不带 `from=` 的旧钥匙，私钥一旦泄露，任何地方都能登。

逐行处理（先备份 `cp ~/.ssh/authorized_keys ~/.ssh/authorized_keys.bak-$(date +%Y%m%d)`）：

- 还在用、只经通道用 → 行首加 `from="127.0.0.1,::1" `；
- 还在用、要从固定地址直连 → 行首加 `from="<那台机器的地址>" `；
- 说不清来历、没人在用 → 删掉这一行（备份里还在）。
