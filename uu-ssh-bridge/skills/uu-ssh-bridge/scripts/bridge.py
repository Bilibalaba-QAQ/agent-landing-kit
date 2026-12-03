#!/usr/bin/env python3
"""bridge — 远程直连桥（uu-ssh-bridge）的日常工具。

经一条加密通道（默认 UU 远程的端口映射）用 SSH 在另一台机器上跑命令、传文件、自检边界。
只用 Python 标准库与系统自带的 ssh / scp / ssh-keygen / lsof。

  bridge setup <机器> --user <对端账号> [--port 22022] [--lan-addr <对端局域网IP>] [--channel uu]
  bridge run   <机器> '<命令>' [--timeout 120] [--login] [--inline 8000]
  bridge run   <机器> - < 脚本.sh          # 从标准输入读多行脚本
  bridge gui   <机器> '<命令>' [--timeout 120]  # 投进对端图形登录会话跑（拿得到钥匙串）
  bridge push  <机器> <本地路径> <远端路径>
  bridge pull  <机器> <远端路径> <本地路径>
  bridge check [机器] [--target-audit]
  bridge list
  bridge log   [-n 20]
  bridge shim                                # 在 ~/.local/bin 放一个 bridge 快捷入口

个人信息（机器名、账号、端口、IP、钥匙路径）只存本机 ~/.config/uu-ssh-bridge/config.json。
审计日志：~/.local/state/uu-ssh-bridge/audit.jsonl；长输出落盘：~/.local/state/uu-ssh-bridge/out/。
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shlex
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

HOME = Path.home()
CONFIG_PATH = Path(os.environ.get("BRIDGE_CONFIG", HOME / ".config/uu-ssh-bridge/config.json"))
STATE_DIR = Path(os.environ.get("BRIDGE_STATE", HOME / ".local/state/uu-ssh-bridge"))
AUDIT = STATE_DIR / "audit.jsonl"
OUT_DIR = STATE_DIR / "out"
SSH_CONFIG = HOME / ".ssh/config"
MARK_BEGIN = "# >>> uu-ssh-bridge {name} >>>"
MARK_END = "# <<< uu-ssh-bridge {name} <<<"
DEFAULT_TIMEOUT = 120
DEFAULT_INLINE = 8000  # 字节；超过就落盘，只回头尾


# ---------------------------------------------------------------- 配置

def load_config() -> dict:
    if CONFIG_PATH.exists():
        return json.loads(CONFIG_PATH.read_text())
    return {"machines": {}}


def save_config(cfg: dict) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=1) + "\n")
    os.chmod(tmp, 0o600)
    tmp.replace(CONFIG_PATH)


def machine(name: str) -> dict:
    cfg = load_config()
    m = cfg.get("machines", {}).get(name)
    if not m:
        known = "、".join(cfg.get("machines", {})) or "（还没有）"
        die(f"没有叫「{name}」的机器。已配置：{known}。先跑 bridge setup {name} --user <对端账号>。", 2)
    m = dict(m)
    m["name"] = name
    return m


def die(msg: str, code: int = 1) -> None:
    print(f"bridge: {msg}", file=sys.stderr)
    sys.exit(code)


# ---------------------------------------------------------------- 通道（可替换）
# 每种通道回答三件事：SSH 连到哪（host/port）、通道在不在、映射口是不是只对本机开放。

class Channel:
    kind = "generic"

    def __init__(self, m: dict):
        self.m = m

    @property
    def host(self) -> str:
        return self.m.get("host", "127.0.0.1")

    @property
    def port(self) -> int:
        return int(self.m.get("port", 22))

    def online(self) -> tuple[bool, str]:
        return True, "通用通道不查进程"

    def listeners(self) -> list[str]:
        """本机在该端口上的监听地址；查不到返回空表。"""
        if not shutil.which("lsof"):
            return []
        r = subprocess.run(["lsof", "-nP", f"-iTCP:{self.port}", "-sTCP:LISTEN"],
                           capture_output=True, text=True)
        addrs = []
        for line in r.stdout.splitlines()[1:]:
            mm = re.search(r"TCP (\S+):\d+ \(LISTEN\)", line)
            if mm:
                addrs.append(f"{line.split()[0]}@{mm.group(1)}")
        return addrs

    def loopback_only(self) -> tuple[bool | None, str]:
        addrs = self.listeners()
        if not addrs:
            return None, "查不到监听（lsof 无结果）"
        bad = [a for a in addrs if a.split("@", 1)[1] not in ("127.0.0.1", "[::1]", "localhost")]
        if bad:
            return False, "映射口对外开放：" + "、".join(bad)
        return True, "只监听 " + "、".join(addrs)


class UUChannel(Channel):
    kind = "uu"
    process = "UURemote"

    def online(self) -> tuple[bool, str]:
        r = subprocess.run(["pgrep", "-x", self.m.get("process", self.process)],
                           capture_output=True, text=True)
        if r.returncode == 0:
            return True, f"{self.m.get('process', self.process)} 在跑（pid {r.stdout.split()[0]}）"
        return False, f"{self.m.get('process', self.process)} 没在跑：打开 UU 远程并登录"


class TailscaleChannel(Channel):
    """预留：Tailscale。host 写对端的 100.x 地址或 MagicDNS 名，port 22。"""
    kind = "tailscale"

    def online(self) -> tuple[bool, str]:
        exe = shutil.which("tailscale") or "/Applications/Tailscale.app/Contents/MacOS/Tailscale"
        if not Path(exe).exists():
            return False, "没装 tailscale"
        r = subprocess.run([exe, "status"], capture_output=True, text=True)
        return r.returncode == 0, (r.stdout.strip().splitlines() or [r.stderr.strip()])[0]

    def loopback_only(self) -> tuple[bool | None, str]:
        return None, "Tailscale 不走本机映射口，此项不适用（由 tailnet ACL 管）"


class FrpChannel(Channel):
    """预留：frp 的 stcp/xtcp 访问端（visitor）同样在本机开一个口，检查方式与 UU 相同。"""
    kind = "frp"

    def online(self) -> tuple[bool, str]:
        r = subprocess.run(["pgrep", "-x", "frpc"], capture_output=True, text=True)
        return r.returncode == 0, "frpc 在跑" if r.returncode == 0 else "frpc 没在跑"


CHANNELS = {c.kind: c for c in (Channel, UUChannel, TailscaleChannel, FrpChannel)}


def channel_of(m: dict) -> Channel:
    return CHANNELS.get(m.get("channel", "uu"), Channel)(m)


# ---------------------------------------------------------------- 审计

def audit(entry: dict) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    entry = {"ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"), **entry}
    with AUDIT.open("a") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


# ---------------------------------------------------------------- ssh 基础

def ssh_base(m: dict, timeout: int | None = None) -> list[str]:
    opts = ["-o", "BatchMode=yes", "-o", f"ConnectTimeout={m.get('connect_timeout', 10)}",
            "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=2"]
    return ["ssh", *opts, m.get("ssh_alias") or m["name"]]


def scp_base(m: dict) -> list[str]:
    return ["scp", "-q", "-p", "-r", "-o", "BatchMode=yes",
            "-o", f"ConnectTimeout={m.get('connect_timeout', 10)}"]


def remote(m: dict, path: str) -> str:
    return f"{m.get('ssh_alias') or m['name']}:{path}"


# ---------------------------------------------------------------- run

def _emit(m: dict, op: str, script: str, out: bytes, err: bytes, code: int, timed_out: bool,
          dur: float, inline: int, save: bool, extra: dict | None = None) -> int:
    """把结果交回调用方：短的原样回，长的落盘只回头尾；记审计。"""
    total = len(out) + len(err)
    saved = None
    if total > inline or save:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        saved = OUT_DIR / f"{stamp}-{m['name']}-{op}-{os.getpid()}.log"
        with saved.open("wb") as f:
            f.write(out)
            if err:
                f.write(b"\n----- stderr -----\n" + err)

    if saved and total > inline:
        lines = out.decode(errors="replace").splitlines()
        head, tail = lines[:40], lines[-40:] if len(lines) > 80 else []
        sys.stdout.write("\n".join(head) + "\n")
        if tail:
            sys.stdout.write(f"… 中间省略 {len(lines) - 80} 行 …\n" + "\n".join(tail) + "\n")
        e_lines = err.decode(errors="replace").splitlines()
        if e_lines:
            sys.stderr.write("\n".join(e_lines[-20:]) + "\n")
        print(f"[bridge] 输出 {total} 字节、{len(lines)} 行，超过 {inline}，全文已落盘：{saved}", file=sys.stderr)
    else:
        sys.stdout.buffer.write(out)
        sys.stderr.buffer.write(err)
        if saved:
            print(f"[bridge] 全文已落盘：{saved}", file=sys.stderr)

    sys.stdout.flush()
    sys.stderr.flush()
    if code == 255 and not timed_out:
        print("[bridge] 退出码 255 多半是连接层问题（通道断、钥匙不认），不是命令本身失败。跑 bridge check "
              f"{m['name']} 看哪一环断了。", file=sys.stderr)
    print(f"[bridge] 退出码 {code}，用时 {dur}s", file=sys.stderr)
    audit({"op": op, "machine": m["name"], "cmd": script if len(script) < 2000 else script[:2000] + "…",
           "exit": code, "secs": dur, "bytes": total, "timeout": timed_out,
           "saved": str(saved) if saved else None, **(extra or {})})
    return code


def _read_script(a) -> str:
    script = sys.stdin.read() if a.command == "-" else a.command
    if not script.strip():
        die("命令是空的", 2)
    return script


def cmd_run(a) -> int:
    m = machine(a.machine)
    script = _read_script(a)
    if a.login:
        remote_cmd = f"exec zsh -lc {shlex.quote(script)}"
    elif a.command == "-":
        remote_cmd = "exec bash -s"
    else:
        remote_cmd = script
    argv = ssh_base(m) + [remote_cmd]
    t0 = time.monotonic()
    try:
        r = subprocess.run(argv, input=(script.encode() if a.command == "-" and not a.login else None),
                           capture_output=True, timeout=a.timeout)
        out, err, code = r.stdout, r.stderr, r.returncode
        timed_out = False
    except subprocess.TimeoutExpired as e:
        out, err, code, timed_out = e.stdout or b"", (e.stderr or b"") + f"\n[bridge] 超时 {a.timeout}s，已断开\n".encode(), 124, True
    return _emit(m, "run", script, out, err, code, timed_out, round(time.monotonic() - t0, 3), a.inline, a.save)


# ---------------------------------------------------------------- gui（投进对端图形登录会话跑）
# SSH 会话拿不到对端桌面会话的钥匙串（Claude 登录态、git 凭据、浏览器登录态都存在那里）。
# 做法：经 SSH 在对端 /tmp 下建临时目录，写一个一次性 LaunchAgent（RunAtLoad），
# launchctl bootstrap 进 gui/<uid> 域跑；命令跑完把退出码写进输出文件末行；
# 等它结束、回原文，最后 bootout 并删掉临时目录。Label 带随机后缀，并发不撞。

GUI_EXIT = b"__BRIDGE_EXIT__="
GUI_DRIVER = r"""
set -u
B64=__B64__
TMO=__TMO__
U=$(id -u)
D=$(mktemp -d /tmp/bridge-gui.XXXXXXXX) || { echo "[bridge-gui] 建临时目录失败" >&2; exit 126; }
L="bridge.gui.${D##*.}.$RANDOM$RANDOM"
cleanup() { launchctl bootout "gui/$U/$L" >/dev/null 2>&1; rm -rf "$D"; }
trap cleanup EXIT
trap 'exit 130' HUP INT TERM
printf '%s' "$B64" | base64 -D > "$D/cmd.sh" 2>/dev/null || printf '%s' "$B64" | base64 -d > "$D/cmd.sh"
cat > "$D/run.sh" <<EOF
#!/bin/zsh
/bin/zsh -l "$D/cmd.sh" > "$D/out" 2> "$D/err" < /dev/null
rc=\$?
printf '\n__BRIDGE_EXIT__=%d\n' \$rc >> "$D/out"
: > "$D/done"
EOF
cat > "$D/job.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
 <key>Label</key><string>$L</string>
 <key>ProgramArguments</key><array><string>/bin/zsh</string><string>$D/run.sh</string></array>
 <key>RunAtLoad</key><true/>
 <key>WorkingDirectory</key><string>$HOME</string>
 <key>StandardOutPath</key><string>$D/launchd.log</string>
 <key>StandardErrorPath</key><string>$D/launchd.log</string>
