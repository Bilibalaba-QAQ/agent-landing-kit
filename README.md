# agent-landing-kit — 给 AI 新员工的入职装备

一句话定位:**把一个刚上岗的 AI 助手快速武装起来的插件市场**——会看资讯、会查邮件、打得开内网站点、写得进内网文档、先找轮子再造轮子、还能做出漂亮的演示 slides、能直连到另一台机器上干活；做中后台页面时有一套交互范式和视觉风格可循。

**Codex 与 Claude Code 都能装**(同一个仓库带两套插件清单,各认各的)。

## 装法(推荐):把下面这段整段粘给你的 AI

> 请把 GitHub 公开仓 `Bilibalaba-QAQ/agent-landing-kit` 添加为插件市场并安装其中的插件。
> 你自己判断当前跑在哪个客户端,用对应的命令:
> - **Codex**:`codex plugin marketplace add Bilibalaba-QAQ/agent-landing-kit`,再逐个 `codex plugin add <插件名>@agent-landing-kit`
> - **Claude Code**:`claude plugin marketplace add Bilibalaba-QAQ/agent-landing-kit`,再逐个 `claude plugin install <插件名>@agent-landing-kit`
>
> 插件有:ai-briefing、mail-reader、conf-access、conf-writer、skill-scout、slide-forge、uu-ssh-bridge,以及设计规范三件 interaction-pattern-growth-system-1202、visual-style-plain-ink-1202、chart-image-ask-data-1203。装完后请:
> ①用 ai-briefing 出一份今天的 AI 日报,验证装好了;
> ②告诉我 mail-reader 两条路径(macOS Foxmail 本地脚本 / IMAP 邮件 MCP)哪条适合我这台机器;
> ③conf-access 先别执行,等我从管理员处拿到内网域名与 IP;
> ④conf-writer 先只跑一次离线渲染自检(`render --text '# hi'`);读页面随时可用,写入等我给出目标页面地址再谈;
> ⑤uu-ssh-bridge 先别搭,等我确认要直连哪台机器、通道用什么。

## 装法(手动):自己敲命令

```bash
# Codex
codex plugin marketplace add Bilibalaba-QAQ/agent-landing-kit
codex plugin add conf-writer@agent-landing-kit      # 换成你要的插件名;可逐个装

# Claude Code
claude plugin marketplace add Bilibalaba-QAQ/agent-landing-kit
claude plugin install conf-writer@agent-landing-kit
```

Claude Code 里也可以用 `/plugin` 交互式挑选。

**用别的 AI 工具?**(Cursor / Copilot / Gemini CLI / Windsurf 等几十种)走 skills 生态包管理器,只装 skill 本体:

```bash
npx -y skills add Bilibalaba-QAQ/agent-landing-kit -s skill-scout --full-depth -y
```

`-s` 换成你要的 skill 名(可多个,空格分隔);`-a` 可指定目标 agent(如 `-a codex cursor`),省略则装到当前检测到的 agent。这条路只搬 SKILL.md,插件里的脚本工具(conf-writer / mail-reader)仍建议走上面的市场安装。

## 入职装备

| 插件 | 做什么 | 适用前提 |
|---|---|---|
| `ai-briefing` | AI 资讯双技能:aihot 即时查询 + ai-daily 纯文本日报(公开只读 API,零凭据) | 无 |
| `mail-reader` | 邮件只读检索:列账户/筛邮件/搜正文/读单封/存附件 | 路径一需 macOS + Foxmail 客户端;其他环境走路径二(IMAP 邮件 MCP,见插件内指南) |
| `conf-access` | 内网站点(Confluence/Wiki)打不开?hosts 标记块一键钉到健康 IP,备份/幂等/可还原 | 域名与 IP 向你的网络管理员/团队群获取(不在本仓库) |
| `conf-writer` | Confluence **读写**:按地址或关键词读回 markdown 风格正文(长页面分段);把 markdown 写进指定位置——整页替换 / 追加 / 插到某个标题小节下 / 新建页面,写入默认 dry-run 预览 | 见下「conf-writer 生效前置条件」 |
| `skill-scout` | 新需求先深搜(skills CLI + MCP 注册表 + GitHub 清单)找现成能力,给跨 agent 安装命令,找不到才自建 | 无 |
| `slide-forge` | 赛博终端风 HTML 动效 slides:单文件零依赖离线放映,可内嵌 asciinema 终端实录 | 无 |
| `uu-ssh-bridge` | 远程直连桥:经加密通道用 SSH 直接在另一台机器上跑命令、传文件,拿原文与真实退出码;`bridge run/gui/push/pull/check`(`gui` 投进对端已登录的桌面会话跑,拿得到钥匙串里的 Claude、git 登录),超时、长输出落盘、审计日志;规矩是只读直接跑、改动先报主人 | 见下「uu-ssh-bridge 生效前置条件」 |

## 设计规范

做增长业务的中后台页面（数据报表、看板、管理后台）时用。两件分开装，范式管「怎么动」，风格管「长什么样」；加载后范式优先，风格可换。

