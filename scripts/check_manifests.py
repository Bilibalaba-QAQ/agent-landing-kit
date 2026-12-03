#!/usr/bin/env python3
"""插件仓自检（CI 与本地共用，只用标准库）。

  python3 scripts/check_manifests.py consistency      两套清单（Claude Code 与 Codex）逐项比对
  python3 scripts/check_manifests.py bump --base REV  REV 之后插件目录有改动、版本号却没变 ＝ 报红
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def consistency() -> list:
    err = []
    cc = load(ROOT / ".claude-plugin/marketplace.json")
    cx = load(ROOT / ".agents/plugins/marketplace.json")
    if cc["name"] != cx["name"]:
        err.append(f"市场名不一致：{cc['name']} ≠ {cx['name']}")
    a = [e["name"] for e in cc["plugins"]]
    b = [e["name"] for e in cx["plugins"]]
    if a != b:
        err.append(f"两套清单的插件列表或顺序不一致：\n  Claude Code {a}\n  Codex       {b}")
    dirs = sorted(p.parent.parent.name for p in ROOT.glob("*/.claude-plugin/plugin.json"))
    if sorted(a) != dirs:
        err.append(f"清单与目录对不上：清单 {sorted(a)}，有 plugin.json 的目录 {dirs}")
    cx_by = {e["name"]: e for e in cx["plugins"]}
    for e in cc["plugins"]:
        n = e["name"]
        if e.get("source") != f"./{n}":
            err.append(f"{n}：Claude Code source 应为 ./{n}，实为 {e.get('source')}")
        x = cx_by.get(n)
        if x:
            if x.get("source") != {"source": "local", "path": f"./{n}"}:
                err.append(f"{n}：Codex source 应为 local ./{n}")
            pol = x.get("policy", {})
            for k in ("installation", "authentication"):
                if not pol.get(k):
                    err.append(f"{n}：Codex 清单缺 policy.{k}")
            if not x.get("category"):
                err.append(f"{n}：Codex 清单缺 category")
        pc, px = ROOT / n / ".claude-plugin/plugin.json", ROOT / n / ".codex-plugin/plugin.json"
        if not pc.exists() or not px.exists():
            err.append(f"{n}：缺 {'.claude-plugin' if not pc.exists() else '.codex-plugin'}/plugin.json")
            continue
        jc, jx = load(pc), load(px)
        for k in ("name", "version", "description"):
            if jc.get(k) != jx.get(k):
                err.append(f"{n}：两份 plugin.json 的 {k} 不一致（{jc.get(k)} ≠ {jx.get(k)}）")
        if jc.get("name") != n:
            err.append(f"{n}：plugin.json name 是 {jc.get('name')}")
        if not jc.get("version"):
            err.append(f"{n}：plugin.json 缺 version")
        dn = e.get("displayName") or jc.get("displayName")
        if dn and (jx.get("interface") or {}).get("displayName") != dn:
            err.append(f"{n}：Codex interface.displayName 应为 {dn}")
    return err


def git(*args) -> str:
    return subprocess.run(["git", "-C", str(ROOT), "-c", "core.quotepath=off", *args],
                          capture_output=True, text=True, check=True).stdout


def bump(base: str) -> list:
    err = []
    changed = {l.split("/", 1)[0] for l in git("diff", "--name-only", f"{base}..HEAD").splitlines() if "/" in l}
    for n in sorted(changed):
        pj = f"{n}/.claude-plugin/plugin.json"
        if not (ROOT / pj).exists():
            continue
        try:
            old = json.loads(git("show", f"{base}:{pj}")).get("version")
        except subprocess.CalledProcessError:
            continue                      # 新插件，没有旧版本可比
        new = load(ROOT / pj).get("version")
        print(f"  {n}：{old} → {new}")
        if old == new:
            err.append(f"{n}：目录有改动，版本号仍是 {new}——用户端按版本号判断要不要更新，不升就收不到")
    return err


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("consistency")
    b = sub.add_parser("bump"); b.add_argument("--base", required=True)
    a = ap.parse_args()
    err = consistency() if a.cmd == "consistency" else bump(a.base)
    for e in err:
        print(f"✗ {e}")
    print("✓ 通过" if not err else f"✗ {len(err)} 处")
    sys.exit(1 if err else 0)


if __name__ == "__main__":
    main()