</dict></plist>
EOF
if ! launchctl bootstrap "gui/$U" "$D/job.plist" 2>"$D/boot.err"; then
  echo "[bridge-gui] launchctl bootstrap gui/$U 失败（对端没有已登录的桌面会话？）：$(cat "$D/boot.err")" >&2
  exit 125
fi
end=$(( $(date +%s) + TMO ))
while [ ! -f "$D/done" ]; do
  if [ "$(date +%s)" -gt "$end" ]; then
    cat "$D/out" 2>/dev/null; cat "$D/err" >&2 2>/dev/null
    echo "[bridge-gui] 超时 ${TMO}s，已 bootout" >&2
    exit 124
  fi
  sleep 0.2
done
cat "$D/out"; cat "$D/err" >&2
exit 0
"""


def cmd_gui(a) -> int:
    m = machine(a.machine)
    script = _read_script(a)
    import base64
    driver = (GUI_DRIVER.replace("__B64__", base64.b64encode(script.encode()).decode())
              .replace("__TMO__", str(int(a.timeout))))
    t0 = time.monotonic()
    try:
        r = subprocess.run(ssh_base(m) + ["exec bash -s"], input=driver.encode(),
                           capture_output=True, timeout=a.timeout + 30)
        out, err, code = r.stdout, r.stderr, r.returncode
        timed_out = code == 124
    except subprocess.TimeoutExpired as e:
        out, err, code, timed_out = e.stdout or b"", (e.stderr or b"") + f"\n[bridge] 超时 {a.timeout}s，SSH 已断开（对端清理靠 trap）\n".encode(), 124, True
    # 命令跑完：退出码在输出末行，剥掉标记、取真实退出码
    k = out.rfind(b"\n" + GUI_EXIT)
    if code == 0 and k >= 0:
        tail = out[k + 1 + len(GUI_EXIT):].strip()
        out = out[:k]
        try:
            code = int(tail)
        except ValueError:
            code = 126
    elif code == 0:
        err += "[bridge] gui: 没读到退出码标记\n".encode()
        code = 126
    return _emit(m, "gui", script, out, err, code, timed_out, round(time.monotonic() - t0, 3),
                 a.inline, a.save)


# ---------------------------------------------------------------- push / pull

def _copy(a, direction: str) -> int:
    m = machine(a.machine)
    if direction == "push":
        src, dst = a.src, remote(m, a.dst)
    else:
        src, dst = remote(m, a.src), a.dst
    t0 = time.monotonic()
    try:
        r = subprocess.run(scp_base(m) + [src, dst], capture_output=True, text=True, timeout=a.timeout)
        code, err = r.returncode, r.stderr
    except subprocess.TimeoutExpired:
        code, err = 124, f"超时 {a.timeout}s"
    dur = round(time.monotonic() - t0, 3)
    if err:
        sys.stderr.write(err)
    print(f"[bridge] {direction} {'成功' if code == 0 else '失败'}：{src} → {dst}（退出码 {code}，{dur}s）",
          file=sys.stderr)
    audit({"op": direction, "machine": m["name"], "src": src, "dst": dst, "exit": code, "secs": dur})
    return code


# ---------------------------------------------------------------- check

PASS, FAIL, SKIP, WARN = "通过", "不通过", "跳过", "提醒"


def banner(host: str, port: int, timeout: float = 3.0) -> str | None:
    try:
        with socket.create_connection((host, port), timeout=timeout) as s:
            s.settimeout(timeout)
            return s.recv(64).decode(errors="replace").strip()
    except OSError:
        return None


def local_lan_addrs() -> list[str]:
    r = subprocess.run(["ifconfig"], capture_output=True, text=True)
    return [x for x in re.findall(r"inet (\d+\.\d+\.\d+\.\d+)", r.stdout) if not x.startswith("127.")]


def check_machine(m: dict, target_audit: bool) -> list[tuple[str, str, str]]:
    ch = channel_of(m)
    res: list[tuple[str, str, str]] = []

    ok, why = ch.online()
    res.append(("通道在线", PASS if ok else FAIL, why))

    b = banner(ch.host, ch.port)
    res.append(("映射存活", PASS if b and b.startswith("SSH-") else FAIL,
                f"{ch.host}:{ch.port} 回 {b!r}" if b else f"{ch.host}:{ch.port} 连不上"))

    t0 = time.monotonic()
    r = subprocess.run(ssh_base(m) + ["echo bridge-ok; hostname"], capture_output=True, text=True, timeout=30)
    dur = round(time.monotonic() - t0, 2)
    good = r.returncode == 0 and r.stdout.startswith("bridge-ok")
    res.append(("钥匙可用", PASS if good else FAIL,
                f"登上 {r.stdout.split()[-1]}，{dur}s" if good else (r.stderr.strip().splitlines() or ["无输出"])[-1]))

    # 边界一：映射口只对本机开放
    lo, why = ch.loopback_only()
    if lo is None:
        res.append(("边界一 映射口只对本机", SKIP, why))
    else:
        leaks = [ip for ip in local_lan_addrs() if banner(ip, ch.port, 1.5)]
        if leaks:
            lo, why = False, why + "；但从本机网卡地址 " + "、".join(leaks) + " 能连上"
        res.append(("边界一 映射口只对本机", PASS if lo else FAIL, why))

    # 边界二：绕开通道直连对端网卡，钥匙被拒
    lan = m.get("lan_addr")
    key = m.get("key")
    if not lan or not key:
        res.append(("边界二 绕开通道被拒", SKIP, "配置里没写 lan_addr 或 key"))
    else:
        rb = subprocess.run(["ssh", "-F", "/dev/null", "-i", os.path.expanduser(key), "-o", "IdentitiesOnly=yes",
                             "-o", "BatchMode=yes", "-o", "ConnectTimeout=5",
                             "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
                             "-o", "LogLevel=ERROR", "-p", str(m.get("lan_port", 22)),
                             f"{m['user']}@{lan}", "echo LEAK"], capture_output=True, text=True, timeout=20)
        if rb.returncode == 0 and "LEAK" in rb.stdout:
            res.append(("边界二 绕开通道被拒", FAIL, f"直连 {lan} 用专用钥匙登上了：对端授权行缺 from= 限定"))
        elif "Permission denied" in rb.stderr:
            res.append(("边界二 绕开通道被拒", PASS, f"直连 {lan} 被拒（Permission denied），from= 限定生效"))
        else:
            res.append(("边界二 绕开通道被拒", WARN,
                        f"直连 {lan} 不可达，没测到 from= 本身：{(rb.stderr.strip().splitlines() or ['无输出'])[-1]}"))

    # 边界三：钥匙本身收紧——本机私钥 600、对端授权行带 from=
    notes, ok3 = [], True
    if key:
        kp = Path(os.path.expanduser(key))
        if not kp.exists():
            ok3 = False
            notes.append(f"私钥 {kp} 不在")
        else:
            mode = oct(kp.stat().st_mode & 0o777)
            if mode != "0o600":
                ok3 = False
            notes.append(f"私钥权限 {mode[2:]}")
        pub = kp.with_suffix(kp.suffix + ".pub") if kp.suffix else Path(str(kp) + ".pub")
        if pub.exists() and good:
            body = pub.read_text().split()[1]
            ra = subprocess.run(ssh_base(m) + [f"grep -F {shlex.quote(body)} ~/.ssh/authorized_keys"],
                                capture_output=True, text=True, timeout=30)
            line = ra.stdout.strip()
            if not line:
                ok3 = False
                notes.append("对端授权行没找到")
            elif re.match(r'^from="[^"]+"', line):
                notes.append("对端授权行 " + line.split(" ", 1)[0])
            else:
                ok3 = False
                notes.append("对端授权行没有 from= 限定")
        elif not good:
            notes.append("钥匙不可用，没查对端授权行")
            ok3 = False
    else:
        ok3 = False
        notes.append("配置里没写 key")
    res.append(("边界三 钥匙本身收紧", PASS if ok3 else FAIL, "；".join(notes)))

    if target_audit and good:
        res.extend(audit_target(m))
    return res


def audit_target(m: dict) -> list[tuple[str, str, str]]:
    """只读查对端的历史隐患，只提醒、不改。"""
    script = r'''
cat /etc/ssh/sshd_config /etc/ssh/sshd_config.d/*.conf 2>/dev/null | grep -Ei '^\s*(PasswordAuthentication|KbdInteractiveAuthentication|ChallengeResponseAuthentication)\b' ;
echo ---;
netstat -anp tcp 2>/dev/null | awk '$4 ~ /\.22$/ && $6=="LISTEN"{print $4}' ;
echo ---;
grep -Ev '^\s*(#|$)' ~/.ssh/authorized_keys | grep -Ev '^from=' | awk '{print $NF}'
'''
    r = subprocess.run(ssh_base(m) + ["bash -s"], input=script, capture_output=True, text=True, timeout=30)
    parts = (r.stdout + "\n---\n---\n").split("---")
    pw, listen, loose = parts[0].strip(), parts[1].strip(), parts[2].strip()
    out = []
    pw_on = not re.search(r"PasswordAuthentication\s+no", pw, re.I)
    out.append(("对端 密码登录", WARN if pw_on else PASS,
                "未显式关闭（macOS 默认允许）" if pw_on else "已关闭"))
    wide = sorted({x for x in listen.split() if not x.startswith(("127.0.0.1", "::1"))})
    out.append(("对端 22 端口监听", WARN if wide else PASS,
                "在所有网卡上监听：" + "、".join(wide) + "（同网段可直连）" if wide else "只在回环上"))
    loose_keys = [x for x in loose.splitlines() if x]
    out.append(("对端 无来源限定的钥匙", WARN if loose_keys else PASS,
                "、".join(loose_keys) if loose_keys else "没有"))
    if any(s == WARN for _, s, _ in out):
        out.append(("加固怎么做", WARN, "见技能 references/hardening.md；改对端系统设置前先问机器主人"))
    return out


def cmd_check(a) -> int:
    cfg = load_config()
    names = [a.machine] if a.machine else list(cfg.get("machines", {}))
    if not names:
        print("还没有配置任何机器。先跑 bridge setup <机器> --user <对端账号>。")
        return 2
    worst = 0
    for n in names:
        m = machine(n)
        print(f"== {n}（通道 {m.get('channel', 'uu')}，{m.get('ssh_alias') or n}）")
        for item, status, why in check_machine(m, a.target_audit):
            mark = {"通过": "✓", "不通过": "✗", "跳过": "·", "提醒": "!"}[status]
            print(f"  {mark} {item}：{status}｜{why}")
            if status == FAIL:
                worst = 1
        audit({"op": "check", "machine": n, "exit": worst})
    return worst


# ---------------------------------------------------------------- setup

def ssh_block(name: str, alias: str, m: dict) -> str:
    return "\n".join([
        MARK_BEGIN.format(name=name),
        f"Host {alias}",
        f"    HostName {m['host']}",
        f"    Port {m['port']}",
        f"    User {m['user']}",
        f"    IdentityFile {m['key']}",
        "    IdentitiesOnly yes",
        "    BatchMode yes",
        "    ConnectTimeout 10",
        "    ServerAliveInterval 30",
        MARK_END.format(name=name),
    ]) + "\n"


def alias_exists(alias: str) -> bool:
    if not SSH_CONFIG.exists():
        return False
    return re.search(rf"^\s*Host\s+(.*\s)?{re.escape(alias)}(\s|$)", SSH_CONFIG.read_text(), re.M) is not None


def cmd_setup(a) -> int:
    cfg = load_config()
    name = a.machine
    old = cfg.setdefault("machines", {}).get(name, {})
    alias = a.alias or old.get("ssh_alias") or f"{name}-bridge"
    key = a.key or old.get("key") or f"~/.ssh/bridge_{name}"
    m = {
        "channel": a.channel or old.get("channel", "uu"),
        "host": a.host or old.get("host", "127.0.0.1"),
        "port": a.port or old.get("port", 22022),
        "user": a.user or old.get("user"),
        "key": key,
        "ssh_alias": alias,
        "lan_addr": a.lan_addr or old.get("lan_addr"),
    }
    if not m["user"]:
        die("要给 --user <对端账号>（对端终端里跑 whoami 看）", 2)
    if m["channel"] == "tailscale" and not a.host:
        die("Tailscale 通道要给 --host <对端 100.x 地址或 MagicDNS 名> --port 22", 2)

    steps = []
    # 1 钥匙
    kp = Path(os.path.expanduser(key))
    if kp.exists():
        steps.append(f"钥匙已在：{kp}（沿用）")
    else:
        kp.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        comment = f"uu-ssh-bridge:{socket.gethostname().split('.')[0]}->{name}"
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", comment, "-f", str(kp)], check=True)
        steps.append(f"生成钥匙：{kp}（ed25519，无口令，600）")
    os.chmod(kp, 0o600)
    pub = Path(str(kp) + ".pub").read_text().strip()

    # 2 ssh 别名
    if alias_exists(alias):
        steps.append(f"~/.ssh/config 已有 Host {alias}（沿用，不改）")
    else:
        SSH_CONFIG.parent.mkdir(mode=0o700, exist_ok=True)
        with SSH_CONFIG.open("a") as f:
            f.write("\n" + ssh_block(name, alias, m))
        os.chmod(SSH_CONFIG, 0o600)
        steps.append(f"写入 ~/.ssh/config：Host {alias} → {m['host']}:{m['port']}")

    # 3 配置
    cfg["machines"][name] = {k: v for k, v in m.items() if v is not None}
    save_config(cfg)
    steps.append(f"写入配置：{CONFIG_PATH}")

    src = "127.0.0.1,::1" if m["channel"] in ("uu", "frp") else (a.from_addr or "100.64.0.0/10")
    line = f'from="{src}" {pub}'
    install = (
        "mkdir -p ~/.ssh && chmod 700 ~/.ssh && touch ~/.ssh/authorized_keys && "
        "cp ~/.ssh/authorized_keys ~/.ssh/authorized_keys.bak-$(date +%Y%m%d%H%M%S) && "
        f"{{ grep -qF {shlex.quote(pub.split()[1])} ~/.ssh/authorized_keys || "
        f"echo {shlex.quote(line)} >> ~/.ssh/authorized_keys; }} && chmod 600 ~/.ssh/authorized_keys && "
        "echo bridge-key-installed"
    )
    print("\n".join("· " + s for s in steps))
    print("\n—— 还差两件事要在对端（被控机器）上做 ——")
    print("① 对端打开「系统设置 › 通用 › 共享 › 远程登录」，允许访问的用户里有 "
          f"{m['user']}。（已开就跳过）")
    print("② 在对端终端里粘贴下面这一行，装钥匙（带来源限定，先备份原文件，重复粘贴不叠加）：\n")
    print(install)
    if m["channel"] == "uu":
        print("\n—— UU 端口映射（本机这边建，逐步指引见技能 references/setup.md）——")
        print(f"UU 远程 › 选中对端设备 › 端口映射 › 添加：本地端口 {m['port']}，目标地址 127.0.0.1，目标端口 22。")
    print(f"\n都好了跑：bridge check {name}")
    audit({"op": "setup", "machine": name, "channel": m["channel"], "alias": alias})
    return 0


def cmd_list(a) -> int:
    cfg = load_config()
    for n, m in cfg.get("machines", {}).items():
        print(f"{n}\t通道 {m.get('channel', 'uu')}\t{m.get('ssh_alias')}\t{m.get('host')}:{m.get('port')}")
    return 0


def cmd_log(a) -> int:
    if AUDIT.exists():
        for line in AUDIT.read_text().splitlines()[-a.n:]:
            print(line)
    return 0


VERSION_DIR = r"[0-9]+(\.[0-9]+)+([-+][0-9A-Za-z.]+)?"   # 0.2.1、1.0.0-rc1；不认 latest、提交号这类目录


def shim_text(me: Path) -> str:
    """快捷入口的内容。插件装在带版本号的目录里（如 Claude Code 的 .../uu-ssh-bridge/0.2.1/skills/...），
    升级后旧目录会被清掉；所以不写死本文件路径，而是每次运行时在版本目录的上一层里挑最高版本，
    挑不到（不是按版本分目录装的，比如直接克隆仓库）才退回写入时的路径。"""
    parts = me.parts
    i = next((k for k in range(len(parts) - 1, 0, -1)
              if parts[k] == "skills" and k >= 2 and re.fullmatch(VERSION_DIR, parts[k - 1])), None)
    if i is None:
        return f'#!/bin/sh\nexec python3 "{me}" "$@"\n'
    base, rel = Path(*parts[:i - 1]), Path(*parts[i:])
    return ("#!/bin/sh\n# bridge shim 生成：每次取已装的最高版本，插件升级后不用重跑\n"
            f'base="{base}"; rel="{rel}"\n'
            'v=$(for d in "$base"/*/; do n=$(basename "$d"); '
            f"echo \"$n\" | grep -Eq '^{VERSION_DIR}$' && [ -f \"$d$rel\" ] && echo \"$n\"; "
            'done | sort -V | tail -n 1)\n'
            f'if [ -n "$v" ]; then p="$base/$v/$rel"; else p="{me}"; fi\n'
            'exec python3 "$p" "$@"\n')


def cmd_shim(a) -> int:
    bindir = HOME / ".local/bin"
    bindir.mkdir(parents=True, exist_ok=True)
    shim = bindir / "bridge"
    me = Path(__file__).resolve()
    shim.write_text(shim_text(me))
    os.chmod(shim, 0o755)
    print(f"已写 {shim}（运行时取已装的最高版本；当前 {me}）。")
    return 0


# ---------------------------------------------------------------- 入口

def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="bridge", description="远程直连桥：经加密通道用 SSH 在另一台机器上干活")
    sub = p.add_subparsers(dest="op", required=True)

    s = sub.add_parser("setup", help="一次性搭建：钥匙、ssh 别名、配置，并给出对端要粘的一行")
    s.add_argument("machine")
    s.add_argument("--user")
    s.add_argument("--channel", choices=sorted(CHANNELS))
    s.add_argument("--host")
    s.add_argument("--port", type=int)
    s.add_argument("--alias", help="ssh 别名；已有同名 Host 就沿用不改")
    s.add_argument("--key", help="钥匙路径，默认 ~/.ssh/bridge_<机器>")
    s.add_argument("--lan-addr", help="对端局域网地址，只用来测『绕开通道被拒』")
    s.add_argument("--from-addr", help="非本机映射类通道的来源限定（如 Tailscale 网段）")
    s.set_defaults(fn=cmd_setup)

    s = sub.add_parser("run", help="在对端跑命令；'-' 表示从标准输入读脚本")
    s.add_argument("machine")
    s.add_argument("command")
    s.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    s.add_argument("--inline", type=int, default=DEFAULT_INLINE, help="超过这么多字节就落盘")
    s.add_argument("--save", action="store_true", help="不管多长都落盘一份")
    s.add_argument("--login", action="store_true", help="用对端登录 shell 跑（带上 ~/.zprofile 里的 PATH）")
    s.set_defaults(fn=cmd_run)

    s = sub.add_parser("gui", help="把命令投进对端图形登录会话跑（拿得到钥匙串：Claude、git、浏览器登录态）")
    s.add_argument("machine")
    s.add_argument("command")
    s.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    s.add_argument("--inline", type=int, default=DEFAULT_INLINE, help="超过这么多字节就落盘")
    s.add_argument("--save", action="store_true", help="不管多长都落盘一份")
    s.set_defaults(fn=cmd_gui)

    for op in ("push", "pull"):
        s = sub.add_parser(op, help="传文件（目录自动递归）")
        s.add_argument("machine")
        s.add_argument("src")
        s.add_argument("dst")
        s.add_argument("--timeout", type=int, default=600)
        s.set_defaults(fn=lambda a, op=op: _copy(a, op))

    s = sub.add_parser("check", help="通道、映射、钥匙、三条边界")
    s.add_argument("machine", nargs="?")
    s.add_argument("--target-audit", action="store_true", help="另外只读查对端的历史隐患（只提醒）")
    s.set_defaults(fn=cmd_check)

    sub.add_parser("list", help="列出已配置的机器").set_defaults(fn=cmd_list)
    s = sub.add_parser("log", help="看审计日志")
    s.add_argument("-n", type=int, default=20)
    s.set_defaults(fn=cmd_log)
    sub.add_parser("shim", help="在 ~/.local/bin 放 bridge 快捷入口").set_defaults(fn=cmd_shim)

    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