| 插件 | 中文名 | 做什么 |
|---|---|---|
| `interaction-pattern-growth-system-1202` | 交互范式_增长系统_1202 | 17 节逐条规矩（不跳、一套做法、只放有功能的、跟手不卡）＋自检清单＋风格接口；带一个假数据的整页范例 `examples/growth-report-demo.html`，浏览器直接打开，右上角可开「标注」看每处对应哪条规矩 |
| `visual-style-plain-ink-1202` | 视觉风格_素墨_1202 | 白底、墨色分四档、黑底白字选中；一组 CSS 变量（满血版默认，另有低配降级叠加）＋ JSON ＋视觉规则；1.0.1 起含指标配色表与出图画布 |
| `chart-image-ask-data-1203` | 出图范式_问数_1203 | 聊天、群消息里回答问数时出图：大卡＋可视化＋列表三段式、问法选图、条在表中、指标配色、手机两屏以内；带 7 张样图。依赖上面两件（装它会自动装上），两件更新后它引用的条目跟着变 |

- **默认满血版**；页面要在云桌面、远程桌面、虚拟机这类没有显卡加速的环境跑时，按风格里的「降级思路」换低配版。
- **换风格**：照范式里 `风格接口.md` 的变量名给一套值，就能替换素墨；范例页右上角「加载风格」可以直接试。
- **不用 Claude Code、Codex 的同事**：用下面的 `npx skills add` 只装两份 skill；或者直接下载这两个目录，让你的 AI 先读各自的 `SKILL.md`。

## conf-writer 生效前置条件

用之前先对齐这四项,缺一项就跑不起来或会写错地方:

| 前置条件 | 说明 | 不满足会怎样 |
|---|---|---|
| **网络能到达目标 Confluence** | 内网站点通常要先接入内网;域名解析不通可配合 `conf-access` 插件 | 脚本报连接失败 |
| **一条可用的传输腿** | 二选一:①浏览器已登录该 Confluence(**零凭据零配置**,推荐);②站点允许创建个人 PAT,跑 `setup --with-pat` 配好 | 401,无法认证 |
| **锚定目标位置** | **改已有页面**:把页面地址整条粘给 `--url` 即可(三种链接形态都认:`/spaces/<空间>/pages/<页面ID>/…`、`/pages/viewpage.action?pageId=…`、`/display/<空间>/<标题>`);只记得标题就用 `--space` + `--title`,或先 `search --query` 把候选连页面 ID 找出来。**新建页面**:必须给空间 key(`--space`)与标题(`--title`),建议再给父页面(`--parent-title`) | 不知道往哪读/往哪写,拒绝执行 |
| **对该页面有相应权限** | 读要查看权限,写要编辑权限 | 读 404/403,写 403 |

写入前默认只出 dry-run 预览(会写到哪、改多少字符、版本从几到几),确认无误再加 `--apply` 落笔。
读全程只发 GET,不会改动任何页面。

## uu-ssh-bridge 生效前置条件

| 前置条件 | 说明 |
|---|---|
| **一条加密通道** | 默认 UU 远程的「端口映射」——**这是 UU 远程的会员功能**,免费版没有;也可换 Tailscale、frp(见插件内 `references/setup.md`) |
| **对端开远程登录** | 被控机器「系统设置 › 通用 › 共享 › 远程登录」打开 |
| **一次性搭建** | `bridge setup` 生成专用钥匙并打印对端要粘的一行;钥匙在对端带 `from="127.0.0.1,::1"` 来源限定,只能经通道用 |
| **自检通过** | `bridge check` 六项:通道在线、映射存活、钥匙可用,以及三条边界(映射口只对本机、绕开通道被拒、钥匙本身收紧) |

机器名、账号、端口、IP、钥匙路径只存你本机 `~/.config/uu-ssh-bridge/config.json`,不进仓库。对端的老隐患(密码登录、22 端口对局域网开放、没限定来源的旧钥匙)`bridge check --target-audit` 只读查、只提醒,加固做不做由机器主人定。

## 注意事项

- `mail-reader` 路径一零凭据只读;路径二需要你自己生成 IMAP 授权码,**自己填在本机,永不写进仓库或对话**。
- `conf-access` 写 `/etc/hosts` 需要 sudo,请自己回车确认;域名与 IP 只保存在你本机 `~/.config/conf-access/config`。
- `conf-writer` 的读是纯只读(只发 GET);写默认 dry-run,不加 `--apply` 不会写入任何内容;走浏览器会话腿零凭据零配置,走 PAT 腿则 token 只存你本机 `~/.config/opc/conf-writer.env`(或 `~/.config/conf-writer/config`),**各人用各人的,不要互传**。
  它的浏览器会话腿产出的是一段自包含 JS:有浏览器工具的客户端可直接执行,没有的话把这段 JS 粘进浏览器开发者工具 Console 里跑,效果一样。
- `uu-ssh-bridge` 每条远程命令都记进本机审计日志 `~/.local/state/uu-ssh-bridge/audit.jsonl`;AI 在对端只读命令直接跑,装软件、改配置、重启、换版、动系统设置之前要先得到你的同意,也不会碰凭据、不改网络分流。
- `slide-forge` 附带的 asciinema-player 资产为 GPL-3.0,详见 `slide-forge/skills/slide-forge/assets/THIRD_PARTY.md`。

## License

MIT(见 `LICENSE`;slide-forge 内 asciinema-player 资产除外,按 THIRD_PARTY 标注为 GPL-3.0)。

维护:[Bilibalaba-QAQ](https://github.com/Bilibalaba-QAQ)
