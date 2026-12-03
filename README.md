# agent-landing-kit

给 AI 助手的入职装备：一个插件市场，10 个插件。看 AI 资讯、查邮件、打开内网站点、读写 Confluence、先找轮子再造轮子、做 HTML 演示页、直连另一台机器干活，外加一套中后台页面的设计规范。

同一个仓库带两套插件清单，**Claude Code 与 Codex 都能装**。

## 插件一览

| 插件 | 版本 | 做什么 | 用之前要有 |
|---|---|---|---|
| `ai-briefing` | 0.2.0 | AI 资讯两件：`aihot` 即时查 AIHOT（aihot.news）的资讯、热点、日报；`ai-daily` 出一份纯文本 AI 日报（AIHOT 热点要闻＋GitHub 高星项目） | 无（公开只读接口，不要密钥） |
| `mail-reader` | 0.1.1 | 邮件只读检索：列账户、筛邮件、搜正文、读单封、存附件 | 路径一：macOS ＋ Foxmail 客户端；其余环境走路径二（IMAP 邮件 MCP，插件内有接入指南） |
| `conf-access` | 0.1.1 | 内网站点（Confluence、Wiki）打不开时，在 hosts 里写一个带标记的块，钉到可用 IP；有备份、可重复执行、可一键还原 | 域名与 IP 向你的网络管理员要；需要 sudo |
| `conf-writer` | 0.1.1 | Confluence 读写：按地址或关键词读回正文；把 markdown 写进指定位置（整页替换、追加、插到某标题下、新建页面），写入默认先预览 | 见下文「conf-writer」 |
| `skill-scout` | 0.2.3 | 新需求先找现成能力（skills 命令行、MCP 注册表、GitHub 清单），评估后给安装命令，找不到才自己做 | 无 |
| `slide-forge` | 0.1.1 | 深色终端风格的 HTML 动效演示页：单文件、离线可放，可内嵌终端录屏回放 | 无 |
| `uu-ssh-bridge` | 0.2.1 | 远程直连：经加密通道用 SSH 在另一台机器上跑命令、传文件，拿原文与真实退出码 | 见下文「uu-ssh-bridge」 |
| `interaction-pattern-growth-system-1202` | 1.0.3 | 交互范式_增长系统_1202：中后台页面怎么交互 | 无 |
| `visual-style-plain-ink-1202` | 1.0.2 | 视觉风格_素墨_1202：中后台页面长什么样 | 无 |
| `chart-image-ask-data-1203` | 1.0.1 | 出图范式_问数_1203：聊天里回答数据问题时怎么出图 | 依赖上面两件，Claude Code 里装它会一并装上 |

后三件在 Claude Code 的插件列表里显示中文名。

## 安装

### 让你的 AI 装（推荐）

把下面这段整段发给你的 AI：

> 请把 GitHub 公开仓 `Bilibalaba-QAQ/agent-landing-kit` 添加为插件市场，并安装我要的插件。先判断你跑在哪个客户端：
> - Claude Code：`claude plugin marketplace add Bilibalaba-QAQ/agent-landing-kit`，再逐个 `claude plugin install <插件名>@agent-landing-kit`
> - Codex：`codex plugin marketplace add Bilibalaba-QAQ/agent-landing-kit`，再逐个 `codex plugin add <插件名>@agent-landing-kit`
>
> 装完先用 ai-briefing 出一份今天的 AI 日报，验证装好了。conf-access、conf-writer 的写入、uu-ssh-bridge 的搭建先别做，等我给出需要的信息。

### Claude Code

```bash
claude plugin marketplace add Bilibalaba-QAQ/agent-landing-kit
claude plugin install ai-briefing@agent-landing-kit        # 换成你要的插件名，逐个装
```

也可以在 Claude Code 里输入 `/plugin`，在界面里挑。

### Codex

```bash
codex plugin marketplace add Bilibalaba-QAQ/agent-landing-kit
codex plugin add ai-briefing@agent-landing-kit             # 换成你要的插件名，逐个装
```

Codex 不认插件之间的依赖：装 `chart-image-ask-data-1203` 时，把 `interaction-pattern-growth-system-1202` 和 `visual-style-plain-ink-1202` 一起装上。

### 其他 AI 工具（Cursor、Gemini CLI 等）

用 skills 包管理器只装技能本体：

```bash
npx -y skills add Bilibalaba-QAQ/agent-landing-kit -s aihot ai-daily --full-depth -y
```

`-s` 后面写技能名，可以写多个；`-a` 指定目标工具（如 `-a cursor`），不写就装到当前检测到的工具。这条路只搬技能文件，带脚本的插件（`mail-reader`、`conf-writer`、`uu-ssh-bridge`）建议走上面两种装法。

## 更新

每个插件都写了版本号，插件有改动就升版本号；用户端按版本号判断要不要更新。

```bash
# Claude Code
claude plugin marketplace update agent-landing-kit
claude plugin update ai-briefing@agent-landing-kit

# Codex
codex plugin marketplace upgrade agent-landing-kit
```

## 设计规范三件

做增长业务的中后台页面（数据报表、看板、管理后台）时用。范式管「怎么动」，风格管「长什么样」；两件一起加载时范式优先，风格可以换。

- **交互范式**：17 节逐条规矩、自检清单、风格接口；带一个假数据的整页范例 `examples/growth-report-demo.html`，浏览器直接打开，右上角「标注」可看每处对应哪条规矩。
- **素墨**：一组 CSS 变量（默认满血版，另有给云桌面、虚拟机等无显卡加速环境用的低配叠加文件）、JSON 取值和视觉规则，含指标配色表与出图画布。
- **出图范式**：大卡＋可视化＋列表三段式、按问法选图、条在表中、指标配色、手机两屏以内；带 7 张样图。
- **换风格**：照交互范式里 `风格接口.md` 的变量名给一套值，就能替换素墨；范例页右上角「加载风格」可以直接试。
- **离线包**：不方便连 GitHub 的，可以只拿这三个目录，让你的 AI 先读各自的 `SKILL.md`。

## conf-writer

用之前对齐这四项，缺一项就跑不起来或写错地方：

| 条件 | 说明 | 不满足会怎样 |
|---|---|---|
| 网络能到目标 Confluence | 内网站点通常要先接入内网；域名解析不通可配合 `conf-access` | 连接失败 |
| 一条可用的登录方式 | 二选一：①浏览器里已登录该 Confluence（不用配置，推荐）；②站点允许个人访问令牌（PAT），跑 `setup --with-pat` 配好 | 401 |
| 说清目标位置 | 改已有页面：把页面地址给 `--url`（`/spaces/<空间>/pages/<页面ID>/…`、`/pages/viewpage.action?pageId=…`、`/display/<空间>/<标题>` 三种都认）；只记得标题就用 `--space` ＋ `--title`，或先 `search --query` 找。新建页面：必须给 `--space` 和 `--title`，建议再给 `--parent-title` | 拒绝执行 |
| 有页面权限 | 读要查看权限，写要编辑权限 | 读 404／403，写 403 |

写入默认只出预览（写到哪、改多少字、版本从几到几），确认后加 `--apply` 才写。读只发 GET，不改任何页面。浏览器登录方式产出一段自包含的 JS：有浏览器工具的客户端直接执行，没有的话粘进浏览器开发者工具的 Console 里跑。

## uu-ssh-bridge

| 条件 | 说明 |
|---|---|
| 一条加密通道 | 默认用 UU 远程的「端口映射」（UU 远程会员功能）；也可换 Tailscale、frp，见插件内 `references/setup.md` |
| 对端开远程登录 | 被控的 Mac：系统设置 › 通用 › 共享 › 远程登录 |
| 一次性搭建 | `bridge setup` 生成专用钥匙，并打印对端要粘的一行；钥匙在对端限定只能从回环地址进来，只能经通道用 |
| 自检通过 | `bridge check` 六项：通道在线、映射存活、钥匙可用，以及三条边界（映射口只对本机、绕开通道被拒、钥匙本身收紧） |

`bridge shim` 在 `~/.local/bin` 放一个 `bridge` 快捷入口，运行时自动用已装的最高版本，插件升级后不用重跑。机器名、账号、端口、钥匙路径只存在你本机 `~/.config/uu-ssh-bridge/config.json`；每条远程命令记进本机审计日志 `~/.local/state/uu-ssh-bridge/audit.jsonl`。规矩：只读命令直接跑，装软件、改配置、重启之前先得到机器主人同意。

## 安全与隐私

- `mail-reader` 路径一只读、不要凭据；路径二的 IMAP 授权码你自己填在本机，不要写进仓库或对话。
- `conf-access` 改 `/etc/hosts` 要 sudo，请自己确认；域名与 IP 只存在你本机 `~/.config/conf-access/config`。
- `conf-writer` 的访问令牌只存你本机 `~/.config/opc/conf-writer.env`（或 `~/.config/conf-writer/config`），各人用各人的，不要互传。
- 每次推送都由 GitHub Actions 检查：`claude plugin validate --strict`、两套清单逐项比对、插件有改动必须升版本号。本地可跑 `python3 scripts/check_manifests.py consistency`。

## 许可证

MIT，见 `LICENSE`。例外：`slide-forge` 内附的 asciinema-player（v3.10.0）为 Apache-2.0，全文见 `slide-forge/skills/slide-forge/assets/LICENSE-asciinema-player.txt`；`ai-briefing` 内的 `aihot` 技能来自 Virxact，MIT，见该目录的 `LICENSE`。

维护：[Bilibalaba-QAQ](https://github.com/Bilibalaba-QAQ)
